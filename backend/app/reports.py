"""내 감정 리포트 API (달력 + 육각형). 규칙은 report_rules.py에 있습니다.
감정 기록부(emotion_log)를 읽으므로 대화를 지워도 리포트는 남습니다. 지우려면 DELETE /reports/emotions."""
import time
from datetime import datetime
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from .db import Db, EmotionLog
from .security import current_user
from .report_rules import build, month_range
from .wellbeing_rules import KST
from . import consents, emotion_log

router = APIRouter(tags=['reports'])
UserId = Annotated[str, Depends(current_user)]


@router.get('/reports/emotions')
def emotion_report(user: UserId, month: str | None = Query(default=None, pattern=r'^\d{4}-(0[1-9]|1[0-2])$')):
    if month is None:
        month = datetime.fromtimestamp(time.time(), KST).strftime('%Y-%m')
    year, mon = map(int, month.split('-'))
    if not 2020 <= year <= 2100:
        raise HTTPException(422, '달을 다시 확인해 주세요.')
    start, end = month_range(year, mon)
    with Db() as db:
        consents.require(db, user)
        rows = db.execute(
            select(EmotionLog.id, EmotionLog.created, EmotionLog.emotions)
            .where(EmotionLog.user_id == user, EmotionLog.kind == 'chat',
                   EmotionLog.created >= start, EmotionLog.created < end))
        data = build([tuple(row) for row in rows])
    return {'month': month, **data}


@router.delete('/reports/emotions')
def clear_emotion_report(user: UserId):
    """감정 리포트 기록을 모두 지웁니다(대화·작품은 그대로). 상담 추천 알림의 기준 기록도 함께 사라집니다."""
    with Db() as db:
        emotion_log.clear(db, user)
        db.commit()
    return {'ok': True}
