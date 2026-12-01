"""Preserve existing rows; add a cleared-session marker and optional council selection."""
from alembic import op
import sqlalchemy as sa

revision = 'j119_private_actions_panel'
down_revision = 'i118_community_feed'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('conversations', sa.Column('history_cleared', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('discussion_sessions', sa.Column('selected_panel', sa.String(16), nullable=True))


def downgrade():
    op.drop_column('discussion_sessions', 'selected_panel')
    op.drop_column('conversations', 'history_cleared')
