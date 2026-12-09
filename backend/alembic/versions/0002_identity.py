"""identity"""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint("role in ('teacher','student')"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.add_column("subjects", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.drop_constraint(op.f("subjects_name_key"), "subjects", type_="unique")
    op.create_index(op.f("ix_subjects_owner_id"), "subjects", ["owner_id"], unique=False)
    op.create_unique_constraint("subjects_owner_id_name_key", "subjects", ["owner_id", "name"])
    op.create_foreign_key("subjects_owner_id_fkey", "subjects", "users", ["owner_id"], ["id"])


def downgrade():
    op.drop_constraint("subjects_owner_id_fkey", "subjects", type_="foreignkey")
    op.drop_constraint("subjects_owner_id_name_key", "subjects", type_="unique")
    op.drop_index(op.f("ix_subjects_owner_id"), table_name="subjects")
    op.create_unique_constraint(
        op.f("subjects_name_key"), "subjects", ["name"], postgresql_nulls_not_distinct=False
    )
    op.drop_column("subjects", "owner_id")
    op.drop_table("users")
