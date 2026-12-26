from alembic import op
import sqlalchemy as sa
import app.db

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('kid_questions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('child_id', sa.Integer(), nullable=False),
    sa.Column('elder_id', sa.Integer(), nullable=False),
    sa.Column('text', sa.String(length=200), nullable=False),
    sa.Column('language', sa.String(length=16), nullable=False),
    sa.Column('status', sa.String(length=12), nullable=False),
    sa.Column('tries', sa.Integer(), nullable=False),
    sa.Column('story_id', sa.Integer(), nullable=True),
    sa.Column('asked_call_id', sa.Integer(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.Column('answered_at', app.db.UTCDateTime(), nullable=True),
    sa.ForeignKeyConstraint(['asked_call_id'], ['calls.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['child_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['elder_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['story_id'], ['stories.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('kid_questions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_kid_questions_child_id'), ['child_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_kid_questions_elder_id'), ['elder_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_kid_questions_family_id'), ['family_id'], unique=False)

    op.create_table('story_clips',
    sa.Column('story_id', sa.Integer(), nullable=False),
    sa.Column('data', sa.LargeBinary(), nullable=False),
    sa.Column('content_type', sa.String(length=40), nullable=False),
    sa.Column('seconds', sa.Integer(), nullable=False),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['story_id'], ['stories.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('story_id')
    )


def downgrade() -> None:
    op.drop_table('story_clips')
    with op.batch_alter_table('kid_questions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_kid_questions_family_id'))
        batch_op.drop_index(batch_op.f('ix_kid_questions_elder_id'))
        batch_op.drop_index(batch_op.f('ix_kid_questions_child_id'))

    op.drop_table('kid_questions')
