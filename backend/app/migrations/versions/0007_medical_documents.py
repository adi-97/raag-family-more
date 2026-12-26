from alembic import op
import sqlalchemy as sa
import app.db

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('medical_documents',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('member_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=24), nullable=False),
    sa.Column('filename', sa.String(length=200), nullable=False),
    sa.Column('content_type', sa.String(length=32), nullable=False),
    sa.Column('data', sa.LargeBinary(), nullable=False),
    sa.Column('job_id', sa.String(length=80), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('result', sa.JSON(), nullable=True),
    sa.Column('confidence', sa.JSON(), nullable=True),
    sa.Column('checked_at', app.db.UTCDateTime(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('medical_documents', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_medical_documents_family_id'), ['family_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_medical_documents_member_id'), ['member_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('medical_documents', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_medical_documents_member_id'))
        batch_op.drop_index(batch_op.f('ix_medical_documents_family_id'))

    op.drop_table('medical_documents')
