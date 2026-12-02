"""Keep image edit instructions separate from the approved story."""
from alembic import op
import sqlalchemy as sa

revision = 'm122_image_edit_instruction'
down_revision = 'l121_artwork_revision'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('jobs', sa.Column('revision_instruction', sa.Text(), nullable=False, server_default=''))


def downgrade():
    op.drop_column('jobs', 'revision_instruction')
