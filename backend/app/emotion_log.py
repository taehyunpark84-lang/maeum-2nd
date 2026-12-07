"""감정 기록부(emotion_log) 쓰기. 대화·작품을 지워도 감정 리포트가 남도록 확정된 감정을 따로 보관합니다.

- 채팅: 메시지 감정이 확정(agreed·user_confirmed)되면 기록, 확정이 아니게 바뀌면 지웁니다.
- 그림: 새 작품이 완성되면 그 그림의 중심 감정을 기록합니다(수정본은 같은 이야기라 따로 세지 않음).
- 사용자가 직접 '감정 기록 지우기'를 하면 모두 지웁니다(reports.py).
"""
import time
from sqlalchemy import select, delete
from .db import EmotionLog, Conversation, Message
from .emotion_rules import CONFIRMED, EMOTIONS


def clean(final):
    return ','.join(e.strip() for e in (final or '').split(',') if e.strip() in EMOTIONS)


def sync_message(db, row):
    """MessageEmotion 한 줄의 현재 상태를 기록부에 반영합니다. 호출한 쪽에서 commit 합니다."""
    source = f'm:{row.session_id}:{row.message_id}'
    existing = db.scalar(select(EmotionLog).where(EmotionLog.kind == 'chat', EmotionLog.source_id == source))
    emotions = clean(row.final_emotion) if row.status in CONFIRMED else ''
    if not emotions:
        if existing is not None:
            db.delete(existing)
        return
    if existing is not None:
        existing.emotions = emotions
        return
    found = db.execute(select(Conversation.user_id, Message.created)
                       .join(Message, Message.session_id == Conversation.id)
                       .where(Message.id == row.message_id)).first()
    if found is None:
        return
    user_id, created = found
    db.add(EmotionLog(user_id=user_id, kind='chat', source_id=source, session_id=row.session_id,
                      emotions=emotions, created=created, recorded=time.time()))


def record_art(db, user_id, diary_id, created, emotion):
    emotions = clean(emotion)
    if not emotions:
        return
    source = f'd:{diary_id}'
    if db.scalar(select(EmotionLog.id).where(EmotionLog.kind == 'art', EmotionLog.source_id == source)):
        return
    db.add(EmotionLog(user_id=user_id, kind='art', source_id=source, session_id=None,
                      emotions=emotions, created=created, recorded=time.time()))


def clear(db, user_id):
    db.execute(delete(EmotionLog).where(EmotionLog.user_id == user_id))
