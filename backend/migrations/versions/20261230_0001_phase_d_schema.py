"""Phase D schema baseline and MVP compatibility columns."""
from alembic import op
from sqlalchemy import inspect
from app.database import Base
from app import models

revision = "20261230_0001"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    # Create all tables absent from an existing MVP database.
    Base.metadata.create_all(bind=bind)
    columns = {c["name"] for c in inspect(bind).get_columns("proposals")}
    required = {
        "workflow_stage": "VARCHAR(40) NOT NULL DEFAULT 'intake'",
        "workflow_version": "INTEGER NOT NULL DEFAULT 1",
        "content_version": "INTEGER NOT NULL DEFAULT 1",
        "quorum_minimum": "INTEGER NOT NULL DEFAULT 1",
        "consensus_high_threshold": "FLOAT NOT NULL DEFAULT 0.8",
        "consensus_medium_threshold": "FLOAT NOT NULL DEFAULT 0.5",
    }
    for name, definition in required.items():
        if name not in columns:
            op.execute(f"ALTER TABLE proposals ADD COLUMN {name} {definition}")

def downgrade():
    # Deliberately non-destructive: this baseline adopts pre-existing MVP tables.
    pass
