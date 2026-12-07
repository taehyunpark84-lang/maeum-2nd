"""채팅 감정 판단 규칙. 외부 라이브러리 없이 테스트할 수 있도록 분리했습니다.

흐름
1. 감정 모델 1위 점수가 기준(기본 0.7) 미만  -> uncertain : 챗봇에 아무 감정도 넘기지 않음
2. 기준 이상이고 GPT의 독립 판단과 같음       -> agreed    : 그 감정을 챗봇에 넘김
   - 한 채팅 안의 문장을 하나씩 따로 분류해서 70% 이상 나온 감정도 후보가 됨 (예: 당황 + 분노)
   - GPT가 모델의 2등 감정을 골랐으면 1등과 2등을 함께 확정 (예: 분노 82%·2등 당황, GPT 당황 -> 분노,당황)
3. 기준 이상인데 GPT와 다름                   -> asked     : 챗봇이 답변 끝에 채팅으로 물음
   - 모델 감정과 GPT 감정을 함께 보여 줌: "화가 나신 걸까요, 아니면 불안하셨던 걸까요?" (최대 3개)
   - GPT가 판단을 보류했으면 모델 감정만 물음: "화가 나신 걸까요?"
   (최근에 이미 물어봤다면 disagree 로만 기록)
4. 다음 사용자 메시지가 그 질문에 대한 대답
   - 맞다고 함 / 다른 감정을 말함 -> user_confirmed : 사용자가 말한 감정(여러 개 가능)이 정답, 이번 답변과 그림에 사용
     예: '화가 나기도 하고 불안하기도 해' -> '분노,불안'
   - 아니라고만 함               -> user_denied    : 감정 없음
   - 대답 없이 다른 이야기        -> no_answer      : 감정 없음, 다시 묻지 않음
"""
import re

EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')

# 그림에 쓸 수 있는 '확정된' 상태
CONFIRMED = ('agreed', 'user_confirmed')
# 최근에 물어본 것으로 치는 상태(빈도 제한용)
ASKED_STATES = ('asked', 'user_confirmed', 'user_denied', 'no_answer')

# 한 메시지에 저장할 수 있는 감정 최대 개수(DB 칸 길이 10자: '분노,불안,슬픔' = 8자)
MAX_FINAL = 3
SEP = ','

# 질문할 때 쓰는 자연스러운 표현
ASK_WORDS = {
    '기쁨': '기쁘고 들뜬 마음', '분노': '화가 나는 마음', '상처': '마음이 다친 느낌',
    '슬픔': '슬프고 가라앉는 마음', '당황': '당황스럽고 어쩔 줄 모르는 마음', '불안': '불안하고 걱정되는 마음',
}
# 대답에서 감정을 찾는 단어(키워드 방식, 시연 모드와 GPT 실패 시 사용)
ANSWER_WORDS = {
    '기쁨': ('기뻐', '기쁘', '기쁜', '행복', '좋아', '신나', '설레'),
    '분노': ('화가', '화나', '화났', '화도 나', '화도 났', '화 나', '짜증', '열받', '빡', '분노', '억울'),
    '상처': ('상처', '서운', '섭섭', '배신', '다쳤'),
    '슬픔': ('슬프', '슬퍼', '슬픈', '우울', '눈물', '울고', '울었'),
    '당황': ('당황', '황당', '놀랐', '창피', '민망', '어이없'),
    '불안': ('불안', '걱정', '초조', '무서', '두려', '긴장'),
}
BOTH = re.compile(r'(둘 ?다|셋 ?다|다 맞|전부|모두|다 있|다 그래|둘 ?모두)')
YES = re.compile(r'^\s*(?:(?:응|웅|어|엉|네|넹|예)(?=$|[\s,.!~?ㅎㅋㅠ])|맞|그래|그런 (?:것|거) 같|그렇|ㅇㅇ)')
NO = re.compile(r'(아니|아냐|아닌|아님|ㄴㄴ|글쎄|잘 모르|모르겠)')


def decide(model, gpt_emotions, minimum, can_ask):
    """(status, final_emotion, asked_emotion)를 돌려줍니다. final_emotion은 '분노' 또는 '당황,분노'.

    model: 감정 모델 결과 또는 None(서버 꺼짐)
        {'emotion': 1등, 'confidence': 1등 점수, 'top2': 2등,
         'parts': [(문장별 1등, 점수), ...]}   # 채팅 안의 문장을 하나씩 따로 분류한 결과
    gpt_emotions: GPT가 고른 감정 목록(최대 2개). 판단 불가면 [].
    can_ask: 이번 턴에 사용자에게 물어봐도 되는지(빈도 제한)

    규칙
    1) 모델이 기준(70%) 이상으로 확신한 감정만 후보:
       채팅 전체의 1등 + 문장별로 따로 70% 이상 나온 감정
       -> 후보가 없으면 uncertain (챗봇에 아무것도 넘기지 않음)
    2) 후보 중 GPT도 고른 감정 = 확정
    3) 2등 규칙: 채팅 전체 1등이 70% 이상이고 GPT가 모델의 2등을 골랐으면 1등과 2등을 함께 확정
    4) 확정이 없으면 사용자에게 물어봄(빈도 제한에 걸리면 disagree)
    5) GPT가 판단 보류([])여도 모델이 70% 이상이면 그 감정이 맞는지 사용자에게 물어봄
       (빈도 제한에 걸리면 gpt_unclear, 챗봇에 아무것도 넘기지 않음)
    """
    if not model:
        return 'no_model', None, None
    candidates = []
    whole_ok = model['confidence'] >= minimum
    if whole_ok:
        candidates.append(model['emotion'])
    for emotion, confidence in model.get('parts') or []:
        if confidence >= minimum and emotion in EMOTIONS and emotion not in candidates:
            candidates.append(emotion)
    if not candidates:
        return 'uncertain', None, None
    gpt = [e for e in (gpt_emotions or []) if e in EMOTIONS]
    if not gpt:
        return ('asked', None, candidates[0]) if can_ask else ('gpt_unclear', None, None)
    final = [e for e in candidates if e in gpt]
    second = model.get('top2')
    if whole_ok and second in gpt and second not in final:
        if model['emotion'] not in final:
            final.insert(0, model['emotion'])
        final.append(second)
    if final:
        return 'agreed', SEP.join(_ordered(final)), None
    if can_ask:
        return 'asked', None, candidates[0]
    return 'disagree', None, None


def can_ask(recent_statuses, every):
    """같은 대화에서 최근 (every-1)개 사용자 메시지 안에 이미 물어본 적이 있으면 False.
    recent_statuses: 이번 메시지 '이전'의 사용자 메시지 상태들(최신순). every=3이면 3턴에 한 번까지만."""
    window = recent_statuses[:max(0, every - 1)]
    return not any(status in ASKED_STATES for status in window)


def _ordered(emotions):
    """중복을 빼고 순서를 지켜 최대 MAX_FINAL개만 남깁니다."""
    result = []
    for emotion in emotions:
        if emotion in EMOTIONS and emotion not in result:
            result.append(emotion)
    return result[:MAX_FINAL]


def ask_choices(asked_emotion, gpt_emotions):
    """감정을 물을 때 보여 줄 선택지. 모델 감정을 먼저, 그다음 GPT가 고른 감정(최대 3개).
    GPT가 판단을 보류했으면 모델 감정 하나만."""
    if not asked_emotion:
        return []
    return _ordered([asked_emotion] + [e for e in (gpt_emotions or []) if e in EMOTIONS])


def _as_list(asked):
    return [asked] if isinstance(asked, str) else [e for e in (asked or []) if e in EMOTIONS]


def _negated(text, position, word):
    """'분노는 아니고'처럼 감정 단어 바로 뒤에 부정이 오는지."""
    after = text[position + len(word): position + len(word) + 8]
    return bool(re.search(r'아니|아냐|아닌|아님|없', after))


def answer_by_keywords(text, asked_emotion):
    """asked_emotion: 감정 하나(문자열) 또는 선택지 목록."""
    options = _as_list(asked_emotion)
    if len(options) > 1:
        return _answer_choices(text, options)
    return _answer_one(text, options[0] if options else None)


def _answer_choices(text, options):
    """여러 선택지로 물었을 때의 대답 해석.
    예: '둘 다' -> ('yes', 선택지 전부) / '불안한 쪽이야' -> ('yes', ['불안'])
        '분노는 아니고 슬퍼' -> ('yes', ['슬픔']) / '아니 둘 다 아니야' -> ('no', [])"""
    positions = {}
    for emotion, words in ANSWER_WORDS.items():
        found = [(text.find(w), w) for w in words if w in text]
        kept = [pos for pos, w in found if not _negated(text, pos, w)]
        if kept:
            positions[emotion] = min(kept)
    named = sorted(positions, key=positions.get)
    if named:
        return 'yes', _ordered(named)
    if NO.search(text):
        return 'no', []
    if BOTH.search(text):
        return 'yes', _ordered(options)
    return 'unclear', []  # '응'만 하면 어느 쪽인지 알 수 없음


def _answer_one(text, asked_emotion):
    """질문에 대한 대답을 키워드로 해석합니다. ('yes'|'no'|'unclear', [사용자가 말한 감정들])
    예: '화가 나기도 하고 불안하기도 해'(분노를 물음) -> ('yes', ['분노', '불안'])
        '아니 그냥 슬퍼' -> ('no', ['슬픔'])"""
    positions = {}
    for emotion, words in ANSWER_WORDS.items():
        found = [text.find(w) for w in words if w in text]
        if found:
            positions[emotion] = min(found)
    named = sorted(positions, key=positions.get)  # 대답에 나온 순서
    others = [e for e in named if e != asked_emotion]
    if NO.search(text):
        return 'no', _ordered(others)
    if YES.search(text) or asked_emotion in named:
        return 'yes', _ordered([asked_emotion] + others)
    if others:
        return 'no', _ordered(others)
    return 'unclear', []


def resolve_answer(result, emotions, asked_emotion):
    """대답 해석 결과를 (상태, 최종 감정 문자열)로 바꿉니다. 여러 감정은 '분노,불안'처럼 쉼표로 잇습니다.
    asked_emotion: 감정 하나 또는 선택지 목록."""
    emotions = _ordered(emotions or [])
    options = _as_list(asked_emotion)
    if result == 'yes' and len(options) > 1:
        # 여러 선택지 중 고른 감정만 정답. '응'만 하고 고르지 않았으면 저장하지 않음.
        return ('user_confirmed', SEP.join(emotions)) if emotions else ('no_answer', None)
    if result == 'yes':
        return 'user_confirmed', SEP.join(_ordered(options + emotions))
    if emotions:  # 아니라고 하면서 다른 감정을 말함
        return 'user_confirmed', SEP.join(emotions)
    if result == 'no':
        return 'user_denied', None
    return 'no_answer', None


def split_final(final):
    """'분노,불안' -> ['분노', '불안']"""
    return [e for e in (final or '').split(SEP) if e in EMOTIONS]


def dominant(finals):
    """확정 감정 목록(오래된 순, '분노,불안'처럼 여러 개 가능)에서 가장 많이 나온 감정. 동률이면 더 최근 것."""
    counts, last_seen = {}, {}
    flat = [emotion for final in (finals or []) for emotion in split_final(final)]
    for index, emotion in enumerate(flat):
        if emotion in EMOTIONS:
            counts[emotion] = counts.get(emotion, 0) + 1
            last_seen[emotion] = index
    if not counts:
        return None
    return max(counts, key=lambda e: (counts[e], last_seen[e]))


def percent_scores(scores):
    """0~1 확률을 합계 100의 정수 점수로 바꿉니다(화면 표시용)."""
    total = sum(float(scores.get(e, 0.0)) for e in EMOTIONS)
    if total <= 0:
        return {e: 0 for e in EMOTIONS}
    exact = {e: float(scores.get(e, 0.0)) * 100 / total for e in EMOTIONS}
    result = {e: int(exact[e]) for e in EMOTIONS}
    remainder = 100 - sum(result.values())
    for e in sorted(EMOTIONS, key=lambda e: exact[e] - result[e], reverse=True)[:remainder]:
        result[e] += 1
    return result


SECRET = ' 이 정보가 있다는 사실이나 분류 결과, 점수를 사용자에게 말하지 않는다. 캐릭터의 말투는 그대로 유지한다.'


def chat_hint(final, source):
    """확정된 감정을 챗봇 지시문에 덧붙일 문장. final: '불안' 또는 '분노,불안'. source: 'agreed' 또는 'user_confirmed'."""
    emotions = split_final(final)
    if not emotions:
        return ''
    emotion = '·'.join(emotions)
    mixed = ' 여러 감정이 함께 있으므로 하나로 줄이지 말고 함께 받아 준다.' if len(emotions) > 1 else ''
    if source == 'agreed':
        how = '감정 분류 모델과 대화 분석이 같은 감정으로 판단했다.'
    else:
        how = '방금 사용자가 직접 자신의 마음이 이 감정이라고 답했다. 확인해 준 마음을 짧게 받아 주고 대화를 이어 간다.' + mixed
    return ('\n감정 참고(내부 정보): 사용자의 지금 중심 감정: ' + emotion + '. ' + how +
            ' 이 감정에 맞는 방향으로 공감하되, 감정 이름을 라벨처럼 붙여 단정하지 않는다.' + SECRET)


def ask_hint(emotion):
    """판단이 엇갈릴 때, 답변 끝에 채팅으로 감정을 확인하는 질문을 하게 하는 문장.
    emotion: 감정 하나 또는 선택지 목록(모델 감정, GPT 감정 순)."""
    options = _as_list(emotion)
    if len(options) > 1:
        words = [ASK_WORDS[e] for e in options]
        listed = ', '.join(words[:-1]) + ' 또는 ' + words[-1]
        return ('\n감정 확인(내부 정보): 사용자의 마음이 ' + listed + ' 중 어느 쪽인지 확실하지 않다. '
                '평소처럼 답하되, 답변의 마지막 문장에서 캐릭터 말투 그대로 지금 마음이 ' + listed +
                ' 중 어디에 가까운지 한 번만 부드럽게 물어본다. 예: "화가 나신 걸까요, 아니면 불안하셨던 걸까요?" '
                '이 선택지만 말하고 다른 감정을 덧붙이지 않으며, 여러 마음이 함께일 수도 있다는 여지를 남긴다.' + SECRET)
    emotion = options[0]
    return ('\n감정 확인(내부 정보): 사용자의 마음이 ' + ASK_WORDS[emotion] + '인지 확실하지 않다. '
            '평소처럼 답하되, 답변의 마지막 문장에서 캐릭터 말투 그대로 지금 마음이 ' + ASK_WORDS[emotion] +
            '에 가까운지 한 번만 부드럽게 물어본다. 예/아니오로 쉽게 답할 수 있게 묻고, 다른 감정 선택지를 나열하지 않는다.' + SECRET)


def denied_hint():
    return ('\n감정 참고(내부 정보): 방금 사용자가 짐작한 마음이 아니라고 답했다. 짐작을 고집하지 말고, '
            '사용자가 말하는 그대로를 받아들이며 대화를 이어 간다. 감정을 다시 묻지 않는다.' + SECRET)
