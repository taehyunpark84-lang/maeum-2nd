"""상담 추천 알림 규칙(외부 라이브러리 없이 실행)."""
from datetime import datetime
from app.wellbeing_rules import evaluate, KST

NOW = datetime(2026, 12, 7, 21, 0, tzinfo=KST).timestamp()
DAY = 86400


def chat(days_ago, final, session='room-a', hour_shift=0):
    return (session, NOW - days_ago * DAY - hour_shift * 3600, final)


def test_fourteen_day_streak_suggests_counseling():
    rows = [chat(d, '슬픔') for d in range(14)]
    result = evaluate(rows, [], NOW)
    assert result['suggest'] and result['reason'] == 'streak' and result['streak_days'] == 14


def test_streak_counts_until_yesterday_when_today_is_quiet():
    rows = [chat(d, '불안') for d in range(1, 15)]
    assert evaluate(rows, [], NOW)['streak_days'] == 14


def test_gap_breaks_streak_and_thirteen_days_is_not_enough():
    rows = [chat(d, '상처') for d in range(13)]
    result = evaluate(rows, [], NOW)
    assert result['streak_days'] == 13 and not result['suggest']


def test_same_room_same_day_counts_once():
    rows = [chat(0, '분노', hour_shift=h) for h in range(20)]
    assert evaluate(rows, [], NOW)['count'] == 1


def test_fourteen_signals_in_thirty_days_from_rooms_and_art():
    rows = [chat(d * 2, '슬픔') for d in range(7)] + [chat(d * 2, '불안', session='room-b') for d in range(4)]
    art = [('art-%d' % i, NOW - i * 3 * DAY, '상처') for i in range(3)]
    result = evaluate(rows, art, NOW)
    assert result['count'] == 14 and result['suggest'] and result['reason'] == 'count'


def test_old_signals_and_non_depressive_emotions_are_ignored():
    rows = [chat(31 + d, '슬픔') for d in range(20)] + [chat(d, '기쁨') for d in range(20)] + [chat(1, '당황')]
    result = evaluate(rows, [('art', NOW, '기쁨')], NOW)
    assert result['count'] == 0 and not result['suggest']


def test_mixed_final_emotion_counts_when_any_part_is_depressive():
    result = evaluate([chat(0, '당황,불안')], [], NOW)
    assert result['count'] == 1 and result['emotions'] == ['불안']
