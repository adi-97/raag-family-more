from alembic import op
import sqlalchemy as sa
import app.db

revision = '0012'
down_revision = '0011'
branch_labels = None
depends_on = None

NAMING = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}


def _payer_fk_name() -> str:
    if op.get_bind().dialect.name == 'sqlite':
        return 'fk_bills_payer_id_members'
    return 'bills_payer_id_fkey'


def upgrade() -> None:
    with op.batch_alter_table('bills', schema=None, naming_convention=NAMING) as batch_op:
        batch_op.add_column(sa.Column('due_day', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('prev_due', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('prev_paid_on', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('prev_paid_paise', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('paid_expense_id', sa.Integer(), nullable=True))
        batch_op.alter_column('payer_id', existing_type=sa.Integer(), nullable=True)
        batch_op.drop_constraint(_payer_fk_name(), type_='foreignkey')
        batch_op.create_foreign_key('fk_bills_payer_id_members', 'members', ['payer_id'], ['id'], ondelete='SET NULL')
        batch_op.create_foreign_key('fk_bills_paid_expense_id_expenses', 'expenses', ['paid_expense_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('bills', schema=None, naming_convention=NAMING) as batch_op:
        batch_op.drop_constraint('fk_bills_paid_expense_id_expenses', type_='foreignkey')
        batch_op.drop_constraint('fk_bills_payer_id_members', type_='foreignkey')
        batch_op.create_foreign_key('fk_bills_payer_id_members', 'members', ['payer_id'], ['id'], ondelete='CASCADE')
        batch_op.alter_column('payer_id', existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column('paid_expense_id')
        batch_op.drop_column('prev_paid_paise')
        batch_op.drop_column('prev_paid_on')
        batch_op.drop_column('prev_due')
        batch_op.drop_column('due_day')
