"""Initial schema

Revision ID: 001
"""
from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tables are created via Base.metadata.create_all on startup.
    # This migration exists for Alembic workflow compatibility.
    pass


def downgrade() -> None:
    pass
