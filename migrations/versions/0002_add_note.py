"""Add note column"""
from alembic import op
import sqlalchemy as sa

revision = "0002_add_note"
down_revision = "0001_init"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("calculations", sa.Column("note", sa.String(200), nullable=True))


def downgrade():
    op.drop_column("calculations", "note")
