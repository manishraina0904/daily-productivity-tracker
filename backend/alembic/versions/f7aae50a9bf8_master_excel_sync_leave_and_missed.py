"""master_excel_sync_leave_and_missed

Revision ID: f7aae50a9bf8
Revises: 4504fd651eca
Create Date: 2026-12-13 12:59:22.046719

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f7aae50a9bf8'
down_revision: Union[str, None] = '4504fd651eca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'leave_records',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('leave_date', sa.Date(), nullable=False),
        sa.Column('leave_type', sa.String(length=20), nullable=False, server_default='leave'),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'leave_date', name='uq_leave_user_date'),
    )
    op.create_index(op.f('ix_leave_records_id'), 'leave_records', ['id'], unique=False)
    op.create_index(op.f('ix_leave_records_leave_date'), 'leave_records', ['leave_date'], unique=False)
    op.create_index(op.f('ix_leave_records_user_id'), 'leave_records', ['user_id'], unique=False)

    op.drop_index(op.f('ix_staged_excel_uploads_user_id'), table_name='staged_excel_uploads')
    op.drop_table('staged_excel_uploads')

    op.add_column('daily_activity_statuses', sa.Column('timetable_version_id', sa.Integer(), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('activity_name_snapshot', sa.String(length=200), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('category_name_snapshot', sa.String(length=100), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('start_time_snapshot', sa.String(length=5), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('end_time_snapshot', sa.String(length=5), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('planned_duration_minutes_snapshot', sa.Integer(), nullable=True))
    op.add_column('daily_activity_statuses', sa.Column('auto_detected', sa.Boolean(), nullable=False, server_default=sa.false()))

    op.add_column('timetable_versions', sa.Column('file_hash', sa.String(length=64), nullable=True))
    op.create_index(op.f('ix_timetable_versions_file_hash'), 'timetable_versions', ['file_hash'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_timetable_versions_file_hash'), table_name='timetable_versions')
    op.drop_column('timetable_versions', 'file_hash')

    op.drop_column('daily_activity_statuses', 'auto_detected')
    op.drop_column('daily_activity_statuses', 'planned_duration_minutes_snapshot')
    op.drop_column('daily_activity_statuses', 'end_time_snapshot')
    op.drop_column('daily_activity_statuses', 'start_time_snapshot')
    op.drop_column('daily_activity_statuses', 'category_name_snapshot')
    op.drop_column('daily_activity_statuses', 'activity_name_snapshot')
    op.drop_column('daily_activity_statuses', 'timetable_version_id')

    op.create_table(
        'staged_excel_uploads',
        sa.Column('token', sa.VARCHAR(length=120), nullable=False),
        sa.Column('user_id', sa.INTEGER(), nullable=False),
        sa.Column('filename', sa.VARCHAR(length=255), nullable=False),
        sa.Column('file_bytes', sa.BLOB(), nullable=False),
        sa.Column('created_at', sa.DATETIME(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('token'),
    )
    op.create_index(op.f('ix_staged_excel_uploads_user_id'), 'staged_excel_uploads', ['user_id'], unique=False)

    op.drop_index(op.f('ix_leave_records_user_id'), table_name='leave_records')
    op.drop_index(op.f('ix_leave_records_leave_date'), table_name='leave_records')
    op.drop_index(op.f('ix_leave_records_id'), table_name='leave_records')
    op.drop_table('leave_records')
