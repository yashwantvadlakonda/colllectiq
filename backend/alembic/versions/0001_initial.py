"""Create initial CollectIQ schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-05
"""
from typing import Union, Sequence
from alembic import op
from sqlalchemy import pool

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    from app.database import Base
    import app.models
    Base.metadata.create_all(bind=bind)

def downgrade() -> None:
    bind = op.get_bind()
    from app.database import Base
    import app.models
    Base.metadata.drop_all(bind=bind)
