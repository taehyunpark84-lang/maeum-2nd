"""감정 리포트 규칙(외부 라이브러리 없이 실행)."""
from datetime import datetime
from app.report_rules import build, month_range, KST


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=KST).timestamp()


def test_first_and_last_emotion_of_day_are_kept_when_mood_changes():
    rows = [(1, at(3, 9), '불안'), (2, at(3, 12), '불안'), (3, at(3, 21), '기쁨')]
    day = build(rows)['days'][0]
    assert day['date'] == '2026-12-03'
    assert day['first'] == ['불안'] and day['last'] == ['기쁨'] and day['changed'] is True
    assert day['counts']['불안'] == 2 and day['counts']['기쁨'] == 1


def test_same_emotion_all_day_is_not_changed():
    day = build([(1, at(4, 10), '슬픔'), (2, at(4, 11), '슬픔')])['days'][0]
    assert day['changed'] is False and day['first'] == day['last'] == ['슬픔']


def test_mixed_emotions_count_each_and_month_totals():
    report = build([(1, at(5, 10), '분노,불안'), (2, at(6, 10), '기쁨'), (3, at(6, 11), None)])
    assert report['month_counts']['분노'] == 1 and report['month_counts']['불안'] == 1
    assert report['total'] == 3 and len(report['days']) == 2


def test_days_split_by_korean_time():
    late, early = at(7, 23, 50), at(8, 0, 10)
    days = build([(1, late, '슬픔'), (2, early, '기쁨')])['days']
    assert [d['date'] for d in days] == ['2026-12-07', '2026-12-08']


def test_month_range_handles_december():
    start, end = month_range(2026, 12)
    assert datetime.fromtimestamp(end, KST).date().isoformat() == '2027-01-01'
    assert end > start
