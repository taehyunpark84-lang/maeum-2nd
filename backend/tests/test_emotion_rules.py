"""채팅 감정 규칙(70% 기준·대답 해석·복합 감정·방별 대응) 테스트. 실행: python tests/test_emotion_rules.py"""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('emotion_rules', Path(__file__).resolve().parents[1] / 'app' / 'emotion_rules.py')
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)

def M(emotion, conf, top2='슬픔', parts=None):
    return {'emotion': emotion, 'confidence': conf, 'top2': top2, 'parts': parts or []}


def test_no_model():
    assert ce.decide(None, ['분노'], 0.7, True) == ('no_model', None, None)


def test_below_threshold_passes_nothing():
    assert ce.decide(M('분노', 0.69), ['분노'], 0.7, True) == ('uncertain', None, None)


def test_exactly_threshold_counts():
    assert ce.decide(M('분노', 0.70), ['분노'], 0.7, True) == ('agreed', '분노', None)


def test_agreed():
    assert ce.decide(M('불안', 0.91), ['불안'], 0.7, True) == ('agreed', '불안', None)


def test_gpt_unclear_asks_about_model_emotion():
    # 챗봇이 판단 보류여도 모델이 70% 이상이면 사용자에게 한 번 더 물어봅니다.
    assert ce.decide(M('불안', 0.91), [], 0.7, True) == ('asked', None, '불안')
    assert ce.decide(M('불안', 0.91), ['중립'], 0.7, True) == ('asked', None, '불안')
    # 빈도 제한(3턴에 한 번)에 걸리면 보류 그대로, 아무것도 넘기지 않음
    assert ce.decide(M('불안', 0.91), [], 0.7, False) == ('gpt_unclear', None, None)
    # 70% 미만이면 묻지도 않음
    assert ce.decide(M('불안', 0.55), [], 0.7, True) == ('uncertain', None, None)


def test_disagree_asks_about_model_emotion():
    assert ce.decide(M('상처', 0.8, top2='분노'), ['슬픔'], 0.7, True) == ('asked', None, '상처')


def test_disagree_without_asking():
    assert ce.decide(M('상처', 0.8, top2='분노'), ['슬픔'], 0.7, False) == ('disagree', None, None)


def test_rank2_rule():
    # 모델 분노 82%, 2등 당황 / GPT 당황 -> 분노,당황 (묻지 않고 두 감정)
    assert ce.decide(M('분노', 0.82, top2='당황'), ['당황'], 0.7, True) == ('agreed', '분노,당황', None)
    # GPT가 1등과 2등을 둘 다 고름
    assert ce.decide(M('분노', 0.82, top2='당황'), ['분노', '당황'], 0.7, True) == ('agreed', '분노,당황', None)
    # 1등이 70% 미만이면 2등 규칙도 쓰지 않음
    assert ce.decide(M('분노', 0.6, top2='당황'), ['당황'], 0.7, True) == ('uncertain', None, None)


def test_sentence_parts():
    # 채팅 전체로는 60%라 확신 못 하지만, 문장별로 당황 85%·분노 88%
    m = M('분노', 0.6, top2='당황', parts=[('당황', 0.85), ('분노', 0.88)])
    assert ce.decide(m, ['당황', '분노'], 0.7, True) == ('agreed', '당황,분노', None)
    assert ce.decide(m, ['분노'], 0.7, True) == ('agreed', '분노', None)          # GPT가 고른 것만
    assert ce.decide(m, ['슬픔'], 0.7, True) == ('asked', None, '당황')            # 겹치는 게 없으면 물어봄
    # 문장별 결과도 70% 미만이면 아무것도 넘기지 않음
    weak = M('분노', 0.6, parts=[('당황', 0.5), ('분노', 0.65)])
    assert ce.decide(weak, ['분노'], 0.7, True) == ('uncertain', None, None)


def test_can_ask_every_three_turns():
    # 이번 메시지 이전 상태들(최신순). 최근 2개 안에 물어본 적이 있으면 묻지 않음
    assert ce.can_ask([], 3)
    assert ce.can_ask(['agreed', 'uncertain'], 3)
    assert not ce.can_ask(['asked'], 3)
    assert not ce.can_ask(['uncertain', 'user_confirmed'], 3)
    assert ce.can_ask(['uncertain', 'agreed', 'asked'], 3)   # 3턴 전이면 다시 물어봄
    assert ce.can_ask(['asked'], 1)                           # every=1 이면 매번
    assert not ce.can_ask(['no_answer'], 3) and not ce.can_ask(['user_denied'], 3)


def test_answer_in_chat():
    cases = {
        '응 맞아': ('user_confirmed', '불안'),
        '어 그런 것 같아': ('user_confirmed', '불안'),
        '맞아 너무 불안해': ('user_confirmed', '불안'),
        '아니 그냥 슬퍼': ('user_confirmed', '슬픔'),      # 다른 감정을 말하면 그 감정이 정답
        '응 근데 사실 좀 서운해': ('user_confirmed', '불안,상처'),
        '아니야': ('user_denied', None),
        '불안한 건 아니야': ('user_denied', None),
        '어떡해 진짜': ('no_answer', None),               # '어'로 시작해도 대답이 아님
        '그건 그렇고 오늘 밥 먹었어': ('no_answer', None),
    }
    for text, expected in cases.items():
        assert ce.resolve_answer(*ce.answer_by_keywords(text, '불안'), '불안') == expected, text


def test_answer_with_two_emotions():
    # 분노를 물었는데 "화가 나기도 하고 불안하기도 해" -> 둘 다 저장
    assert ce.resolve_answer(*ce.answer_by_keywords('화가 나기도 하고 불안하기도 해', '분노'), '분노') == ('user_confirmed', '분노,불안')
    assert ce.resolve_answer(*ce.answer_by_keywords('불안하기도 하고 화도 나', '분노'), '분노') == ('user_confirmed', '분노,불안')
    # GPT가 돌려준 목록도 같은 규칙으로 저장
    assert ce.resolve_answer('yes', ['분노', '불안'], '분노') == ('user_confirmed', '분노,불안')
    assert ce.resolve_answer('yes', ['불안'], '분노') == ('user_confirmed', '분노,불안')
    assert ce.resolve_answer('no', ['슬픔', '상처', '불안', '당황'], '분노') == ('user_confirmed', '슬픔,상처,불안')  # 최대 3개


def test_multi_emotion_used_in_art_and_chat():
    assert ce.split_final('분노,불안') == ['분노', '불안']
    assert ce.dominant(['분노,불안', '불안']) == '불안'
    hint = ce.chat_hint('분노,불안', 'user_confirmed')
    assert '분노·불안' in hint and '하나로 줄이지' in hint
    assert ce.chat_hint(None, 'agreed') == ''


def test_ask_hint_asks_one_question():
    text = ce.ask_hint('불안')
    assert '불안하고 걱정되는 마음' in text and '한 번만' in text


def test_dominant():
    assert ce.dominant([]) is None
    assert ce.dominant(['슬픔,상처', '상처']) == '상처'
    assert ce.dominant(['슬픔', '상처', '슬픔']) == '슬픔'
    assert ce.dominant(['슬픔', '상처']) == '상처'            # 동률이면 더 최근
    assert ce.dominant(['중립', None]) is None


def test_percent_scores_sum_100():
    scores = ce.percent_scores({'분노': 0.813, '슬픔': 0.05, '불안': 0.05, '상처': 0.04, '당황': 0.03, '기쁨': 0.017})
    assert sum(scores.values()) == 100 and scores['분노'] == 81


def test_hint_does_not_leak_scores():
    text = ce.chat_hint('불안', 'agreed')
    assert '불안' in text and '%' not in text


def test_every_room_has_every_emotion_strategy():
    spec2 = importlib.util.spec_from_file_location('emotion_strategies', Path(__file__).resolve().parents[1] / 'app' / 'emotion_strategies.py')
    es = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(es)
    for place in ('forest', 'ocean', 'cafe', 'temple', 'garden', 'cathedral'):
        assert set(es.PLACES[place]) == set(ce.EMOTIONS), place
    assert '이 방의 방식' in es.strategy('forest', ['불안'])
    assert es.strategy('forest', []) == ''




def test_ask_choices_include_gpt_emotions():
    assert ce.ask_choices('분노', ['불안']) == ['분노', '불안']
    assert ce.ask_choices('분노', ['불안', '슬픔']) == ['분노', '불안', '슬픔']
    assert ce.ask_choices('분노', []) == ['분노']          # GPT 보류면 모델 감정만
    assert ce.ask_choices(None, ['불안']) == []


def test_choice_answers_by_keywords():
    options = ['분노', '불안']
    assert ce.answer_by_keywords('둘 다', options) == ('yes', ['분노', '불안'])
    assert ce.answer_by_keywords('불안한 쪽이야', options) == ('yes', ['불안'])
    assert ce.answer_by_keywords('화난 건 아니고 불안했어', options) == ('yes', ['불안'])
    assert ce.answer_by_keywords('둘 다 아니야', options)[0] == 'no'
    assert ce.answer_by_keywords('응', options) == ('unclear', [])


def test_choice_answers_resolve():
    options = ['분노', '불안']
    assert ce.resolve_answer('yes', ['불안'], options) == ('user_confirmed', '불안')
    assert ce.resolve_answer('yes', ['분노', '불안'], options) == ('user_confirmed', '분노,불안')
    assert ce.resolve_answer('yes', [], options) == ('no_answer', None)   # 어느 쪽인지 모름
    assert ce.resolve_answer('no', [], options) == ('user_denied', None)
    # 예전처럼 하나만 물었을 때는 그대로
    assert ce.resolve_answer('yes', [], '분노') == ('user_confirmed', '분노')
    assert ce.resolve_answer('yes', [], ['분노']) == ('user_confirmed', '분노')


def test_choice_ask_hint_lists_both():
    hint = ce.ask_hint(['분노', '불안'])
    assert ce.ASK_WORDS['분노'] in hint and ce.ASK_WORDS['불안'] in hint
    assert ce.ASK_WORDS['분노'] in ce.ask_hint('분노')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
    print('all passed')
