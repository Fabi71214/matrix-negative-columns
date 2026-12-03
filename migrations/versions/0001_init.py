"""Initial tables"""
from alembic import op
import sqlalchemy as sa

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("username", sa.String(50), unique=True, nullable=False),
                    sa.Column("full_name", sa.String(100), nullable=False))
    op.create_table("user_settings", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True),
                    sa.Column("indexing_mode", sa.Integer(), nullable=False, server_default="0"),
                    sa.Column("default_sort", sa.String(20), nullable=False, server_default="date_desc"),
                    sa.Column("only_negative", sa.Boolean(), nullable=False, server_default="0"))
    op.create_table("calculations", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
                    sa.Column("title", sa.String(100), nullable=False),
                    sa.Column("rows_count", sa.Integer(), nullable=False),
                    sa.Column("cols_count", sa.Integer(), nullable=False),
                    sa.Column("matrix_json", sa.Text(), nullable=False),
                    sa.Column("negative_cols_json", sa.Text(), nullable=False),
                    sa.Column("negative_count", sa.Integer(), nullable=False, server_default="0"),
                    sa.Column("calc_date", sa.String(10), nullable=False))
    op.create_table("tags", sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("name", sa.String(40), unique=True, nullable=False))
    op.create_table("calc_tags",
                    sa.Column("calc_id", sa.Integer(), sa.ForeignKey("calculations.id", ondelete="CASCADE"), primary_key=True),
                    sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True))


def downgrade():
    for tbl in ("calc_tags", "tags", "calculations", "user_settings", "users"):
        op.drop_table(tbl)
