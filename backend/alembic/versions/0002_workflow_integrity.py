"""Add attachment and workflow idempotency fields.

Revision ID: 0002_workflow_integrity
Revises: 0001_initial
"""
from alembic import op
from sqlalchemy import Column, String, inspect

revision = "0002_workflow_integrity"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    if "attachment_path" not in {column["name"] for column in inspector.get_columns("invoices")}:
        op.add_column("invoices", Column("attachment_path", String(500), nullable=True))
    if "idempotency_key" not in {column["name"] for column in inspector.get_columns("payments")}:
        op.add_column("payments", Column("idempotency_key", String(200), nullable=True))
    if "idempotency_key" not in {column["name"] for column in inspector.get_columns("reminders")}:
        op.add_column("reminders", Column("idempotency_key", String(300), nullable=True))
    inspector = inspect(bind)
    for table, index_name, columns in (
        ("payments", "uq_payment_idempotency", ["organization_id", "idempotency_key"]),
        ("reminders", "uq_reminder_idempotency", ["organization_id", "idempotency_key"]),
    ):
        existing = {index["name"] for index in inspector.get_indexes(table)}
        constraints = {constraint["name"] for constraint in inspector.get_unique_constraints(table)}
        if index_name not in existing and index_name not in constraints:
            op.create_index(index_name, table, columns, unique=True)

def downgrade():
    bind = op.get_bind()
    inspector = inspect(bind)
    for table, index_name in (
        ("payments", "uq_payment_idempotency"),
        ("reminders", "uq_reminder_idempotency"),
    ):
        if index_name in {index["name"] for index in inspector.get_indexes(table)}:
            op.drop_index(index_name, table_name=table)
    for table, column in (
        ("invoices", "attachment_path"),
        ("payments", "idempotency_key"),
        ("reminders", "idempotency_key"),
    ):
        if column in {item["name"] for item in inspect(bind).get_columns(table)}:
            op.drop_column(table, column)
