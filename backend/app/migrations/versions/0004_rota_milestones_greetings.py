from alembic import op
import sqlalchemy as sa
import app.db

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('rota',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('area', sa.String(length=16), nullable=False),
    sa.Column('member_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('family_id', 'area')
    )
    with op.batch_alter_table('rota', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_rota_family_id'), ['family_id'], unique=False)

    op.create_table('occasions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('elder_id', sa.Integer(), nullable=False),
    sa.Column('reminder_id', sa.Integer(), nullable=True),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('on_date', sa.Date(), nullable=False),
    sa.Column('notified_for', sa.Date(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['elder_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['reminder_id'], ['reminders.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('occasions', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_occasions_elder_id'), ['elder_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_occasions_family_id'), ['family_id'], unique=False)

    op.create_table('greetings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('family_id', sa.Integer(), nullable=False),
    sa.Column('occasion_id', sa.Integer(), nullable=False),
    sa.Column('from_member_id', sa.Integer(), nullable=False),
    sa.Column('for_date', sa.Date(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('elder_text', sa.Text(), nullable=True),
    sa.Column('created_at', app.db.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['family_id'], ['families.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['from_member_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['occasion_id'], ['occasions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('greetings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_greetings_family_id'), ['family_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_greetings_occasion_id'), ['occasion_id'], unique=False)

    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.add_column(sa.Column('assigned_to_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_alerts_assigned_to_id', 'members', ['assigned_to_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('needs', schema=None) as batch_op:
        batch_op.add_column(sa.Column('assigned_to_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_needs_assigned_to_id', 'members', ['assigned_to_id'], ['id'], ondelete='SET NULL')

    with op.batch_alter_table('postcards', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kind', sa.String(length=16), server_default='postcard', nullable=False))
        batch_op.add_column(sa.Column('about_child_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_postcards_about_child_id', 'members', ['about_child_id'], ['id'], ondelete='SET NULL')



def downgrade() -> None:
    with op.batch_alter_table('postcards', schema=None) as batch_op:
        batch_op.drop_constraint('fk_postcards_about_child_id', type_='foreignkey')
        batch_op.drop_column('about_child_id')
        batch_op.drop_column('kind')

    with op.batch_alter_table('needs', schema=None) as batch_op:
        batch_op.drop_constraint('fk_needs_assigned_to_id', type_='foreignkey')
        batch_op.drop_column('assigned_to_id')

    with op.batch_alter_table('alerts', schema=None) as batch_op:
        batch_op.drop_constraint('fk_alerts_assigned_to_id', type_='foreignkey')
        batch_op.drop_column('assigned_to_id')

    with op.batch_alter_table('greetings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_greetings_occasion_id'))
        batch_op.drop_index(batch_op.f('ix_greetings_family_id'))

    op.drop_table('greetings')
    with op.batch_alter_table('occasions', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_occasions_family_id'))
        batch_op.drop_index(batch_op.f('ix_occasions_elder_id'))

    op.drop_table('occasions')
    with op.batch_alter_table('rota', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_rota_family_id'))

    op.drop_table('rota')
