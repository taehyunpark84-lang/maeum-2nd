"""아이디·비밀번호 찾기: users.email 칸과 인증번호 표(email_codes)를 추가합니다. 기존 데이터는 그대로 둡니다."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DOUBLE

revision = 'p125_email_recovery'
down_revision = 'o124_consent_records'
branch_labels = None
depends_on = None

TIME_FLOAT = sa.Float(53).with_variant(DOUBLE(asdecimal=False), 'mysql')


def upgrade():
    op.add_column('users', sa.Column('email', sa.String(254), nullable=True))
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_table(
        'email_codes',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('purpose', sa.String(20), nullable=False),
        sa.Column('code_hash', sa.String(64), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('used', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('expires', TIME_FLOAT, nullable=False),
        sa.Column('created', TIME_FLOAT, nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_email_codes_user_id', 'email_codes', ['user_id'])


def downgrade():
    op.drop_index('ix_email_codes_user_id', table_name='email_codes')
    op.drop_table('email_codes')
    op.drop_index('ix_users_email', table_name='users')
    op.drop_column('users', 'email')
