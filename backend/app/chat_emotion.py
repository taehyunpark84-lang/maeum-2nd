"""Single-message chat reference. Artwork classification/aggregation stays separate."""
import asyncio
from dataclasses import dataclass
import json
import math
import time
import httpx
from . import config
from .emotion_classifier import EMOTIONS, MARKER_RE

DIRECTIONS = {
    '기쁨': '방법: 사용자가 반가워한 구체적 순간과 노력을 함께 짚고 기쁨을 나눈다. 작은 성취를 축소하거나 더 큰 목표를 바로 요구하지 않는다. 사용자가 원하면 좋은 순간을 더 이야기할 여지를 준다. 예시: "작은 일처럼 말했지만, 네게는 꽤 반가운 순간이었나 봐." 금지: 앞으로 모든 일이 잘된다는 보장, 성과 비교.',
    '슬픔': '방법: 상실·그리움·지침 중 사용자가 실제 말한 부분을 짚고 천천히 들어준다. 침묵과 여운을 허용하고 즉시 긍정하거나 해결책으로 덮지 않는다. 예시: "익숙했던 자리가 달라진 걸 느끼는 순간이 오래 남았을 수 있겠어. 서둘러 괜찮아지려 하지 않아도 돼." 금지: 시간 지나면 잊는다는 단정, 근거 없는 회복 약속.',
    '상처': '방법: 배려받지 못함·소외·존중받지 못한 느낌이 맥락에 있는지 조심스럽게 살핀다. 상대의 의도를 악의로 확정하지 않고 사용자의 존중받을 필요에 공감한다. 예시: "다른 사람은 챙기면서 너는 지나친 것처럼 느껴진 부분이 마음에 남았을 수 있겠어." 금지: 네가 예민하다는 평가, 관계 단절을 성급히 권하기.',
    '불안': '방법: 결과를 알 수 없는 부담을 인정하고 걱정이 이어지는 구체적 상황을 반영한다. 사용자가 도움을 원하면 지금 확인 가능한 사실과 추측을 나누고 실행 가능한 작은 한 단계를 함께 고른다. 예시: "아직 이유를 몰라서 여러 가능성을 계속 떠올리게 되는 것 같아. 원하면 지금 확인할 수 있는 것부터 같이 정리해 보자." 금지: 반드시 괜찮다는 보장, 생각을 그만하라는 지시.',
    '분노': '방법: 무시된 의견·불공정한 부담·침해된 경계 등 발언 속 이유를 짚는다. 화난 마음을 인정하되 공격이나 보복은 부추기지 않는다. 도움이 필요할 때 사실·요구·경계를 차분히 표현하는 문장을 함께 만든다. 예시: "어렵다고 미리 말했는데도 네 의견이 반영되지 않은 부분이 특히 답답했을 수 있겠어." 금지: 가해 의도 단정, 공격을 정당화하기.',
    '당황': '방법: 예상하지 못한 상황에서 무엇을 이해하지 못했는지 짧게 정리해 준다. 몰랐던 자신을 탓하지 않도록 여유를 주고 필요할 때 한 가지씩 맥락을 확인한다. 예시: "갑자기 의견을 묻는 상황이라 따라갈 틈이 없었을 수 있겠어. 바로 답을 정하지 않아도 돼." 금지: 무능하다는 평가, 추측한 상황을 사실로 설명하기.',
}
FEELINGS = {'기쁨': '기쁜 마음', '슬픔': '슬픈 마음', '상처': '서운하거나 마음이 다친 느낌',
            '불안': '걱정되는 마음', '분노': '화가 나는 마음', '당황': '당황스럽거나 어리둥절한 마음'}

@dataclass
class Reference:
    enabled: bool
    threshold: None = None  # wire compatibility; score thresholds are not used
    emotion: str | None = None
    confidence: float | None = None
    scores: dict | None = None
    included: bool | None = False
    reason: str = 'disabled'
    elapsed_ms: float = 0
    prepared: bool = False
    gpt_emotion: str | None = None
    judgment_status: str = 'not_run'
    safety_priority: bool = False
    emotion_relevant: bool | None = None
    clarification_needed: bool | None = None

    @property
    def mismatch(self):
        if self.scores is None or self.gpt_emotion is None:
            return None
        return self.emotion != self.gpt_emotion

    @property
    def clarification_required(self):
        return (self.judgment_status == 'completed' and self.emotion_relevant is True
                and self.clarification_needed is True and self.mismatch is True
                and not self.safety_priority)

    def clarification_question(self):
        if not self.clarification_required:
            return ''
        return (f'지금은 {FEELINGS[self.emotion]}과 {FEELINGS[self.gpt_emotion]} 중 어느 쪽에 더 가까울까요? '
                '다른 마음이어도 편하게 말해 주세요.')

    def prepare(self):
        """Called at the actual final GPT request, after its independent judgment."""
        self.prepared = True
        self.included = self.scores is not None
        if not self.included:
            return ''
        self.reason = 'included'
        if self.judgment_status == 'completed' and self.emotion_relevant is False:
            comparison = ('GPT가 원문과 맥락만 보고 감정 판단 대상이 아닌 일상 발화로 판단했다. '
                          '분류기가 낸 감정을 사용자에게 억지로 적용하거나 감정 확인 질문을 하지 않는다. '
                          '과도한 공감·감정 추측 대신 인사/잡담/신체 상태/현재 요청에 자연스럽게 응답한다. '
                          '예: 뭐해?에는 가볍게 대답하고, 배고프다에는 식사 이야기로 이어간다. '
                          '일상적인 후속 질문은 가능하나 감정 이름을 고르게 묻지 않는다.')
        else:
            comparison = ('독립 판단을 확인하지 못했으므로 일치 여부를 추정하거나 불일치 확인 질문을 만들지 않는다.'
                          if self.gpt_emotion is None else
                          f'GPT가 아래 점수를 보기 전에 원문과 맥락만으로 판단한 감정: {self.gpt_emotion}.')
        if self.clarification_required:
            comparison += (' 두 대표 감정이 다르다. 답변에서 어느 쪽이 정답이라고 단정하지 말고 공통으로 이해되는 경험에 짧게 공감한다. '
                           '서버가 답변 끝에 다음 확인 질문을 한 번 붙인다. 너는 이 답변에서 별도의 질문을 쓰지 말고 이 문장을 중복 출력하지 않는다: '
                           + self.clarification_question())
        elif self.safety_priority:
            comparison += ' 현재 긴급한 안전 대응이 우선이므로 감정 비교 질문을 붙이지 않는다. 기존 안전 지침을 우선한다.'
        elif self.judgment_status == 'completed' and self.emotion_relevant is True and self.mismatch is True:
            comparison += ' 두 대표 감정은 다르지만 독립 판단에서는 확인 질문이 필요하지 않다고 판단했다. 감정 확인 질문을 하지 말고 맥락과 요청을 우선해 자연스럽게 대화를 이어간다. 감정 이름을 선택하게 하거나 판정을 사용자에게 떠넘기지 않는다.'
        elif self.emotion_relevant is not False:
            comparison += ' 두 판단이 일치하면 해당 감정의 반응 방법을 중심으로 구체적으로 응답한다. 다른 점수는 복합적인 마음의 단서로만 참고한다. 확정 진단처럼 말하지 않는다. 확인 질문을 의무적으로 붙이지 않는다.'
        return '''\n\n[현재 사용자 메시지의 감정 참고]
KoELECTRA 6감정 반환 점수: ''' + json.dumps(self.scores, ensure_ascii=False) + f'''
KoELECTRA 대표 감정(최고 점수): {self.emotion}
이 점수는 합계가 약 1인 분류 분포다. 감정별 실제 강도나 정확도로 해석하지 않는다.
낮은 최고 점수도 배제하지 않는다. 여러 점수가 가까우면 복합적인 마음일 가능성을 열어 둔다.
''' + comparison + '''
이 결과는 틀릴 수 있는 보조 정보다. 사용자 발언과 이전 대화 맥락을 우선한다.
사용자의 감정을 단정하지 않고, 사용자가 정정하면 그 말을 따른다.
사용자가 그냥 들어달라고 하면 해결책을 서둘러 제안하지 않는다.
사용자가 실질적인 도움이나 다른 작업을 요청하면 그 요청을 존중한다.
사용자가 말하지 않은 사실·관계·회복을 예시에서 가져와 만들어내지 않는다.
일반 답변에서 분류 이름·숫자·내부 비교 과정을 분석 결과처럼 알리지 않는다. 디버깅 표시는 앱에서 처리한다.
아래 예시는 표현 방법을 설명할 뿐, 그대로 복사하거나 근거 없는 사연을 더하지 않는다.
기존 캐릭터 말투와 공통 안전 지침을 유지한다. 긴급한 안전 대응을 감정 확인 때문에 지연하지 않는다.
[감정별 반응 방법과 예시]
''' + '\n'.join(f'{e}: {DIRECTIONS[e]}' for e in EMOTIONS)

    def event(self, session, request, attempt):
        return dict(type='emotion_reference', session_id=session, request_id=request, attempt_id=attempt,
                    enabled=self.enabled, threshold=None, emotion=self.emotion,
                    confidence=self.confidence, included=self.included, reason=self.reason,
                    elapsed_ms=self.elapsed_ms, policy='all_scores_v3', scores=self.scores,
                    gpt_emotion=self.gpt_emotion, judgment_status=self.judgment_status,
                    mismatch=self.mismatch, clarification_required=self.clarification_required,
                    safety_priority=self.safety_priority, emotion_relevant=self.emotion_relevant,
                    clarification_needed=self.clarification_needed)


def valid_result(data):
    if not isinstance(data, dict):
        raise ValueError('Invalid result')
    scores = data.get('scores')
    if not isinstance(scores, dict) or set(scores) != set(EMOTIONS):
        raise ValueError('Missing emotions')
    values = list(scores.values())
    if any(type(v) not in (int, float) or not 0 <= v <= 1 or not math.isfinite(v) for v in values):
        raise ValueError('Invalid scores')
    confidence, emotion = data.get('confidence'), data.get('emotion')
    if (emotion not in EMOTIONS or type(confidence) not in (int, float)
            or not 0 <= confidence <= 1 or not math.isfinite(confidence) or confidence != scores[emotion]
            or confidence != max(values) or abs(sum(values) - 1) > .001 + 1e-12):
        raise ValueError('Inconsistent result')
    return emotion, confidence


async def classify_message(text, enabled, *, mock=False):
    result = Reference(enabled)
    if not enabled:
        return result
    if mock:
        result.reason = 'mock_mode'
        return result
    cleaned = MARKER_RE.sub('', text).strip()
    if len(cleaned) < 2:
        result.reason = 'too_short'
        return result
    if not config.EMOTION_URL:
        result.reason = 'unavailable'
        return result
    started = time.perf_counter()
    try:
        async with asyncio.timeout(config.CHAT_EMOTION_TIMEOUT):
            async with httpx.AsyncClient(timeout=config.CHAT_EMOTION_TIMEOUT, trust_env=False) as client:
                response = await client.post(config.EMOTION_URL.rstrip('/') + '/predict', json={'text': cleaned})
                response.raise_for_status()
                data = response.json()
                result.emotion, result.confidence = valid_result(data)
                result.scores = dict(data['scores'])  # no rounding, averaging, or renormalization
                result.reason = 'eligible'
    except (TimeoutError, httpx.TimeoutException):
        result.reason = 'timeout'
    except httpx.HTTPError:
        result.reason = 'unavailable'
    except (ValueError, TypeError, KeyError):
        result.reason = 'invalid_result'
    result.elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
    return result


def record_reference(user, event):
    try:
        from .db import Db, Metric
        with Db() as db:
            db.add(Metric(user_id=user, kind='chat_emotion', model='koelectra-emotion6',
                          settings=json.dumps(event, ensure_ascii=False),
                          seconds=event['elapsed_ms'] / 1000, usage='{}'))
            db.commit()
    except Exception:
        pass
