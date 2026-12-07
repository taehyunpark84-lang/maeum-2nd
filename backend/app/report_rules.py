"""감정 리포트(달력·육각형) 규칙. 외부 라이브러리 없이 테스트할 수 있도록 분리했습니다.

- 들어가는 감정: 확정된 감정만 (모델과 챗봇이 일치 = agreed, 사용자가 맞다고 답함 = user_confirmed)
- 하루 감정(달력): 그날 처음 확정된 감정(first)과 마지막으로 확정된 감정(last)
  · 대화 중 감정이 바뀌었으면 changed=True 로 둘 다 보여 줍니다. 안 바뀌었으면 first만 보면 됩니다.
- 육각형: 그날(또는 그달) 확정된 감정이 몇 번 나왔는지 6감정별로 셉니다. '분노,불안'이면 둘 다 1번씩.
- 날짜는 한국 시간 기준입니다.
"""
from datetime import datetime
from .wellbeing_rules import KST

EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')


def split(final):
    return [e.strip() for e in (final or '').split(',') if e.strip() in EMOTIONS]


def month_range(year, month):
    start = datetime(year, month, 1, tzinfo=KST)
    end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=KST)
    return start.timestamp(), end.timestamp()


def build(rows):
    """rows: (message_id, created, final_emotion) -> 달력·육각형 데이터"""
    days = {}
    month_counts = {e: 0 for e in EMOTIONS}
    for _id, created, final in sorted(rows, key=lambda row: (row[1], row[0])):
        emotions = split(final)
        if not emotions:
            continue
        date = datetime.fromtimestamp(created, KST).date().isoformat()
        day = days.setdefault(date, {'date': date, 'first': emotions, 'last': emotions,
                                     'counts': {e: 0 for e in EMOTIONS}})
        day['last'] = emotions
        for emotion in emotions:
            day['counts'][emotion] += 1
            month_counts[emotion] += 1
    result = []
    for day in sorted(days.values(), key=lambda d: d['date']):
        day['changed'] = set(day['first']) != set(day['last'])
        result.append(day)
    total = sum(month_counts.values())
    top = max(EMOTIONS, key=lambda e: month_counts[e]) if total else None
    return {'days': result, 'month_counts': month_counts, 'total': total, 'top': top,
            'emotions': list(EMOTIONS)}
