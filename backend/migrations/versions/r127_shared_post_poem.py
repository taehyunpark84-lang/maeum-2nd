"""작품 피드에 '시도 함께 공유하기'를 고른 경우에만 시를 담을 칸(shared_posts.poem)을 추가합니다."""
from alembic import op
import sqlalchemy as sa

revision = 'r127_shared_post_poem'
down_revision = 'q126_emotion_log'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('shared_posts', sa.Column('poem', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('shared_posts', 'poem')
