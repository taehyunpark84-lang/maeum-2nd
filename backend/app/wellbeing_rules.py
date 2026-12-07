"""상담 추천 알림 규칙. 외부 라이브러리 없이 테스트할 수 있도록 분리했습니다.

기준(숫자는 아래 상수에서만 바꾸면 됩니다)
- 우울 신호 감정: 슬픔·상처·불안·분노
- 우울 신호 하나 = 확정된 채팅 감정(agreed·user_confirmed)에 위 감정이 있는 경우, 또는
                   그림의 중심 감정(그 그림 대화 범위에서 가장 많이 확정된 감정)이 위 감정인 경우
  · 채팅은 같은 대화방·같은 날이면 몇 번을 말해도 1번으로 셉니다(한 번 길게 털어놓은 날이 14번으로 세지지 않게).
  · 그림은 한 장마다 1번입니다.
- 알림 조건(둘 중 하나)
  1) 우울 신호가 있는 날이 14일 연속 (오늘 아직 신호가 없으면 어제까지 이어진 연속도 인정)
  2) 최근 30일 동안 우울 신호 14번 이상
- 한국 시간 기준으로 날짜를 나눕니다.
"""
from datetime import datetime, timedelta, timezone

NEGATIVE_EMOTIONS = ('슬픔', '상처', '불안', '분노')
STREAK_DAYS = 14
WINDOW_DAYS = 30
COUNT_THRESHOLD = 14
KST = timezone(timedelta(hours=9))  # 한국은 서머타임이 없어 고정 +9시간으로 충분합니다.
LOOKBACK_DAYS = max(WINDOW_DAYS, STREAK_DAYS + 1)


def negative_in(final):
    """'분노,불안' 같은 확정 감정 문자열에서 우울 신호 감정만 돌려줍니다."""
    return [e.strip() for e in (final or '').split(',') if e.strip() in NEGATIVE_EMOTIONS]


def day_of(timestamp):
    return datetime.fromtimestamp(timestamp, KST).date()


def collect_signals(chat_rows, art_rows):
    """chat_rows: (대화방 id, 시각, 확정 감정) / art_rows: (작품 id, 시각, 중심 감정)
    -> 우울 신호 목록 [(시각, 종류, 감정들)]. 채팅은 (대화방, 날짜)마다 1개로 묶습니다."""
    signals, seen = [], set()
    for session_id, created, final in sorted(chat_rows, key=lambda row: row[1]):
        emotions = negative_in(final)
        key = (session_id, day_of(created))
        if emotions and key not in seen:
            seen.add(key)
            signals.append((created, 'chat', emotions))
    for _art_id, created, emotion in art_rows:
        emotions = negative_in(emotion)
        if emotions:
            signals.append((created, 'art', emotions))
    return sorted(signals, key=lambda signal: signal[0])


def current_streak(days, today):
    """오늘(없으면 어제)부터 거꾸로 우울 신호가 있는 날이 며칠 연속인지."""
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def evaluate(chat_rows, art_rows, now):
    signals = collect_signals(chat_rows, art_rows)
    today = day_of(now)
    streak = current_streak({day_of(created) for created, _, _ in signals}, today)
    since = now - WINDOW_DAYS * 86400
    recent = [signal for signal in signals if signal[0] >= since]
    count = len(recent)
    reason = 'streak' if streak >= STREAK_DAYS else 'count' if count >= COUNT_THRESHOLD else None
    emotion_counts = {}
    for _, _, emotions in recent:
        for emotion in emotions:
            emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1
    return {
        'suggest': reason is not None,
        'reason': reason,
        'streak_days': streak,
        'count': count,
        'window_days': WINDOW_DAYS,
        'streak_threshold': STREAK_DAYS,
        'count_threshold': COUNT_THRESHOLD,
        'emotions': sorted(emotion_counts, key=lambda e: -emotion_counts[e]),
    }
