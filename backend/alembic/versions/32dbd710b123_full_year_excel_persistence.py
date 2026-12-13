"""full_year_excel_persistence

Revision ID: 32dbd710b123
Revises: 335dd48e6ccb
Create Date: 2026-12-13 11:20:33.862412

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '32dbd710b123'
down_revision: Union[str, None] = '335dd48e6ccb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('scheduled_activities', sa.Column('sheet_name', sa.String(length=120), nullable=False, server_default='Timetable'))
    op.add_column('scheduled_activities', sa.Column('schedule_date', sa.Date(), nullable=True))
    op.add_column('scheduled_activities', sa.Column('crosses_midnight', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index('ix_sched_user_ver_date', 'scheduled_activities', ['user_id', 'timetable_version_id', 'schedule_date'], unique=False)
    op.create_index(op.f('ix_scheduled_activities_schedule_date'), 'scheduled_activities', ['schedule_date'], unique=False)

    op.add_column('timetable_versions', sa.Column('timetable_name', sa.String(length=200), nullable=False, server_default='Active Timetable'))
    op.add_column('timetable_versions', sa.Column('stored_file_path', sa.String(length=500), nullable=True))
    op.add_column('timetable_versions', sa.Column('file_size_bytes', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('timetable_versions', sa.Column('sheets_imported', sa.Text(), nullable=False, server_default='[]'))
    op.add_column('timetable_versions', sa.Column('unique_dates_count', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('timetable_versions', sa.Column('last_modified_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')))

    with op.batch_alter_table('tracking_sessions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('timetable_version_id', sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f('ix_tracking_sessions_timetable_version_id'), ['timetable_version_id'], unique=False)
        batch_op.create_foreign_key('fk_tracking_sessions_timetable_version_id', 'timetable_versions', ['timetable_version_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('tracking_sessions', schema=None) as batch_op:
        batch_op.drop_constraint('fk_tracking_sessions_timetable_version_id', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_tracking_sessions_timetable_version_id'))
        batch_op.drop_column('timetable_version_id')

    op.drop_column('timetable_versions', 'last_modified_at')
    op.drop_column('timetable_versions', 'unique_dates_count')
    op.drop_column('timetable_versions', 'sheets_imported')
    op.drop_column('timetable_versions', 'file_size_bytes')
    op.drop_column('timetable_versions', 'stored_file_path')
    op.drop_column('timetable_versions', 'timetable_name')

    op.drop_index(op.f('ix_scheduled_activities_schedule_date'), table_name='scheduled_activities')
    op.drop_index('ix_sched_user_ver_date', table_name='scheduled_activities')
    op.drop_column('scheduled_activities', 'crosses_midnight')
    op.drop_column('scheduled_activities', 'schedule_date')
    op.drop_column('scheduled_activities', 'sheet_name')
