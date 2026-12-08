"""DB-level invariants: slot count can't go negative, status values are closed sets

Revision ID: 0004
Revises: 0003
"""
from typing import Sequence, Union

from alembic import op

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Repair any rows that would violate the new rules before adding them.
    op.execute("UPDATE teams SET slots_open = 0 WHERE slots_open < 0")
    op.execute("UPDATE teams SET status = 'closed' WHERE status NOT IN ('open', 'full', 'closed')")
    with op.batch_alter_table('teams') as b:
        b.create_check_constraint('ck_teams_slots_nonneg', 'slots_open >= 0')
        b.create_check_constraint('ck_teams_status', "status IN ('open', 'full', 'closed')")
    with op.batch_alter_table('applications') as b:
        b.create_check_constraint('ck_applications_status',
                                  "status IN ('pending', 'accepted', 'rejected', 'withdrawn')")


def downgrade() -> None:
    with op.batch_alter_table('applications') as b:
        b.drop_constraint('ck_applications_status', type_='check')
    with op.batch_alter_table('teams') as b:
        b.drop_constraint('ck_teams_status', type_='check')
        b.drop_constraint('ck_teams_slots_nonneg', type_='check')
