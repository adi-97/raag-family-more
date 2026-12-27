from alembic import op
import sqlalchemy as sa

revision = '0014'
down_revision = '0013'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('family_invites', schema=None) as batch_op:
        batch_op.add_column(sa.Column('member_role', sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('family_invites', schema=None) as batch_op:
        batch_op.drop_column('member_role')
