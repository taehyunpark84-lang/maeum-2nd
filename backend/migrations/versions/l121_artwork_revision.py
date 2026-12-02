"""Track per-job artwork revisions without changing existing works."""
from alembic import op
import sqlalchemy as sa

revision = 'l121_artwork_revision'
down_revision = 'k120_chat_emotion_reference'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('jobs', sa.Column('replaces_diary_id', sa.String(36), nullable=True))
    op.create_index('ix_jobs_replaces_diary_id', 'jobs', ['replaces_diary_id'])


def downgrade():
    op.drop_index('ix_jobs_replaces_diary_id', table_name='jobs')
    op.drop_column('jobs', 'replaces_diary_id')
