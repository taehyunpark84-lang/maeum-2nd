"""채팅 메시지별 감정 판단 기록(message_emotions)을 추가합니다. 기존 테이블은 변경하지 않습니다."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DOUBLE

revision = 'n123_message_emotions'
down_revision = 'm122_image_edit_instruction'
branch_labels = None
depends_on = None

TIME_FLOAT = sa.Float(53).with_variant(DOUBLE(asdecimal=False), 'mysql')


def upgrade():
    op.create_table(
        'message_emotions',
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('messages.id'), nullable=False),
        sa.Column('session_id', sa.String(36), sa.ForeignKey('conversations.id'), nullable=False),
        sa.Column('model_emotion', sa.String(10), nullable=True),
        sa.Column('model_confidence', TIME_FLOAT, nullable=True),
        sa.Column('model_scores', sa.Text(), nullable=False),
        sa.Column('gpt_emotion', sa.String(10), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('final_emotion', sa.String(10), nullable=True),
        sa.Column('ask_options', sa.Text(), nullable=False),
        sa.Column('created', TIME_FLOAT, nullable=False),
        sa.Column('updated', TIME_FLOAT, nullable=False),
        sa.PrimaryKeyConstraint('message_id'),
    )
    op.create_index('ix_message_emotions_session_id', 'message_emotions', ['session_id'])


def downgrade():
    op.drop_index('ix_message_emotions_session_id', table_name='message_emotions')
    op.drop_table('message_emotions')
