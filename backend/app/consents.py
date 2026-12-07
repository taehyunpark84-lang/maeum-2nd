"""회원 동의 항목과 기록. 문구는 앱(mobile/src/config/consents.ts)에 있고, 서버는 항목·버전·동의 여부만 저장합니다.

필수: 만 14세 이상 확인, 이용약관, 개인정보 수집·이용, 민감정보(감정·마음 상태) 처리
선택: 상담 추천 알림(우울 신호가 이어질 때 상담을 권하는 알림)
문구를 크게 바꾸면 CONSENT_VERSION을 올리세요. 기존 회원은 다음 로그인 때 다시 동의 화면을 봅니다.
"""
import time
from fastapi import HTTPException
from sqlalchemy import select
from .db import ConsentRecord

CONSENT_VERSION = '2026-12-07'
REQUIRED = ('age14', 'terms', 'privacy', 'sensitive')
OPTIONAL = ('counseling_alert',)
ITEMS = REQUIRED + OPTIONAL


def current(db, user):
    """항목별 가장 최근 기록 -> {item: (agreed, version)}"""
    rows = db.scalars(select(ConsentRecord).where(ConsentRecord.user_id == user)
                      .order_by(ConsentRecord.id))
    latest = {}
    for row in rows:
        latest[row.item] = (row.agreed, row.version)
    return latest


def summary(db, user):
    latest = current(db, user)
    return {
        'consents': {item: bool(latest.get(item, (False, ''))[0]) for item in ITEMS},
        'consent_required': any(latest.get(item) != (True, CONSENT_VERSION) for item in REQUIRED),
        'consent_version': CONSENT_VERSION,
    }


def agreed(db, user, item):
    return bool(current(db, user).get(item, (False, ''))[0])


def record(db, user, consents, *, signup=False):
    """동의 저장. 가입 때는 필수 항목이 모두 있어야 하고, 필수 항목은 철회할 수 없습니다(철회 = 회원 탈퇴)."""
    consents = {k: bool(v) for k, v in (consents or {}).items() if k in ITEMS}
    if signup and not all(consents.get(item) for item in REQUIRED):
        raise HTTPException(400, '필수 항목에 모두 동의해 주세요.')
    if any(item in consents and not consents[item] for item in REQUIRED):
        raise HTTPException(400, '필수 동의는 철회할 수 없어요. 원하지 않으면 회원 탈퇴를 이용해 주세요.')
    now = time.time()
    for item, value in consents.items():
        db.add(ConsentRecord(user_id=user, item=item, agreed=value, version=CONSENT_VERSION, created=now))


def require(db, user):
    """필수 동의가 없는 회원은 감정 분석이 들어가는 기능을 쓸 수 없습니다."""
    if summary(db, user)['consent_required']:
        raise HTTPException(403, '서비스 이용 동의가 필요해요. 앱을 다시 열어 동의해 주세요.')
