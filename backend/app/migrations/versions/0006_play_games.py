from alembic import op
import sqlalchemy as sa
import app.db

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('play_games',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('kid_id', sa.Integer(), nullable=False),
    sa.Column('elder_id', sa.Integer(), nullable=False),
    sa.Column('board', sa.String(length=9), nullable=False),
    sa.Column('turn', sa.String(length=5), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.Column('updated_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['elder_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['kid_id'], ['members.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('play_games', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_play_games_elder_id'), ['elder_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_play_games_family_id'), ['family_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_play_games_kid_id'), ['kid_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('play_games', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_play_games_kid_id'))
        batch_op.drop_index(batch_op.f('ix_play_games_family_id'))
        batch_op.drop_index(batch_op.f('ix_play_games_elder_id'))

    op.drop_table('play_games')
