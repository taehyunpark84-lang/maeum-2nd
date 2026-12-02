"""Account-scoped opt-in; preserve all existing data and default OFF."""
from alembic import op
import sqlalchemy as sa

revision = 'k120_chat_emotion_reference'
down_revision = 'j119_private_actions_panel'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('chat_emotion_reference_enabled', sa.Boolean(),
                                   nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column('users', 'chat_emotion_reference_enabled')
