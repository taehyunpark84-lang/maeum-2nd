"""회원가입·이용 동의 기록(consent_records) 표를 추가합니다. 기존 표는 바꾸지 않습니다."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DOUBLE

revision = 'o124_consent_records'
down_revision = 'n123_message_emotions'
branch_labels = None
depends_on = None

TIME_FLOAT = sa.Float(53).with_variant(DOUBLE(asdecimal=False), 'mysql')


def upgrade():
    op.create_table(
        'consent_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('item', sa.String(30), nullable=False),
        sa.Column('agreed', sa.Boolean(), nullable=False),
        sa.Column('version', sa.String(20), nullable=False),
        sa.Column('created', TIME_FLOAT, nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_consent_records_user_id', 'consent_records', ['user_id'])


def downgrade():
    op.drop_index('ix_consent_records_user_id', table_name='consent_records')
    op.drop_table('consent_records')
