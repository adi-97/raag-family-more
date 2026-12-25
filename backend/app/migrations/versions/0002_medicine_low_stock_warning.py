from alembic import op
import sqlalchemy as sa


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('medicines', schema=None) as batch_op:
        batch_op.add_column(sa.Column('low_warned_on', sa.Date(), nullable=True))



def downgrade() -> None:
    with op.batch_alter_table('medicines', schema=None) as batch_op:
        batch_op.drop_column('low_warned_on')

