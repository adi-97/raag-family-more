from alembic import op
import sqlalchemy as sa
import app.db

revision = '0017'
down_revision = '0016'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table('pairing_codes')
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.add_column(sa.Column('login_id', sa.String(length=32), nullable=True))
        batch_op.create_index(batch_op.f('ix_members_login_id'), ['login_id'], unique=True)


def downgrade() -> None:
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_members_login_id'))
        batch_op.drop_column('login_id')
    op.create_table('pairing_codes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('member_id', sa.Integer(), nullable=False),
    sa.Column('code_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', app.db.UTCDateTime(), nullable=False),
    sa.Column('used_at', app.db.UTCDateTime(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('pairing_codes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_pairing_codes_code_hash'), ['code_hash'], unique=True)
        batch_op.create_index(batch_op.f('ix_pairing_codes_family_id'), ['family_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_pairing_codes_member_id'), ['member_id'], unique=False)
