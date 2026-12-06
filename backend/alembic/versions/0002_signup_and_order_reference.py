"""student sign-up fields and order reference sequence

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("student_number", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("course", sa.String(length=120), nullable=True))
    op.create_unique_constraint(op.f("uq_users_student_number"), "users", ["student_number"])
    # Human-friendly order references: CG-1001, CG-1002, ...
    op.execute("CREATE SEQUENCE order_reference_seq START WITH 1001")
    op.alter_column(
        "orders", "reference", server_default=sa.text("'CG-' || nextval('order_reference_seq')")
    )


def downgrade() -> None:
    op.alter_column("orders", "reference", server_default=None)
    op.execute("DROP SEQUENCE order_reference_seq")
    op.drop_constraint(op.f("uq_users_student_number"), "users", type_="unique")
    op.drop_column("users", "course")
    op.drop_column("users", "student_number")
