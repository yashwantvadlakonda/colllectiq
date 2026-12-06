import csv
import io
import logging
import os
import smtplib
from pathlib import Path
from decimal import InvalidOperation
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from email.message import EmailMessage
from typing import Annotated, Literal

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from .database import SessionLocal, get_db
from .models import (
    AuditLog, AutomationRule, AutomationRun, BankTransaction, Customer, CustomerReply,
    Dispute, EmailLog, Invoice, InvoiceItem, InvoiceStatus, Organization,
    OrganizationMember, Payment, ReconciliationMatch, Reminder, User,
)

logger = logging.getLogger(__name__)
JWT_SECRET = os.getenv("JWT_SECRET", "development-secret-change-in-production")
if os.getenv("ENVIRONMENT", "development").lower() == "production" and JWT_SECRET == "development-secret-change-in-production":
    raise RuntimeError("JWT_SECRET must be configured in production")
JWT_ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer = HTTPBearer(auto_error=False)

app = FastAPI(title="CollectIQ API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
automation_scheduler = BackgroundScheduler(timezone="UTC")

@app.on_event("startup")
def start_automation_scheduler():
    if not automation_scheduler.running:
        automation_scheduler.add_job(
            run_scheduled_automations,
            "interval",
            minutes=15,
            id="collectiq-automation",
            replace_existing=True,
            max_instances=1,
        )
        automation_scheduler.start()

@app.on_event("shutdown")
def stop_automation_scheduler():
    if automation_scheduler.running:
        automation_scheduler.shutdown(wait=False)

@app.get("/api/health")
def health():
    return {"status": "ok"}

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    organization_name: str = Field(min_length=2, max_length=200)

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    organization_id: str
    user: dict

class CustomerCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = None
    billing_address: str | None = None
    tax_identifier: str | None = None
    communication_enabled: bool = True

class InvoiceItemCreate(BaseModel):
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0, max_digits=14, decimal_places=4)
    unit_price: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    tax_rate: Decimal = Field(ge=0, max_digits=6, decimal_places=3)

class InvoiceCreate(BaseModel):
    customer_id: str
    invoice_number: str = Field(min_length=1, max_length=100)
    issue_date: date
    due_date: date
    status: InvoiceStatus = InvoiceStatus.draft
    items: list[InvoiceItemCreate] = Field(min_length=1)

class PaymentCreate(BaseModel):
    invoice_id: str
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    payment_date: date
    method: str = Field(min_length=1, max_length=50)
    transaction_reference: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=200)

class DisputeCreate(BaseModel):
    invoice_id: str
    reason: str = Field(min_length=1)
    assigned_to: str | None = None

class ReplyCreate(BaseModel):
    invoice_id: str | None = None
    message: str = Field(min_length=1)

class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    trigger_type: Literal["before_due", "after_due"]
    offset_days: int = Field(ge=0, le=365)
    active: bool = True

def _audit(db: Session, org_id: str, user_id: str | None, action: str, entity_type: str, entity_id: str, details: str | None = None):
    db.add(AuditLog(organization_id=org_id, user_id=user_id, action=action, entity_type=entity_type, entity_id=entity_id, details=details))

def _org_id(db: Session, user_id: str) -> str:
    member = db.query(OrganizationMember).filter(OrganizationMember.user_id == user_id).first()
    if not member:
        raise HTTPException(403, "User is not assigned to an organization")
    return member.organization_id

def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> tuple[User, str]:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            raise JWTError()
    except JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user, _org_id(db, user.id)

AuthUser = Annotated[tuple[User, str], Depends(get_current_user)]

def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

async def read_csv_upload(file: UploadFile, required_columns: set[str]):
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Only CSV files are accepted")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "CSV file exceeds the 5 MB limit")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(422, "CSV file must use UTF-8 encoding")
    try:
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or not required_columns.issubset(set(reader.fieldnames)):
            raise HTTPException(422, f"CSV must contain: {', '.join(sorted(required_columns))}")
        return reader
    except csv.Error as exc:
        raise HTTPException(422, f"Invalid CSV: {exc}")

def serialize_customer(c: Customer) -> dict:
    return {"id": c.id, "company_name": c.company_name, "email": c.email, "phone": c.phone,
            "billing_address": c.billing_address, "tax_identifier": c.tax_identifier,
            "communication_enabled": c.communication_enabled, "created_at": c.created_at.isoformat()}

def serialize_invoice(db: Session, i: Invoice) -> dict:
    paid = sum((p.amount for p in db.query(Payment).filter(Payment.invoice_id == i.id).all()), Decimal("0"))
    balance = money(i.total - paid)
    effective_status = i.status
    if effective_status not in {InvoiceStatus.draft, InvoiceStatus.paid, InvoiceStatus.disputed}:
        if balance <= 0:
            effective_status = InvoiceStatus.paid
        elif paid > 0:
            effective_status = InvoiceStatus.partially_paid
        elif i.due_date < date.today():
            effective_status = InvoiceStatus.overdue
    return {"id": i.id, "customer_id": i.customer_id, "customer_name": i.customer.company_name if i.customer else None,
            "invoice_number": i.invoice_number, "issue_date": i.issue_date.isoformat(),
            "due_date": i.due_date.isoformat(), "status": effective_status.value,
            "subtotal": str(i.subtotal), "tax": str(i.tax), "total": str(i.total),
            "paid": str(paid), "balance": str(balance),
            "attachment_available": bool(i.attachment_path),
            "items": [{"id": x.id, "description": x.description, "quantity": str(x.quantity),
                       "unit_price": str(x.unit_price), "tax_rate": str(x.tax_rate)} for x in i.items]}

@app.post("/api/auth/register", response_model=TokenResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(func.lower(User.email) == payload.email.lower()).first():
        raise HTTPException(409, "Email is already registered")
    org = Organization(name=payload.organization_name)
    db.add(org)
    db.flush()
    user = User(email=payload.email.lower(), full_name=payload.full_name, password_hash=pwd_context.hash(payload.password))
    db.add(user)
    db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role="owner"))
    db.commit()
    token = jwt.encode({"sub": user.id, "exp": datetime.now(timezone.utc) + timedelta(days=7)}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"access_token": token, "organization_id": org.id, "user": {"id": user.id, "email": user.email, "full_name": user.full_name}}

@app.post("/api/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.email) == payload.email.lower()).first()
    if not user or not pwd_context.verify(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    member = db.query(OrganizationMember).filter(OrganizationMember.user_id == user.id).first()
    if not member:
        raise HTTPException(403, "User is not assigned to an organization")
    token = jwt.encode({"sub": user.id, "exp": datetime.now(timezone.utc) + timedelta(days=7)}, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return {"access_token": token, "organization_id": member.organization_id,
            "user": {"id": user.id, "email": user.email, "full_name": user.full_name}}

@app.get("/api/auth/me")
def me(auth: AuthUser):
    user, org_id = auth
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "organization_id": org_id}

@app.get("/api/customers")
def customers(auth: AuthUser, db: Session = Depends(get_db), search: str = "", page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    user, org_id = auth
    query = db.query(Customer).filter(Customer.organization_id == org_id)
    if search:
        query = query.filter(or_(Customer.company_name.ilike(f"%{search}%"), Customer.email.ilike(f"%{search}%")))
    total = query.count()
    rows = query.order_by(Customer.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [serialize_customer(c) for c in rows], "total": total, "page": page, "page_size": page_size}

@app.post("/api/customers", status_code=201)
def create_customer(payload: CustomerCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    email = str(payload.email).lower()
    if db.query(Customer).filter(Customer.organization_id == org_id, func.lower(Customer.email) == email).first():
        raise HTTPException(409, "A customer with this email already exists")
    values = payload.model_dump()
    values["email"] = email
    customer = Customer(organization_id=org_id, **values)
    db.add(customer)
    db.flush()
    _audit(db, org_id, user.id, "create", "customer", customer.id)
    db.commit()
    db.refresh(customer)
    return serialize_customer(customer)

@app.put("/api/customers/{customer_id}")
def update_customer(customer_id: str, payload: CustomerCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.organization_id == org_id).first()
    if not customer:
        raise HTTPException(404, "Customer not found")
    email = str(payload.email).lower()
    duplicate = db.query(Customer).filter(Customer.organization_id == org_id,
                                           func.lower(Customer.email) == email,
                                           Customer.id != customer_id).first()
    if duplicate:
        raise HTTPException(409, "A customer with this email already exists")
    values = payload.model_dump()
    values["email"] = email
    for key, value in values.items():
        setattr(customer, key, value)
    _audit(db, org_id, user.id, "update", "customer", customer.id)
    db.commit()
    return serialize_customer(customer)

@app.delete("/api/customers/{customer_id}", status_code=204)
def delete_customer(customer_id: str, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.organization_id == org_id).first()
    if not customer:
        raise HTTPException(404, "Customer not found")
    if db.query(Invoice).filter(Invoice.customer_id == customer_id).first():
        raise HTTPException(409, "Customer cannot be deleted because invoices depend on it")
    db.delete(customer)
    _audit(db, org_id, user.id, "delete", "customer", customer_id)
    db.commit()

@app.get("/api/customers/{customer_id}")
def customer_detail(customer_id: str, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.organization_id == org_id).first()
    if not customer:
        raise HTTPException(404, "Customer not found")
    invoices = [serialize_invoice(db, i) for i in db.query(Invoice).filter(Invoice.customer_id == customer_id).all()]
    payments = db.query(Payment).join(Invoice).filter(Invoice.customer_id == customer_id).all()
    return {"customer": serialize_customer(customer),
            "invoices": invoices,
            "payments": [{"id": p.id, "amount": str(p.amount), "payment_date": p.payment_date.isoformat(),
                          "method": p.method, "transaction_reference": p.transaction_reference} for p in payments]}

@app.get("/api/invoices")
def invoices(auth: AuthUser, db: Session = Depends(get_db), search: str = "", status_filter: str = ""):
    user, org_id = auth
    query = db.query(Invoice).filter(Invoice.organization_id == org_id)
    if search:
        query = query.join(Customer).filter(or_(Invoice.invoice_number.ilike(f"%{search}%"), Customer.company_name.ilike(f"%{search}%")))
    if status_filter:
        try:
            query = query.filter(Invoice.status == InvoiceStatus(status_filter))
        except ValueError:
            raise HTTPException(400, "Invalid invoice status")
    return [serialize_invoice(db, i) for i in query.order_by(Invoice.created_at.desc()).all()]

@app.post("/api/invoices", status_code=201)
def create_invoice(payload: InvoiceCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.organization_id == org_id).first()
    if not customer:
        raise HTTPException(404, "Customer not found")
    if payload.due_date < payload.issue_date:
        raise HTTPException(422, "Due date cannot be before issue date")
    if db.query(Invoice).filter(Invoice.organization_id == org_id, Invoice.invoice_number == payload.invoice_number).first():
        raise HTTPException(409, "Invoice number already exists")
    subtotal = Decimal("0")
    tax = Decimal("0")
    items_data = []
    for item in payload.items:
        line_subtotal = money(item.quantity * item.unit_price)
        line_tax = money(line_subtotal * item.tax_rate / Decimal("100"))
        subtotal += line_subtotal
        tax += line_tax
        items_data.append((item, line_subtotal))
    invoice = Invoice(organization_id=org_id, customer_id=customer.id, invoice_number=payload.invoice_number,
                      issue_date=payload.issue_date, due_date=payload.due_date, status=payload.status,
                      subtotal=money(subtotal), tax=money(tax), total=money(subtotal + tax))
    db.add(invoice)
    db.flush()
    for item, _ in items_data:
        db.add(InvoiceItem(invoice_id=invoice.id, description=item.description, quantity=item.quantity,
                           unit_price=item.unit_price, tax_rate=item.tax_rate))
    _audit(db, org_id, user.id, "create", "invoice", invoice.id, f"Total {invoice.total}")
    db.commit()
    db.refresh(invoice)
    return serialize_invoice(db, invoice)

@app.put("/api/invoices/{invoice_id}")
def update_invoice(invoice_id: str, payload: InvoiceCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.organization_id == org_id).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != InvoiceStatus.draft:
        raise HTTPException(409, "Only draft invoices can be edited")
    customer = db.query(Customer).filter(Customer.id == payload.customer_id, Customer.organization_id == org_id).first()
    if not customer:
        raise HTTPException(404, "Customer not found")
    duplicate = db.query(Invoice).filter(Invoice.organization_id == org_id, Invoice.invoice_number == payload.invoice_number, Invoice.id != invoice_id).first()
    if duplicate:
        raise HTTPException(409, "Invoice number already exists")
    if payload.due_date < payload.issue_date:
        raise HTTPException(422, "Due date cannot be before issue date")
    subtotal = money(sum((money(x.quantity * x.unit_price) for x in payload.items), Decimal("0")))
    tax = money(sum((money(money(x.quantity * x.unit_price) * x.tax_rate / Decimal("100")) for x in payload.items), Decimal("0")))
    invoice.customer_id = customer.id
    invoice.invoice_number = payload.invoice_number
    invoice.issue_date = payload.issue_date
    invoice.due_date = payload.due_date
    invoice.status = payload.status
    invoice.subtotal = subtotal
    invoice.tax = tax
    invoice.total = subtotal + tax
    db.query(InvoiceItem).filter(InvoiceItem.invoice_id == invoice.id).delete()
    for x in payload.items:
        db.add(InvoiceItem(invoice_id=invoice.id, description=x.description, quantity=x.quantity,
                           unit_price=x.unit_price, tax_rate=x.tax_rate))
    _audit(db, org_id, user.id, "update", "invoice", invoice.id)
    db.commit()
    db.refresh(invoice)
    return serialize_invoice(db, invoice)

@app.get("/api/payments")
def payments(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    rows = db.query(Payment).filter(Payment.organization_id == org_id).order_by(Payment.payment_date.desc()).all()
    return [{"id": p.id, "invoice_id": p.invoice_id, "amount": str(p.amount),
             "payment_date": p.payment_date.isoformat(), "method": p.method,
             "transaction_reference": p.transaction_reference} for p in rows]

@app.post("/api/payments", status_code=201)
def create_payment(payload: PaymentCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id, Invoice.organization_id == org_id).with_for_update().first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if payload.transaction_reference:
        existing = db.query(Payment).filter(Payment.organization_id == org_id,
                                             Payment.transaction_reference == payload.transaction_reference).first()
        if existing:
            raise HTTPException(409, "Duplicate payment transaction reference")
    if payload.idempotency_key:
        existing = db.query(Payment).filter(
            Payment.organization_id == org_id,
            Payment.idempotency_key == payload.idempotency_key,
        ).first()
        if existing:
            raise HTTPException(409, "Payment request has already been processed")
    paid = sum((p.amount for p in db.query(Payment).filter(Payment.invoice_id == invoice.id).all()), Decimal("0"))
    outstanding = invoice.total - paid
    if payload.amount > outstanding:
        raise HTTPException(422, f"Payment exceeds outstanding balance of {money(outstanding)}")
    payment = Payment(organization_id=org_id, invoice_id=invoice.id, amount=money(payload.amount),
                      payment_date=payload.payment_date, method=payload.method,
                      transaction_reference=payload.transaction_reference,
                      idempotency_key=payload.idempotency_key)
    db.add(payment)
    db.flush()
    new_paid = paid + payment.amount
    if new_paid >= invoice.total:
        invoice.status = InvoiceStatus.paid
    elif new_paid > 0:
        invoice.status = InvoiceStatus.partially_paid
    _audit(db, org_id, user.id, "record", "payment", payment.id, f"Amount {payment.amount}")
    db.commit()
    db.refresh(payment)
    return {"id": payment.id, "invoice_id": payment.invoice_id, "amount": str(payment.amount),
            "payment_date": payment.payment_date.isoformat(), "method": payment.method,
            "transaction_reference": payment.transaction_reference}

@app.get("/api/dashboard")
def dashboard(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoices = db.query(Invoice).filter(Invoice.organization_id == org_id).all()
    outstanding = Decimal("0")
    overdue = Decimal("0")
    unpaid_count = 0
    overdue_count = 0
    today = date.today()
    aging = {"0-30": Decimal("0"), "31-60": Decimal("0"), "61-90": Decimal("0"), "90+": Decimal("0")}
    for i in invoices:
        paid = sum((p.amount for p in db.query(Payment).filter(Payment.invoice_id == i.id).all()), Decimal("0"))
        balance = i.total - paid
        if balance > 0 and i.status != InvoiceStatus.paid:
            outstanding += balance
            unpaid_count += 1
            days = (today - i.due_date).days
            if days > 0:
                overdue += balance
                overdue_count += 1
                bucket = "0-30" if days <= 30 else "31-60" if days <= 60 else "61-90" if days <= 90 else "90+"
                aging[bucket] += balance
    collected = sum((p.amount for p in db.query(Payment).filter(Payment.organization_id == org_id).all()), Decimal("0"))
    total_billed = sum((i.total for i in invoices), Decimal("0"))
    collection_rate = (collected / total_billed * 100).quantize(Decimal("0.01")) if total_billed else Decimal("0")
    recent = db.query(Payment).filter(Payment.organization_id == org_id).order_by(Payment.payment_date.desc()).limit(5).all()
    return {"total_invoices": len(invoices),
            "total_outstanding": str(money(outstanding)), "total_overdue": str(money(overdue)),
            "total_collected": str(money(collected)), "unpaid_invoices": unpaid_count,
            "overdue_invoices": overdue_count, "collection_rate": str(collection_rate),
            "aging": {k: str(money(v)) for k, v in aging.items()},
            "recent_payments": [{"id": p.id, "amount": str(p.amount), "payment_date": p.payment_date.isoformat(),
                                 "method": p.method, "invoice_id": p.invoice_id} for p in recent]}

def classify_reply(message: str) -> tuple[str, Decimal, str]:
    text = message.lower()
    rules = [
        (("paid", "payment completed", "completed the payment", "completed payment", "sent payment", "sent the payment", "payment today", "transferred"), "Payment completed", "Mark for reconciliation and verify"),
        (("promise", "will pay", "pay next", "next monday", "next week", "on friday"), "Promise to pay", "Record promise and schedule follow-up"),
        (("dispute", "incorrect", "wrong invoice", "did not receive"), "Invoice dispute", "Create dispute and pause reminders"),
        (("extend", "extension", "more time"), "Request for extension", "Human review before changing due date"),
        (("copy", "invoice copy", "resend"), "Request for invoice copy", "Send invoice copy"),
    ]
    for terms, classification, action in rules:
        if any(term in text for term in terms):
            return classification, Decimal("0.85"), action
    return "General enquiry", Decimal("0.40"), "Human review"

@app.post("/api/replies")
def classify_customer_reply(payload: ReplyCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    if payload.invoice_id:
        invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id, Invoice.organization_id == org_id).first()
        if not invoice:
            raise HTTPException(404, "Invoice not found")
    classification, confidence, action = classify_reply(payload.message)
    reply = CustomerReply(organization_id=org_id, invoice_id=payload.invoice_id,
                          original_message=payload.message, classification=classification,
                          confidence=confidence, recommended_action=action)
    db.add(reply)
    db.flush()
    _audit(db, org_id, user.id, "classify", "customer_reply", reply.id)
    db.commit()
    return {"id": reply.id, "classification": classification, "confidence": str(confidence),
            "recommended_action": action, "original_message": payload.message,
            "requires_human_review": confidence < Decimal("0.70")}

@app.get("/api/replies")
def replies(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": r.id, "invoice_id": r.invoice_id, "classification": r.classification,
             "confidence": str(r.confidence), "recommended_action": r.recommended_action,
             "original_message": r.original_message, "created_at": r.created_at.isoformat()}
            for r in db.query(CustomerReply).filter(CustomerReply.organization_id == org_id).order_by(CustomerReply.created_at.desc()).all()]

@app.post("/api/disputes", status_code=201)
def create_dispute(payload: DisputeCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoice = db.query(Invoice).filter(Invoice.id == payload.invoice_id, Invoice.organization_id == org_id).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    dispute = Dispute(organization_id=org_id, invoice_id=invoice.id, reason=payload.reason,
                      assigned_to=payload.assigned_to, status="Open")
    db.add(dispute)
    invoice.status = InvoiceStatus.disputed
    db.flush()
    _audit(db, org_id, user.id, "create", "dispute", dispute.id)
    db.commit()
    return {"id": dispute.id, "invoice_id": dispute.invoice_id, "reason": dispute.reason,
            "status": dispute.status, "assigned_to": dispute.assigned_to}

@app.get("/api/disputes")
def disputes(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": d.id, "invoice_id": d.invoice_id, "reason": d.reason, "status": d.status,
             "assigned_to": d.assigned_to, "created_at": d.created_at.isoformat()}
            for d in db.query(Dispute).filter(Dispute.organization_id == org_id).order_by(Dispute.created_at.desc()).all()]

@app.put("/api/disputes/{dispute_id}/status")
def dispute_status(dispute_id: str, auth: AuthUser, status_value: str = Query(..., alias="status"), db: Session = Depends(get_db)):
    # Explicit status validation
    if status_value not in {"Open", "Under Review", "Resolved", "Rejected"}:
        raise HTTPException(422, "Invalid dispute status")
    user, org_id = auth
    dispute = db.query(Dispute).filter(Dispute.id == dispute_id, Dispute.organization_id == org_id).first()
    if not dispute:
        raise HTTPException(404, "Dispute not found")
    previous_status = dispute.status
    dispute.status = status_value
    if status_value in {"Resolved", "Rejected"}:
        invoice = db.query(Invoice).filter(Invoice.id == dispute.invoice_id).first()
        remaining_dispute = db.query(Dispute).filter(
            Dispute.organization_id == org_id,
            Dispute.invoice_id == dispute.invoice_id,
            Dispute.id != dispute.id,
            Dispute.status.in_(("Open", "Under Review")),
        ).first()
        if invoice and not remaining_dispute:
            paid = sum((p.amount for p in db.query(Payment).filter(Payment.invoice_id == invoice.id).all()), Decimal("0"))
            invoice.status = InvoiceStatus.paid if paid >= invoice.total else InvoiceStatus.overdue if date.today() > invoice.due_date else InvoiceStatus.sent
    _audit(db, org_id, user.id, "status_change", "dispute", dispute.id, f"{previous_status} -> {status_value}")
    db.commit()
    return {"id": dispute.id, "status": dispute.status}

@app.get("/api/reminders")
def reminders(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": r.id, "invoice_id": r.invoice_id, "reminder_type": r.reminder_type,
             "scheduled_for": r.scheduled_for.isoformat(), "status": r.status,
             "sent_at": r.sent_at.isoformat() if r.sent_at else None, "error": r.error}
            for r in db.query(Reminder).filter(Reminder.organization_id == org_id).order_by(Reminder.scheduled_for.desc()).all()]

@app.post("/api/reminders/{invoice_id}/send")
def send_reminder(invoice_id: str, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.organization_id == org_id).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if invoice.status in {InvoiceStatus.paid, InvoiceStatus.disputed}:
        raise HTTPException(409, "Reminders are disabled for paid or disputed invoices")
    if not invoice.customer.communication_enabled:
        raise HTTPException(409, "Customer communication preferences disable reminders")
    idempotency_key = f"manual:{org_id}:{invoice.id}:{date.today().isoformat()}"
    reminder = db.query(Reminder).filter(
        Reminder.organization_id == org_id,
        Reminder.idempotency_key == idempotency_key,
    ).first()
    if reminder and reminder.status == "Sent":
        raise HTTPException(409, "A reminder for this invoice was already sent today")
    smtp_host = os.getenv("SMTP_HOST")
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    try:
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        if not 1 <= smtp_port <= 65535:
            raise ValueError()
    except ValueError:
        raise HTTPException(503, "Email integration has an invalid SMTP port")
    from_addr = os.getenv("SMTP_FROM", smtp_user or "")
    if reminder is None:
        reminder = Reminder(organization_id=org_id, invoice_id=invoice.id, reminder_type="Manual",
                            scheduled_for=datetime.now(timezone.utc), idempotency_key=idempotency_key, status="Failed")
        db.add(reminder)
    if not smtp_host or not smtp_user or not smtp_password:
        reminder.error = "Email integration is not configured"
        db.flush()
        db.add(EmailLog(
            organization_id=org_id,
            invoice_id=invoice.id,
            recipient=invoice.customer.email,
            subject=f"Payment reminder: Invoice {invoice.invoice_number}",
            status="Failed",
            error=reminder.error,
        ))
        _audit(db, org_id, user.id, "send_failed", "reminder", reminder.id, reminder.error)
        db.commit()
        raise HTTPException(503, reminder.error)
    message = EmailMessage()
    message["Subject"] = f"Payment reminder: Invoice {invoice.invoice_number}"
    message["From"] = from_addr
    message["To"] = invoice.customer.email
    message.set_content(f"Your invoice {invoice.invoice_number} for {invoice.total} is due {invoice.due_date.isoformat()}.")
    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(message)
        reminder.status = "Sent"
        reminder.sent_at = datetime.now(timezone.utc)
        db.add(EmailLog(organization_id=org_id, invoice_id=invoice.id, recipient=invoice.customer.email,
                        subject=message["Subject"], status="Sent"))
    except Exception as exc:
        reminder.error = str(exc)
        db.add(EmailLog(organization_id=org_id, invoice_id=invoice.id, recipient=invoice.customer.email,
                        subject=message["Subject"], status="Failed", error=str(exc)))
        db.flush()
        _audit(db, org_id, user.id, "send_failed", "reminder", reminder.id, str(exc))
        db.commit()
        raise HTTPException(502, f"Email delivery failed: {exc}")
    db.flush()
    _audit(db, org_id, user.id, "send", "reminder", reminder.id)
    db.commit()
    return {"id": reminder.id, "status": "Sent", "sent_at": reminder.sent_at.isoformat()}

@app.post("/api/invoices/{invoice_id}/attachment", status_code=201)
async def upload_invoice_pdf(
    invoice_id: str,
    auth: AuthUser,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user, org_id = auth
    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.organization_id == org_id,
    ).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if not file.filename or Path(file.filename).suffix.lower() != ".pdf":
        raise HTTPException(415, "Only PDF attachments are accepted")
    content = await file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "PDF attachment exceeds the 10 MB limit")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Uploaded file is not a valid PDF")
    upload_root = Path(os.getenv("UPLOAD_DIR", str(Path(__file__).resolve().parents[1] / "uploads")))
    destination = upload_root / org_id / f"{invoice.id}.pdf"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    invoice.attachment_path = str(destination)
    _audit(db, org_id, user.id, "upload", "invoice_attachment", invoice.id)
    db.commit()
    return {"invoice_id": invoice.id, "attachment_available": True}

@app.get("/api/invoices/{invoice_id}/attachment")
def download_invoice_pdf(invoice_id: str, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.organization_id == org_id,
    ).first()
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if not invoice.attachment_path or not Path(invoice.attachment_path).is_file():
        raise HTTPException(404, "Invoice attachment not found")
    return FileResponse(invoice.attachment_path, media_type="application/pdf", filename=f"{invoice.invoice_number}.pdf")

@app.post("/api/invoices/import/csv")
async def import_invoices_csv(auth: AuthUser, db: Session = Depends(get_db), file: UploadFile = File(...)):
    user, org_id = auth
    required = {"invoice_number", "customer_email", "issue_date", "due_date", "description", "quantity", "unit_price", "tax_rate"}
    reader = await read_csv_upload(file, required)
    imported = 0
    duplicates = []
    errors = []
    for row_number, row in enumerate(reader, start=2):
        try:
            if any(row.get(column) is None for column in required):
                raise ValueError("missing value")
            if db.query(Invoice).filter(Invoice.organization_id == org_id, Invoice.invoice_number == row["invoice_number"]).first():
                duplicates.append(row["invoice_number"])
                continue
            customer = db.query(Customer).filter(Customer.organization_id == org_id, func.lower(Customer.email) == row["customer_email"].lower()).first()
            if not customer:
                errors.append(f"Row {row_number}: customer not found")
                continue
            issue = date.fromisoformat(row["issue_date"])
            due = date.fromisoformat(row["due_date"])
            quantity = Decimal(row["quantity"])
            unit_price = Decimal(row["unit_price"])
            tax_rate = Decimal(row["tax_rate"])
            if not all(value.is_finite() for value in (quantity, unit_price, tax_rate)):
                raise ValueError("amounts must be finite numbers")
            if due < issue or quantity <= 0 or unit_price <= 0 or tax_rate < 0:
                raise ValueError("invalid values")
            subtotal = money(quantity * unit_price)
            tax = money(subtotal * tax_rate / Decimal("100"))
            with db.begin_nested():
                invoice = Invoice(organization_id=org_id, customer_id=customer.id, invoice_number=row["invoice_number"],
                                  issue_date=issue, due_date=due, status=InvoiceStatus.sent,
                                  subtotal=subtotal, tax=tax, total=subtotal + tax)
                db.add(invoice)
                db.flush()
                db.add(InvoiceItem(invoice_id=invoice.id, description=row["description"], quantity=quantity,
                                  unit_price=unit_price, tax_rate=tax_rate))
                db.flush()
            imported += 1
        except (ValueError, InvalidOperation, KeyError, TypeError) as exc:
            errors.append(f"Row {row_number}: {exc}")
    _audit(db, org_id, user.id, "import", "invoice_csv", "csv", f"{imported} imported")
    db.commit()
    return {"imported": imported, "duplicates": duplicates, "errors": errors}

@app.post("/api/reconciliation/import")
async def import_bank_csv(auth: AuthUser, db: Session = Depends(get_db), file: UploadFile = File(...)):
    user, org_id = auth
    reader = await read_csv_upload(file, {"transaction_date", "amount", "reference"})
    imported = 0
    duplicates = 0
    errors = []
    for row_number, row in enumerate(reader, start=2):
        try:
            if any(row.get(column) is None for column in ("transaction_date", "amount", "reference")):
                raise ValueError("missing value")
            tx_date = date.fromisoformat(row["transaction_date"])
            amount = money(Decimal(row["amount"]))
            if not amount.is_finite() or amount == 0:
                raise ValueError("amount must be a finite non-zero number")
            reference = row["reference"].strip()
            existing = db.query(BankTransaction).filter(
                BankTransaction.organization_id == org_id,
                BankTransaction.transaction_date == tx_date,
                BankTransaction.amount == amount,
                BankTransaction.reference == reference,
            ).first()
            if existing:
                duplicates += 1
                continue
            with db.begin_nested():
                transaction = BankTransaction(organization_id=org_id, transaction_date=tx_date,
                                              amount=amount, reference=reference)
                db.add(transaction)
                db.flush()
            imported += 1
            candidates = db.query(Payment).filter(Payment.organization_id == org_id,
                                                   Payment.amount == amount,
                                                   Payment.payment_date == tx_date).all()
            if reference:
                candidates = [p for p in candidates if p.transaction_reference and
                              p.transaction_reference.lower() == reference.lower()]
            transaction.status = "Ambiguous" if len(candidates) > 1 else "Matched" if len(candidates) == 1 else "Unmatched"
            if len(candidates) == 1:
                db.add(ReconciliationMatch(organization_id=org_id, bank_transaction_id=transaction.id,
                                           payment_id=candidates[0].id, invoice_id=candidates[0].invoice_id,
                                           status="Pending"))
        except (ValueError, InvalidOperation, KeyError, TypeError) as exc:
            errors.append(f"Row {row_number}: {exc}")
    db.commit()
    return {"imported": imported, "duplicates": duplicates, "errors": errors}

def reconciliation_candidates(db: Session, org_id: str, transaction: BankTransaction):
    candidates = db.query(Payment).filter(
        Payment.organization_id == org_id,
        Payment.amount == transaction.amount,
        Payment.payment_date == transaction.transaction_date,
    ).all()
    if transaction.reference:
        candidates = [
            payment for payment in candidates
            if payment.transaction_reference
            and payment.transaction_reference.casefold() == transaction.reference.casefold()
        ]
    return candidates

@app.get("/api/reconciliation")
def reconciliation(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    rows = db.query(BankTransaction).filter(BankTransaction.organization_id == org_id).order_by(BankTransaction.created_at.desc()).all()
    return [{
        "id": r.id,
        "transaction_date": r.transaction_date.isoformat(),
        "amount": str(r.amount),
        "reference": r.reference,
        "status": r.status,
        "candidates": [{
            "id": payment.id,
            "invoice_id": payment.invoice_id,
            "amount": str(payment.amount),
            "transaction_reference": payment.transaction_reference,
        } for payment in reconciliation_candidates(db, org_id, r)],
    } for r in rows]

@app.post("/api/reconciliation/{transaction_id}/confirm")
def confirm_reconciliation(
    transaction_id: str,
    auth: AuthUser,
    payment_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    user, org_id = auth
    transaction = db.query(BankTransaction).filter(BankTransaction.id == transaction_id,
                                                     BankTransaction.organization_id == org_id).with_for_update().first()
    if not transaction:
        raise HTTPException(404, "Bank transaction not found")
    if transaction.status == "Confirmed":
        raise HTTPException(409, "Transaction has already been reconciled")
    match = db.query(ReconciliationMatch).filter(ReconciliationMatch.bank_transaction_id == transaction.id).first()
    candidates = reconciliation_candidates(db, org_id, transaction)
    if payment_id:
        payment = next((candidate for candidate in candidates if candidate.id == payment_id), None)
        if not payment:
            raise HTTPException(422, "Selected payment does not match this bank transaction")
        existing_match = db.query(ReconciliationMatch).filter(
            ReconciliationMatch.organization_id == org_id,
            ReconciliationMatch.payment_id == payment_id,
            ReconciliationMatch.status == "Confirmed",
            ReconciliationMatch.bank_transaction_id != transaction.id,
        ).first()
        if existing_match:
            raise HTTPException(409, "Payment has already been reconciled")
        if match is None:
            match = ReconciliationMatch(
                organization_id=org_id,
                bank_transaction_id=transaction.id,
                payment_id=payment.id,
                invoice_id=payment.invoice_id,
                status="Pending",
            )
            db.add(match)
    elif not match or match.status == "Ambiguous":
        raise HTTPException(409, "No unambiguous match is available")
    if match.status == "Confirmed":
        raise HTTPException(409, "Transaction has already been reconciled")
    match.status = "Confirmed"
    transaction.status = "Confirmed"
    db.flush()
    _audit(db, org_id, user.id, "confirm", "reconciliation_match", match.id)
    db.commit()
    return {"status": "Confirmed"}

@app.get("/api/automations/rules")
def automation_rules(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": r.id, "name": r.name, "trigger_type": r.trigger_type,
             "offset_days": r.offset_days, "active": r.active}
            for r in db.query(AutomationRule).filter(AutomationRule.organization_id == org_id).all()]

@app.post("/api/automations/rules", status_code=201)
def create_automation_rule(payload: RuleCreate, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    rule = AutomationRule(organization_id=org_id, name=payload.name, trigger_type=payload.trigger_type,
                          offset_days=payload.offset_days, active=payload.active)
    db.add(rule)
    db.flush()
    _audit(db, org_id, user.id, "create", "automation_rule", rule.id)
    db.commit()
    return {"id": rule.id, "name": rule.name, "trigger_type": rule.trigger_type,
            "offset_days": rule.offset_days, "active": rule.active}

@app.get("/api/automations/runs")
def automation_runs(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": r.id, "rule_id": r.rule_id, "status": r.status, "details": r.details,
             "created_at": r.created_at.isoformat()}
            for r in db.query(AutomationRun).filter(AutomationRun.organization_id == org_id).order_by(AutomationRun.created_at.desc()).all()]

def execute_automation_rules(db: Session, org_id: str, rules: list[AutomationRule] | None = None):
    if rules is None:
        rules = db.query(AutomationRule).filter(
            AutomationRule.organization_id == org_id,
            AutomationRule.active.is_(True),
        ).all()
    successful = 0
    failed = 0
    today = date.today()
    for rule in rules:
        try:
            with db.begin_nested():
                for invoice in db.query(Invoice).filter(Invoice.organization_id == org_id).all():
                    if invoice.status in {InvoiceStatus.draft, InvoiceStatus.paid, InvoiceStatus.disputed}:
                        continue
                    paid = sum((payment.amount for payment in db.query(Payment).filter(
                        Payment.invoice_id == invoice.id
                    ).all()), Decimal("0"))
                    if invoice.total - paid <= 0:
                        continue
                    days_until_due = (invoice.due_date - today).days
                    due_days_ago = (today - invoice.due_date).days
                    should_run = (
                        rule.trigger_type == "before_due" and days_until_due == rule.offset_days
                    ) or (
                        rule.trigger_type == "after_due" and due_days_ago == rule.offset_days
                    )
                    if not should_run:
                        continue
                    key = f"schedule:{org_id}:{invoice.id}:{rule.id}"
                    exists = db.query(Reminder).filter(
                        Reminder.organization_id == org_id,
                        Reminder.idempotency_key == key,
                    ).first()
                    if not exists:
                        db.add(Reminder(
                            organization_id=org_id,
                            invoice_id=invoice.id,
                            reminder_type=rule.name,
                            scheduled_for=datetime.now(timezone.utc),
                            idempotency_key=key,
                            status="Pending",
                        ))
                db.add(AutomationRun(
                    organization_id=org_id,
                    rule_id=rule.id,
                    status="Success",
                    details=f"Evaluated rule {rule.name}",
                ))
            successful += 1
        except Exception as exc:
            db.add(AutomationRun(
                organization_id=org_id,
                rule_id=rule.id,
                status="Failed",
                details=f"Rule execution failed: {exc}",
            ))
            failed += 1
            logger.exception("Automation rule execution failed for rule %s", rule.id)
    return {"successful": successful, "failed": failed}

def deliver_reminder(db: Session, reminder: Reminder) -> bool:
    invoice = db.query(Invoice).filter(
        Invoice.id == reminder.invoice_id,
        Invoice.organization_id == reminder.organization_id,
    ).first()
    failure = None
    if not invoice:
        failure = "Invoice not found"
    elif invoice.status == InvoiceStatus.disputed:
        failure = "Reminders are disabled for paid or disputed invoices"
    elif invoice.total - sum((payment.amount for payment in db.query(Payment).filter(
        Payment.invoice_id == invoice.id
    ).all()), Decimal("0")) <= 0:
        failure = "Reminders are disabled for paid or disputed invoices"
    elif not invoice.customer.communication_enabled:
        failure = "Customer communication preferences disable reminders"
    else:
        smtp_host = os.getenv("SMTP_HOST")
        smtp_user = os.getenv("SMTP_USER")
        smtp_password = os.getenv("SMTP_PASSWORD")
        if not smtp_host or not smtp_user or not smtp_password:
            failure = "Email integration is not configured"
        else:
            try:
                smtp_port = int(os.getenv("SMTP_PORT", "587"))
                if not 1 <= smtp_port <= 65535:
                    raise ValueError("Invalid SMTP port")
                message = EmailMessage()
                message["Subject"] = f"Payment reminder: Invoice {invoice.invoice_number}"
                message["From"] = os.getenv("SMTP_FROM", smtp_user)
                message["To"] = invoice.customer.email
                message.set_content(
                    f"Your invoice {invoice.invoice_number} for {invoice.total} is due {invoice.due_date.isoformat()}."
                )
                with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                    server.starttls()
                    server.login(smtp_user, smtp_password)
                    server.send_message(message)
                reminder.status = "Sent"
                reminder.sent_at = datetime.now(timezone.utc)
                reminder.error = None
                db.add(EmailLog(
                    organization_id=reminder.organization_id,
                    invoice_id=invoice.id,
                    recipient=invoice.customer.email,
                    subject=message["Subject"],
                    status="Sent",
                ))
                return True
            except Exception as exc:
                failure = f"Email delivery failed: {exc}"
    reminder.status = "Failed"
    reminder.error = failure
    db.add(EmailLog(
        organization_id=reminder.organization_id,
        invoice_id=invoice.id if invoice else None,
        recipient=invoice.customer.email if invoice else "",
        subject=f"Payment reminder: Invoice {invoice.invoice_number}" if invoice else "Payment reminder",
        status="Failed",
        error=failure,
    ))
    return False

def run_scheduled_automations():
    db = SessionLocal()
    try:
        organization_ids = [row[0] for row in db.query(OrganizationMember.organization_id).distinct().all()]
        for org_id in organization_ids:
            execute_automation_rules(db, org_id)
        pending = db.query(Reminder).filter(
            Reminder.status == "Pending",
            Reminder.scheduled_for <= datetime.now(timezone.utc),
        ).all()
        for reminder in pending:
            delivered = deliver_reminder(db, reminder)
            if not delivered:
                db.add(AutomationRun(
                    organization_id=reminder.organization_id,
                    rule_id=None,
                    status="Failed",
                    details=f"Reminder delivery failed: {reminder.error}",
                ))
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Scheduled automation cycle failed")
    finally:
        db.close()

@app.post("/api/automations/runs")
def execute_automation(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    result = execute_automation_rules(db, org_id)
    db.commit()
    return result

@app.post("/api/automations/runs/{run_id}/retry")
def retry_automation_run(run_id: str, auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    failed_run = db.query(AutomationRun).filter(
        AutomationRun.id == run_id,
        AutomationRun.organization_id == org_id,
        AutomationRun.status == "Failed",
    ).first()
    if not failed_run:
        raise HTTPException(404, "Failed automation run not found")
    if not failed_run.rule_id:
        raise HTTPException(409, "This failed run cannot be retried as a rule")
    rule = db.query(AutomationRule).filter(
        AutomationRule.id == failed_run.rule_id,
        AutomationRule.organization_id == org_id,
    ).first()
    if not rule:
        raise HTTPException(409, "Automation rule no longer exists")
    result = execute_automation_rules(db, org_id, [rule])
    _audit(db, org_id, user.id, "retry", "automation_run", failed_run.id)
    db.commit()
    return result

@app.get("/api/audit")
def audit(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    return [{"id": r.id, "action": r.action, "entity_type": r.entity_type, "entity_id": r.entity_id,
             "details": r.details, "created_at": r.created_at.isoformat()}
            for r in db.query(AuditLog).filter(AuditLog.organization_id == org_id).order_by(AuditLog.created_at.desc()).limit(200).all()]

@app.get("/api/reports/collections")
def collections_report(auth: AuthUser, db: Session = Depends(get_db)):
    user, org_id = auth
    rows = db.query(Invoice).filter(Invoice.organization_id == org_id).all()
    result = []
    today = date.today()
    for invoice in rows:
        paid = sum((p.amount for p in db.query(Payment).filter(Payment.invoice_id == invoice.id).all()), Decimal("0"))
        balance = invoice.total - paid
        result.append({"invoice_number": invoice.invoice_number, "customer": invoice.customer.company_name,
                       "due_date": invoice.due_date.isoformat(), "days_overdue": max(0, (today - invoice.due_date).days),
                       "balance": str(money(balance)), "status": invoice.status.value})
    return result
