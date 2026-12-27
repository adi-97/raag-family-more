from alembic import op
import sqlalchemy as sa
import app.db

revision = '0015'
down_revision = '0014'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('kid_updates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('child_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['child_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('kid_updates', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_kid_updates_child_id'), ['child_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_kid_updates_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_kid_updates_family_id'), ['family_id'], unique=False)


def downgrade() -> None:
    op.drop_table('kid_updates')
