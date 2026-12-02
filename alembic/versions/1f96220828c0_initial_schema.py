"""initial schema

Revision ID: 1f96220828c0
Revises: 
Create Date: 2026-08-23 00:03:59.230542

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '1f96220828c0'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: build the full schema from scratch."""
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('phone', sa.String(), nullable=True),
        sa.Column('college', sa.String(), nullable=True),
        sa.Column('branch', sa.String(), nullable=True),
        sa.Column('cgpa', sa.Float(), nullable=True),
        sa.Column('graduation_year', sa.Integer(), nullable=True),
        sa.Column('linkedin_url', sa.String(), nullable=True),
        sa.Column('github_url', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True),
        sa.UniqueConstraint('email', name='uq_users_email'),
    )
    op.create_index(op.f('ix_users_id'), 'users', ['id'], unique=False)
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)

    op.create_table(
        'emails',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('gmail_message_id', sa.String(), nullable=False),
        sa.Column('subject', sa.String(), nullable=True),
        sa.Column('sender', sa.String(), nullable=True),
        sa.Column('body', sa.Text(), nullable=True),
        sa.Column('links', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=False),
        sa.Column('received_time', sa.DateTime(), nullable=True),
        sa.Column('processed', sa.Boolean(), nullable=True),
        sa.Column('processing_stage', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(),
                  server_default=sa.text('now()'), nullable=True),
        sa.UniqueConstraint('gmail_message_id', name='uq_emails_gmail_message_id'),
    )
    op.create_index(op.f('ix_emails_id'), 'emails', ['id'], unique=False)

    op.create_table(
        'resumes',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('file_name', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=False),
        sa.Column('resume_text', sa.Text(), nullable=True),
        sa.Column('parsed_resume', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('parser_version', sa.String(), nullable=True),
        sa.Column('last_parsed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('ats_score', sa.Integer(), nullable=True),
        sa.Column('resume_feedback', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.UniqueConstraint('user_id', name='uq_resumes_user_id'),
    )
    op.create_index(op.f('ix_resumes_id'), 'resumes', ['id'], unique=False)

    op.create_table(
        'jobs',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('email_id', sa.Integer(), nullable=False),
        sa.Column('company', sa.String(), nullable=True),
        sa.Column('role', sa.String(), nullable=True),
        sa.Column('job_type', sa.String(), nullable=True),
        sa.Column('location', sa.String(), nullable=True),
        sa.Column('ctc', sa.String(), nullable=True),
        sa.Column('stipend', sa.String(), nullable=True),
        sa.Column('minimum_cgpa', sa.String(), nullable=True),
        sa.Column('batch', sa.String(), nullable=True),
        sa.Column('application_deadline', sa.String(), nullable=True),
        sa.Column('eligible_branches', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('selection_process', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('skills_required', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('job_description', sa.Text(), nullable=True),
        sa.Column('apply_url', sa.String(), nullable=True),
        sa.Column('calendar_event_id', sa.String(), nullable=True),
        sa.Column('calendar_synced', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['email_id'], ['emails.id'],
                                ondelete='CASCADE'),
        sa.UniqueConstraint('email_id', name='uq_jobs_email_id'),
    )
    op.create_index(op.f('ix_jobs_id'), 'jobs', ['id'], unique=False)

    op.create_table(
        'ats_matches',
        sa.Column('id', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('resume_id', sa.Integer(), nullable=False),
        sa.Column('job_id', sa.Integer(), nullable=False),
        sa.Column('overall_score', sa.Integer(), nullable=False),
        sa.Column('skill_score', sa.Integer(), nullable=False),
        sa.Column('experience_score', sa.Integer(), nullable=False),
        sa.Column('education_score', sa.Integer(), nullable=False),
        sa.Column('keyword_score', sa.Integer(), nullable=False),
        sa.Column('certification_score', sa.Integer(), nullable=False),
        sa.Column('matched_skills', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('missing_skills', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('suggestions', postgresql.JSONB(astext_type=sa.Text()),
                  nullable=True),
        sa.Column('analysis', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['resume_id'], ['resumes.id'],
                                ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['job_id'], ['jobs.id'], ondelete='CASCADE'),
        sa.UniqueConstraint('resume_id', 'job_id', name='uq_resume_job_match'),
    )
    op.create_index(op.f('ix_ats_matches_id'), 'ats_matches', ['id'],
                    unique=False)


def downgrade() -> None:
    """Downgrade schema: drop all tables."""
    op.drop_index(op.f('ix_ats_matches_id'), table_name='ats_matches')
    op.drop_table('ats_matches')
    op.drop_index(op.f('ix_jobs_id'), table_name='jobs')
    op.drop_table('jobs')
    op.drop_index(op.f('ix_resumes_id'), table_name='resumes')
    op.drop_table('resumes')
    op.drop_index(op.f('ix_emails_id'), table_name='emails')
    op.drop_table('emails')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_index(op.f('ix_users_id'), table_name='users')
    op.drop_table('users')
