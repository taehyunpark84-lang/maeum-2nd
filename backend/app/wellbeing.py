"""상담 추천 알림 API. 판단 규칙은 wellbeing_rules.py에 있습니다.
감정 기록부(emotion_log)를 읽으므로 대화를 지워도 기준 기록은 남습니다."""
import time
from typing import Annotated
from fastapi import APIRouter, Depends
from sqlalchemy import select
from .db import Db, EmotionLog
from .security import current_user
from .wellbeing_rules import LOOKBACK_DAYS, evaluate
from . import consents

router = APIRouter(tags=['wellbeing'])
UserId = Annotated[str, Depends(current_user)]


@router.get('/wellbeing/counseling-suggestion')
def counseling_suggestion(user: UserId):
    now = time.time()
    since = now - LOOKBACK_DAYS * 86400
    with Db() as db:
        if not consents.agreed(db, user, 'counseling_alert'):
            # 상담 추천 알림은 선택 동의한 사용자에게만 판단·표시합니다.
            return {'suggest': False, 'reason': None, 'consent': False}
        rows = list(db.execute(
            select(EmotionLog.kind, EmotionLog.source_id, EmotionLog.session_id,
                   EmotionLog.created, EmotionLog.emotions)
            .where(EmotionLog.user_id == user, EmotionLog.created >= since)))
    chat_rows = [(session or source, created, emotions)
                 for kind, source, session, created, emotions in rows if kind == 'chat']
    art_rows = [(source, created, emotions)
                for kind, source, session, created, emotions in rows if kind == 'art']
    return {**evaluate(chat_rows, art_rows, now), 'consent': True}
