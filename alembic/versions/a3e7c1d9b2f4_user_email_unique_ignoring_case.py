"""user email unique ignoring case

Revision ID: a3e7c1d9b2f4
Revises: 9b1d4f6e7a8c
Create Date: 2026-12-12 00:00:00.000000

Written by hand: autogenerate does not handle indexes on expressions well.
The upgrade fails if two emails differ only in capitals; resolve those by hand first.
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a3e7c1d9b2f4"
down_revision: Union[str, Sequence[str], None] = "9b1d4f6e7a8c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _email_unique_constraint_name() -> str | None:
    # The old constraint was created without a name, so its name depends on how the database was built:
    # "users_email_key" (Postgres default) on older databases, "uq_users_email" (the naming convention in
    # app/db/base.py) on databases built from these migrations, as in CI.
    inspector = sa.inspect(op.get_bind())
    for constraint in inspector.get_unique_constraints("users"):
        if constraint["column_names"] == ["email"]:
            return constraint["name"]
    return None


def upgrade() -> None:
    """Upgrade schema."""
    old_name = _email_unique_constraint_name()
    if old_name is not None:
        op.drop_constraint(old_name, "users", type_="unique")
    op.create_index("uq_users_email_lower", "users", [sa.text("lower(email)")], unique=True)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("uq_users_email_lower", table_name="users")
    op.create_unique_constraint("uq_users_email", "users", ["email"])
