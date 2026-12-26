from alembic import op
import sqlalchemy as sa
import app.db

revision = '0008'
down_revision = '0007'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('medical_documents', schema=None) as batch_op:
        batch_op.add_column(sa.Column('explained_at', app.db.UTCDateTime(), nullable=True))
    with op.batch_alter_table('medicines', schema=None) as batch_op:
        batch_op.add_column(sa.Column('document_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_medicines_document_id'), ['document_id'], unique=False)
        batch_op.create_foreign_key('fk_medicines_document_id', 'medical_documents', ['document_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('medicines', schema=None) as batch_op:
        batch_op.drop_constraint('fk_medicines_document_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_medicines_document_id'))
        batch_op.drop_column('document_id')
    with op.batch_alter_table('medical_documents', schema=None) as batch_op:
        batch_op.drop_column('explained_at')
