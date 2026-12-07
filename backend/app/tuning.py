"""실험할 값은 이 파일에서 변경합니다. 변경 후 API와 작업자를 모두 재시작하세요.
모델/프롬프트 버전과 시간/토큰은 metrics 테이블에 저장합니다. 대화 원문은 로그에 넣지 않습니다.
temperature/top_p는 모델별 지원이 달라 기본적으로 보내지 않습니다.
"""
import os

# 일마다 다른 모델을 씁니다. backend/.env에서 바꿀 수 있고, 비워 두면 아래 추천값을 씁니다.
#   챗봇 답장: 빠르고 자연스러운 글 / 마음 회의·작품(시): 지시를 잘 따르는 상위 모델
#   감정 판단·요약: 자주 불리거나 뒤에서 하는 일이라 빠르고 싼 모델
def _model(name, default):
    return os.getenv(name, '').strip() or default

CHAT_MODEL = _model('CHAT_MODEL', 'gpt-6.1-terra')        # 공간 대화 답장, 토론
COUNCIL_MODEL = _model('COUNCIL_MODEL', 'gpt-6.1-sol')    # 마음 회의(감정 패널·사회자)
EMOTION_MODEL = _model('EMOTION_MODEL', 'gpt-6-luna')     # 감정 판단, 감정 질문 대답 해석
SUMMARY_MODEL = _model('SUMMARY_MODEL', 'gpt-6-luna')     # 대화 요약, 그림 이야기 고르기
ART_MODEL = _model('ART_MODEL', 'gpt-6.1-sol')            # 그림 계획, 제목·시·해석, 작품 설명
IMAGE_MODEL = _model('IMAGE_MODEL', 'gpt-image-2.6-sunburst')  # 그림 생성(빠르게 하려면 gpt-image-2.6-flare, 가격 같음)
TEXT_MODEL = CHAT_MODEL  # 예전 코드 호환용
PROMPT_VERSION = 'persona-2026-11-24-v4'
TEXT_PROFILES = {
    # max_output_tokens에는 추론 토큰도 포함되므로 너무 낮게 지정하지 마세요.
    'chat': {'model': CHAT_MODEL, 'reasoning': {'effort': 'low'}, 'text': {'verbosity': 'low'}, 'max_output_tokens': 2200},
    'council': {'model': COUNCIL_MODEL, 'reasoning': {'effort': 'low'}, 'text': {'verbosity': 'low'}, 'max_output_tokens': 2200},
    'chat_emotion': {'model': EMOTION_MODEL, 'reasoning': {'effort': 'low'}, 'max_output_tokens': 700},
    'summary': {'model': SUMMARY_MODEL, 'reasoning': {'effort': 'low'}, 'max_output_tokens': 2600},
    'art': {'model': ART_MODEL, 'reasoning': {'effort': 'low'}, 'max_output_tokens': 4000},
}
# 토큰 추정은 한국어까지 보수적으로 문자 수로 잡습니다. 정확한 토크나이저로 교체 가능.
SUMMARY_TRIGGER_CHARS = 14000
RECENT_MESSAGE_COUNT = 16
SUMMARY_MAX_CHARS = 4000
IMAGE_OPTIONS = {
    'model': IMAGE_MODEL,
    'size': '1024x1536',  # 2:3 세로형. 앱에서는 비율 유지, 시는 이미지 아래 별도 표시.
    'quality': 'medium',  # low/medium/high 비교: 생성 시간·세부 표현·비용 기록
    'n': 1,
    'output_format': 'png',
}
# 다양성 실험: 지원 모델/추론 조합을 확인한 뒤 각 프로필에 temperature 또는 top_p를 추가하세요.
# 둘을 동시에 바꾸면 어떤 설정이 영향을 줬는지 비교하기 어렵습니다.
CHAT_TIMEOUT_SECONDS = 120
JOB_LEASE_SECONDS = 900
MAX_JOB_ATTEMPTS = 3

