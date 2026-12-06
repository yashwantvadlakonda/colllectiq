import os
import tempfile
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

fd, db_path = tempfile.mkstemp(suffix=".db")
os.close(fd)
os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
os.environ["JWT_SECRET"] = "test-secret"

from app.database import Base, engine
from app.main import app, classify_reply, money

Base.metadata.create_all(bind=engine)
client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield

def register(email="owner@example.com"):
    response = client.post("/api/auth/register", json={
        "full_name": "Test Owner",
        "email": email,
        "password": "secure-password",
        "organization_name": "Test Organization",
    })
    assert response.status_code == 200
    return response.json()

def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}

def test_register_login_and_isolation():
    registration = register()
    login = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "secure-password"})
    assert login.status_code == 200
    headers = auth_headers(registration["access_token"])
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    second = register("other@example.com")
    customer = client.post("/api/customers", headers=auth_headers(second["access_token"]), json={
        "company_name": "Second Org", "email": "customer@example.com"
    })
    assert customer.status_code == 201
    first_customers = client.get("/api/customers", headers=auth_headers(registration["access_token"]))
    assert first_customers.json()["items"] == []

def test_customer_creation_and_search():
    auth = register()
    headers = auth_headers(auth["access_token"])
    response = client.post("/api/customers", headers=headers, json={
        "company_name": "Acme Holdings", "email": "billing@acme.com", "phone": "555-0100"
    })
    assert response.status_code == 201
    found = client.get("/api/customers?search=Acme", headers=headers)
    assert found.status_code == 200
    assert found.json()["total"] == 1

def test_invoice_calculation_full_and_partial_payment():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = client.post("/api/customers", headers=headers, json={
        "company_name": "Acme", "email": "billing@acme.com"
    }).json()
    invoice = client.post("/api/invoices", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "INV-100",
        "issue_date": "2026-01-01", "due_date": "2026-01-31", "status": "Sent",
        "items": [{"description": "Services", "quantity": 2, "unit_price": 100, "tax_rate": 10}]
    })
    assert invoice.status_code == 201
    body = invoice.json()
    assert body["subtotal"] == "200.00"
    assert body["tax"] == "20.00"
    assert body["total"] == "220.00"

    partial = client.post("/api/payments", headers=headers, json={
        "invoice_id": body["id"], "amount": 70, "payment_date": "2026-02-01", "method": "ACH"
    })
    assert partial.status_code == 201
    updated = client.get("/api/invoices", headers=headers).json()[0]
    assert updated["balance"] == "150.00"
    assert updated["status"] == "Partially Paid"

    overpayment = client.post("/api/payments", headers=headers, json={
        "invoice_id": body["id"], "amount": 151, "payment_date": "2026-02-02", "method": "ACH"
    })
    assert overpayment.status_code == 422

    full = client.post("/api/payments", headers=headers, json={
        "invoice_id": body["id"], "amount": 150, "payment_date": "2026-02-03", "method": "ACH"
    })
    assert full.status_code == 201
    paid = client.get("/api/invoices", headers=headers).json()[0]
    assert paid["balance"] == "0.00"
    assert paid["status"] == "Paid"

def test_duplicate_invoice_and_reply_classification():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = client.post("/api/customers", headers=headers, json={"company_name": "Acme", "email": "a@acme.com"}).json()
    payload = {"customer_id": customer["id"], "invoice_number": "INV-DUP",
               "issue_date": "2026-01-01", "due_date": "2026-02-01", "status": "Draft",
               "items": [{"description": "Work", "quantity": 1, "unit_price": 50, "tax_rate": 0}]}
    assert client.post("/api/invoices", headers=headers, json=payload).status_code == 201
    assert client.post("/api/invoices", headers=headers, json=payload).status_code == 409
    classification = classify_reply("I sent the payment today")
    assert classification[0] == "Payment completed"

def test_dispute_pause_and_duplicate_reminder_integration():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = client.post("/api/customers", headers=headers, json={"company_name": "Acme", "email": "a@acme.com"}).json()
    invoice = client.post("/api/invoices", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "INV-DSP",
        "issue_date": "2026-01-01", "due_date": "2026-02-01", "status": "Sent",
        "items": [{"description": "Work", "quantity": 1, "unit_price": 50, "tax_rate": 0}]
    }).json()
    dispute = client.post("/api/disputes", headers=headers, json={"invoice_id": invoice["id"], "reason": "Incorrect quantity"})
    assert dispute.status_code == 201
    reminder = client.post(f"/api/reminders/{invoice['id']}/send", headers=headers)
    assert reminder.status_code == 409

def test_money_is_quantized():
    assert money(Decimal("12.345")) == Decimal("12.35")

def create_invoice(headers, customer_id, number="INV-TEST", total="10000.00", due_date=None):
    due = due_date or (date.today() + timedelta(days=14))
    response = client.post("/api/invoices", headers=headers, json={
        "customer_id": customer_id,
        "invoice_number": number,
        "issue_date": (due - timedelta(days=30)).isoformat(),
        "due_date": due.isoformat(),
        "status": "Sent",
        "items": [{"description": "Services", "quantity": 1, "unit_price": total, "tax_rate": 0}],
    })
    assert response.status_code == 201, response.text
    return response.json()

def create_customer(headers, email="billing@example.com"):
    response = client.post("/api/customers", headers=headers, json={
        "company_name": "Test Customer",
        "email": email,
    })
    assert response.status_code == 201, response.text
    return response.json()

def test_auth_rejects_missing_invalid_and_expired_tokens_and_hashes_password():
    from app.database import SessionLocal
    from app.models import User
    from jose import jwt
    from datetime import datetime, timezone, timedelta

    assert client.get("/api/customers").status_code == 401
    registration = register()
    assert client.post("/api/auth/register", json={
        "full_name": "Duplicate", "email": "OWNER@example.com",
        "password": "secure-password", "organization_name": "Duplicate Org",
    }).status_code == 409
    assert client.post("/api/auth/login", json={
        "email": "owner@example.com", "password": "incorrect-password",
    }).status_code == 401
    assert client.get("/api/auth/me", headers=auth_headers("not-a-jwt")).status_code == 401
    expired = jwt.encode(
        {"sub": registration["user"]["id"], "exp": datetime.now(timezone.utc) - timedelta(days=1)},
        "test-secret",
        algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers=auth_headers(expired)).status_code == 401
    db = SessionLocal()
    try:
        user = db.query(User).filter_by(email="owner@example.com").one()
        assert user.password_hash != "secure-password"
        assert user.password_hash.startswith("$2")
    finally:
        db.close()

def test_customer_crud_duplicate_history_and_dependency_delete():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    duplicate = client.post("/api/customers", headers=headers, json={
        "company_name": "Other", "email": "BILLING@example.com",
    })
    assert duplicate.status_code == 409
    updated = client.put(f"/api/customers/{customer['id']}", headers=headers, json={
        "company_name": "Renamed", "email": "new@example.com",
    })
    assert updated.status_code == 200
    assert client.get(f"/api/customers/{customer['id']}", headers=headers).json()["customer"]["company_name"] == "Renamed"
    assert client.delete(f"/api/customers/{customer['id']}", headers=headers).status_code == 204

    customer = create_customer(headers, "invoice@example.com")
    invoice = create_invoice(headers, customer["id"])
    assert client.delete(f"/api/customers/{customer['id']}", headers=headers).status_code == 409
    detail = client.get(f"/api/customers/{customer['id']}", headers=headers).json()
    assert detail["invoices"][0]["id"] == invoice["id"]

def test_exact_payment_scenarios_idempotency_and_persistence():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    payment_date = date.today().isoformat()

    invoice_a = create_invoice(headers, customer["id"], "INV-4000")
    partial_payload = {
        "invoice_id": invoice_a["id"], "amount": "4000.00",
        "payment_date": payment_date, "method": "Bank transfer",
        "transaction_reference": "BANK-A", "idempotency_key": "request-a",
    }
    assert client.post("/api/payments", headers=headers, json=partial_payload).status_code == 201
    dashboard = client.get("/api/dashboard", headers=headers).json()
    assert dashboard["total_outstanding"] == "6000.00"
    assert client.get("/api/invoices", headers=headers).json()[0]["status"] == "Partially Paid"
    assert client.post("/api/payments", headers=headers, json=partial_payload).status_code == 409

    invoice_b = create_invoice(headers, customer["id"], "INV-10000")
    full = client.post("/api/payments", headers=headers, json={
        "invoice_id": invoice_b["id"], "amount": "10000.00",
        "payment_date": payment_date, "method": "ACH", "transaction_reference": "BANK-B",
    })
    assert full.status_code == 201
    paid_invoice = next(i for i in client.get("/api/invoices", headers=headers).json() if i["id"] == invoice_b["id"])
    assert paid_invoice["balance"] == "0.00"
    assert paid_invoice["status"] == "Paid"
    assert client.post("/api/payments", headers=headers, json={
        "invoice_id": invoice_b["id"], "amount": "12000.00",
        "payment_date": payment_date, "method": "ACH", "transaction_reference": "BANK-C",
    }).status_code == 422

def test_invoice_validation_draft_update_overdue_and_dashboard_totals():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    invalid = client.post("/api/invoices", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "BAD",
        "issue_date": "2026-02-02", "due_date": "2026-02-01",
        "items": [{"description": "No", "quantity": 1, "unit_price": 0, "tax_rate": 0}],
    })
    assert invalid.status_code == 422
    past_due = create_invoice(headers, customer["id"], "INV-OVERDUE", "500.00",
                              date.today() - timedelta(days=45))
    assert past_due["status"] == "Overdue"
    dashboard = client.get("/api/dashboard", headers=headers).json()
    assert dashboard["total_invoices"] == 1
    assert dashboard["total_overdue"] == "500.00"
    assert dashboard["aging"]["31-60"] == "500.00"

    draft = client.post("/api/invoices", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "INV-DRAFT",
        "issue_date": "2026-01-01", "due_date": "2026-02-01", "status": "Draft",
        "items": [{"description": "Work", "quantity": 2, "unit_price": 25, "tax_rate": 10}],
    }).json()
    revised = client.put(f"/api/invoices/{draft['id']}", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "INV-DRAFT",
        "issue_date": "2026-01-01", "due_date": "2026-02-01", "status": "Sent",
        "items": [
            {"description": "Work A", "quantity": 2, "unit_price": 25, "tax_rate": 10},
            {"description": "Work B", "quantity": 1, "unit_price": 50, "tax_rate": 0},
        ],
    })
    assert revised.status_code == 200
    assert revised.json()["subtotal"] == "100.00"
    assert revised.json()["tax"] == "5.00"
    assert len(revised.json()["items"]) == 2

def test_csv_import_duplicate_validation_and_pdf_upload(tmp_path, monkeypatch):
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers, "csv@example.com")
    content = (
        "invoice_number,customer_email,issue_date,due_date,description,quantity,unit_price,tax_rate\n"
        "CSV-1,csv@example.com,2026-01-01,2026-02-01,Services,2,100,10\n"
        "CSV-1,csv@example.com,2026-01-01,2026-02-01,Services,2,100,10\n"
        "CSV-BAD,csv@example.com,2026-02-02,2026-02-01,Services,1,100,0\n"
    )
    imported = client.post("/api/invoices/import/csv", headers=headers,
                           files={"file": ("invoices.csv", content, "text/csv")})
    assert imported.status_code == 200
    assert imported.json()["imported"] == 1
    assert imported.json()["duplicates"] == ["CSV-1"]
    assert len(imported.json()["errors"]) == 1
    invoice = client.get("/api/invoices", headers=headers).json()[0]
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    valid_pdf = b"%PDF-1.4\n% test-only file\n"
    uploaded = client.post(f"/api/invoices/{invoice['id']}/attachment", headers=headers,
                           files={"file": ("proof.pdf", valid_pdf, "application/pdf")})
    assert uploaded.status_code == 201
    downloaded = client.get(f"/api/invoices/{invoice['id']}/attachment", headers=headers)
    assert downloaded.status_code == 200
    assert downloaded.content == valid_pdf
    invalid = client.post(f"/api/invoices/{invoice['id']}/attachment", headers=headers,
                          files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert invalid.status_code == 415

def test_reply_classification_stored_with_human_review():
    auth = register()
    headers = auth_headers(auth["access_token"])
    expected = [
        ("I have completed the payment.", "Payment completed"),
        ("I will pay next Monday.", "Promise to pay"),
        ("The invoice amount is incorrect.", "Invoice dispute"),
        ("Please send me another invoice copy.", "Request for invoice copy"),
    ]
    for text, classification in expected:
        response = client.post("/api/replies", headers=headers, json={"message": text})
        assert response.status_code == 200
        assert response.json()["classification"] == classification
        assert response.json()["requires_human_review"] is False
    unclear = client.post("/api/replies", headers=headers, json={"message": "Can you call me?"})
    assert unclear.json()["requires_human_review"] is True
    assert unclear.json()["classification"] == "General enquiry"
    stored = client.get("/api/replies", headers=headers).json()
    assert len(stored) == 5

def test_disputes_pause_reminders_and_audit_transitions(monkeypatch):
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    invoice = create_invoice(headers, customer["id"], "INV-DISPUTE")
    dispute = client.post("/api/disputes", headers=headers, json={
        "invoice_id": invoice["id"], "reason": "Amount is incorrect", "assigned_to": "reviewer",
    })
    assert dispute.status_code == 201
    assert dispute.json()["assigned_to"] == "reviewer"
    monkeypatch.delenv("SMTP_HOST", raising=False)
    assert client.post(f"/api/reminders/{invoice['id']}/send", headers=headers).status_code == 409
    updated = client.put(f"/api/disputes/{dispute.json()['id']}/status?status=Under%20Review",
                         headers=headers)
    assert updated.status_code == 200
    resolved = client.put(f"/api/disputes/{dispute.json()['id']}/status?status=Resolved",
                           headers=headers)
    assert resolved.status_code == 200
    assert client.post(f"/api/reminders/{invoice['id']}/send", headers=headers).status_code == 503
    audit = client.get("/api/audit", headers=headers).json()
    assert any("Under Review" in (entry["details"] or "") for entry in audit)

def test_automation_rules_schedule_once_and_disallow_drafts():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    past_due = create_invoice(headers, customer["id"], "INV-RULE", "100.00",
                              date.today() - timedelta(days=7))
    client.post("/api/invoices", headers=headers, json={
        "customer_id": customer["id"], "invoice_number": "INV-DRAFT-RULE",
        "issue_date": "2026-01-01", "due_date": date.today().isoformat(), "status": "Draft",
        "items": [{"description": "Draft", "quantity": 1, "unit_price": 50, "tax_rate": 0}],
    })
    rule = client.post("/api/automations/rules", headers=headers, json={
        "name": "Seven day follow-up", "trigger_type": "after_due", "offset_days": 7,
    })
    assert rule.status_code == 201
    assert client.post("/api/automations/runs", headers=headers).json()["successful"] == 1
    assert client.post("/api/automations/runs", headers=headers).json()["successful"] == 1
    reminders = client.get("/api/reminders", headers=headers).json()
    assert len(reminders) == 1
    assert reminders[0]["status"] == "Pending"
    assert reminders[0]["invoice_id"] == past_due["id"]
    assert len(client.get("/api/automations/runs", headers=headers).json()) == 2

def test_reconciliation_import_duplicate_ambiguous_and_confirm():
    auth = register()
    headers = auth_headers(auth["access_token"])
    customer = create_customer(headers)
    invoice = create_invoice(headers, customer["id"], "INV-RECON", "1000.00")
    payment_body = {
        "invoice_id": invoice["id"], "amount": "100.00", "payment_date": date.today().isoformat(),
        "method": "Bank transfer",
    }
    first = client.post("/api/payments", headers=headers, json=payment_body)
    second = client.post("/api/payments", headers=headers, json=payment_body)
    assert first.status_code == second.status_code == 201
    content = (
        "transaction_date,amount,reference\n"
        f"{date.today().isoformat()},100.00,\n"
        f"{date.today().isoformat()},100.00,\n"
    )
    imported = client.post("/api/reconciliation/import", headers=headers,
                           files={"file": ("bank.csv", content, "text/csv")})
    assert imported.status_code == 200
    assert imported.json()["imported"] == 1
    assert imported.json()["duplicates"] == 1
    transaction = client.get("/api/reconciliation", headers=headers).json()[0]
    assert transaction["status"] == "Ambiguous"
    assert len(transaction["candidates"]) == 2
    assert client.post(f"/api/reconciliation/{transaction['id']}/confirm", headers=headers).status_code == 409
    chosen = transaction["candidates"][0]["id"]
    confirmed = client.post(
        f"/api/reconciliation/{transaction['id']}/confirm?payment_id={chosen}",
        headers=headers,
    )
    assert confirmed.status_code == 200
    assert client.post(
        f"/api/reconciliation/{transaction['id']}/confirm?payment_id={chosen}",
        headers=headers,
    ).status_code == 409

def test_reconciliation_rejects_invalid_csv_and_org_access():
    first_user = register()
    first_headers = auth_headers(first_user["access_token"])
    second_user = register("second@example.com")
    second_headers = auth_headers(second_user["access_token"])
    customer = create_customer(first_headers)
    invoice = create_invoice(first_headers, customer["id"], "INV-ISOLATION")
    assert client.get(f"/api/invoices", headers=second_headers).json() == []
    assert client.get(f"/api/customers/{customer['id']}", headers=second_headers).status_code == 404
    assert client.post("/api/payments", headers=second_headers, json={
        "invoice_id": invoice["id"], "amount": "1.00", "payment_date": date.today().isoformat(), "method": "ACH",
    }).status_code == 404
    invalid = client.post("/api/reconciliation/import", headers=first_headers,
                          files={"file": ("bad.csv", "wrong,headers\n1,2\n", "text/csv")})
    assert invalid.status_code == 422
