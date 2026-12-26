from alembic import op
import sqlalchemy as sa
import app.db

revision = '0010'
down_revision = '0009'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('pets',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('carer_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('species', sa.String(length=16), nullable=False),
    sa.Column('feed_times', sa.JSON(), nullable=False),
    sa.Column('walk_times', sa.JSON(), nullable=False),
    sa.Column('vet_name', sa.String(length=120), nullable=True),
    sa.Column('vet_phone', sa.String(length=32), nullable=True),
    sa.Column('vaccine_due', sa.Date(), nullable=True),
    sa.Column('notes', sa.String(length=300), nullable=True),
    sa.Column('feed_reminder_id', sa.Integer(), nullable=True),
    sa.Column('walk_reminder_id', sa.Integer(), nullable=True),
    sa.Column('vaccine_reminder_id', sa.Integer(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['carer_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['feed_reminder_id'], ['reminders.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['vaccine_reminder_id'], ['reminders.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['walk_reminder_id'], ['reminders.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('pets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_pets_carer_id'), ['carer_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_pets_family_id'), ['family_id'], unique=False)

    op.create_table('plants',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('carer_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('place', sa.String(length=60), nullable=True),
    sa.Column('water_every_days', sa.Integer(), nullable=False),
    sa.Column('water_time', sa.String(length=5), nullable=False),
    sa.Column('starts_on', sa.Date(), nullable=False),
    sa.Column('notes', sa.String(length=300), nullable=True),
    sa.Column('water_reminder_id', sa.Integer(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['carer_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['water_reminder_id'], ['reminders.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('plants', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_plants_carer_id'), ['carer_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_plants_family_id'), ['family_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('plants', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_plants_family_id'))
        batch_op.drop_index(batch_op.f('ix_plants_carer_id'))

    op.drop_table('plants')
    with op.batch_alter_table('pets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_pets_family_id'))
        batch_op.drop_index(batch_op.f('ix_pets_carer_id'))

    op.drop_table('pets')
