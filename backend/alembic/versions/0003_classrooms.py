"""classrooms"""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "class_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("lecture_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(["lecture_id"], ["lectures.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_class_events_lecture_id"), "class_events", ["lecture_id"], unique=False)
    op.create_table(
        "participants",
        sa.Column("lecture_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(["lecture_id"], ["lectures.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("lecture_id", "user_id"),
    )
    op.create_index(op.f("ix_participants_user_id"), "participants", ["user_id"], unique=False)
    op.add_column("lectures", sa.Column("state", sa.String(length=12), nullable=True))
    op.add_column("lectures", sa.Column("code", sa.String(length=16), nullable=True))
    op.add_column("lectures", sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("lectures_code_key", "lectures", ["code"])


def downgrade():
    op.drop_constraint("lectures_code_key", "lectures", type_="unique")
    op.drop_column("lectures", "ended_at")
    op.drop_column("lectures", "code")
    op.drop_column("lectures", "state")
    op.drop_index(op.f("ix_participants_user_id"), table_name="participants")
    op.drop_table("participants")
    op.drop_index(op.f("ix_class_events_lecture_id"), table_name="class_events")
    op.drop_table("class_events")
