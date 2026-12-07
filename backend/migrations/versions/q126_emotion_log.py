"""감정 기록부(emotion_log): 대화를 지워도 감정 리포트·상담 알림 기록이 남도록 감정을 따로 보관합니다.
지금까지 쌓인 확정 감정(채팅)과 작품의 중심 감정도 함께 옮겨 둡니다. 기존 표는 바꾸지 않습니다."""
import time
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DOUBLE

revision = 'q126_emotion_log'
down_revision = 'p125_email_recovery'
branch_labels = None
depends_on = None

TIME_FLOAT = sa.Float(53).with_variant(DOUBLE(asdecimal=False), 'mysql')
EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')
CONFIRMED = ('agreed', 'user_confirmed')


def clean(final):
    return ','.join(e.strip() for e in (final or '').split(',') if e.strip() in EMOTIONS)


def dominant(finals):
    counts, last = {}, {}
    flat = [e for f in finals for e in clean(f).split(',') if e]
    for i, e in enumerate(flat):
        counts[e] = counts.get(e, 0) + 1
        last[e] = i
    return max(counts, key=lambda e: (counts[e], last[e])) if counts else None


def upgrade():
    log = op.create_table(
        'emotion_log',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('source_id', sa.String(64), nullable=False),
        sa.Column('session_id', sa.String(36), nullable=True),
        sa.Column('emotions', sa.String(30), nullable=False),
        sa.Column('created', TIME_FLOAT, nullable=False),
        sa.Column('recorded', TIME_FLOAT, nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('kind', 'source_id'),
    )
    op.create_index('ix_emotion_log_user_id', 'emotion_log', ['user_id'])

    bind = op.get_bind()
    now = time.time()
    rows = []
    # 1) 지금까지 확정된 채팅 감정
    chat = bind.execute(sa.text(
        "SELECT e.message_id, e.session_id, e.final_emotion, m.created, c.user_id "
        "FROM message_emotions e JOIN messages m ON m.id = e.message_id "
        "JOIN conversations c ON c.id = e.session_id "
        "WHERE e.status IN ('agreed', 'user_confirmed')"))
    for message_id, session_id, final, created, user_id in chat:
        emotions = clean(final)
        if emotions:
            rows.append(dict(user_id=user_id, kind='chat', source_id=f'm:{session_id}:{message_id}', session_id=session_id,
                             emotions=emotions, created=created, recorded=now))
    # 2) 지금까지 만든 작품의 중심 감정(대화 범위가 남아 있는 작품만, 수정본 제외)
    arts = bind.execute(sa.text(
        "SELECT d.id, d.user_id, d.created, j.source_after, j.source_end, j.replaces_diary_id "
        "FROM diaries d JOIN jobs j ON j.id = d.job_id"))
    for diary_id, user_id, created, after, end, replaces in list(arts):
        if after is None or end is None or replaces:
            continue
        finals = [r[0] for r in bind.execute(sa.text(
            "SELECT e.final_emotion FROM message_emotions e JOIN conversations c ON c.id = e.session_id "
            "WHERE c.user_id = :u AND e.status IN ('agreed', 'user_confirmed') "
            "AND e.message_id > :a AND e.message_id <= :b ORDER BY e.message_id"),
            {'u': user_id, 'a': after, 'b': end})]
        emotion = dominant(finals)
        if emotion:
            rows.append(dict(user_id=user_id, kind='art', source_id=f'd:{diary_id}', session_id=None,
                             emotions=emotion, created=created, recorded=now))
    if rows:
        op.bulk_insert(log, rows)


def downgrade():
    op.drop_index('ix_emotion_log_user_id', table_name='emotion_log')
    op.drop_table('emotion_log')
