"""서버 설정. API 키는 backend/.env에서만 읽습니다. 앱에는 전달하지 않습니다."""
import os
import math
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
# 이 프로젝트는 backend/.env를 설정의 기준으로 사용합니다.
# 터미널/IDE에 남아 있는 다른 OPENAI_API_KEY가 새 키를 가리지 않게 합니다.
# 운영에서 환경변수만 주입하려면 .env 파일을 배포하지 않습니다.
load_dotenv(ROOT / '.env', override=True)
DATA = Path(os.getenv('DATA_DIR', str(ROOT / 'storage'))).resolve()
DATA.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv('DATABASE_URL', f'sqlite:///{DATA / "maeum-2nd.db"}')
AI_MODE = os.getenv('AI_MODE', 'mock')  # openai로 바꾸면 실제 과금 호출
API_KEY = os.getenv('OPENAI_API_KEY', '')
# Empty for the notebook; set in the cloud to reject old/missing app versions.
MIN_APP_VERSION = os.getenv('MIN_APP_VERSION', '').strip()
# 사용자별 시간당 접수 한도. 운영 기본값은 10, 개발 시 .env에서 조절합니다.
IMAGE_REQUESTS_PER_HOUR = max(1, int(os.getenv('IMAGE_REQUESTS_PER_HOUR', '10')))

# Optional local model; unavailable/uncertain results never block artwork creation.
EMOTION_URL = os.getenv('EMOTION_URL', 'http://127.0.0.1:8001')
EMOTION_TIMEOUT = float(os.getenv('EMOTION_TIMEOUT', '8'))
EMOTION_MIN_CONFIDENCE = float(os.getenv('EMOTION_MIN_CONFIDENCE', '0.7'))
EMOTION_ART_HINT = os.getenv('EMOTION_ART_HINT', '1') == '1'

# Separate from artwork classification; fail at startup for invalid configuration.
# CHAT_EMOTION_MIN_CONFIDENCE from older .env files is intentionally ignored.
CHAT_EMOTION_TIMEOUT = float(os.getenv('CHAT_EMOTION_TIMEOUT', '2'))
CHAT_EMOTION_JUDGMENT_TIMEOUT = float(os.getenv('CHAT_EMOTION_JUDGMENT_TIMEOUT', '12'))
# --- 채팅 감정 (70% 기준 · 모델과 GPT 일치 · 채팅으로 확인 질문) ---
# 1이면 모든 채팅에서 감정을 판단합니다(앱 설정과 무관하게 항상 동작).
EMOTION_CHAT = os.getenv('EMOTION_CHAT', '1') == '1'
# 감정 모델에 넣을 '같은 대화의 최근 사용자 메시지' 수. 1 = 지금 메시지만
EMOTION_CHAT_TURNS = max(1, int(os.getenv('EMOTION_CHAT_TURNS', '1')))
# 1이면 한 채팅 안의 문장을 하나씩 따로도 분류해 복합 감정(예: 당황 + 분노)을 찾습니다.
EMOTION_SPLIT = os.getenv('EMOTION_SPLIT', '1') == '1'
# 모델과 GPT가 다를 때 사용자에게 묻는 빈도: 같은 대화에서 N턴에 한 번까지
EMOTION_ASK_EVERY = max(1, int(os.getenv('EMOTION_ASK_EVERY', '3')))
# GPT 감정 판단·대답 해석 최대 대기(초). 넘기면 판단 불가로 보고 감정 없이 답합니다.
EMOTION_GPT_TIMEOUT = float(os.getenv('EMOTION_GPT_TIMEOUT', '8'))
# 1이면 앱에 감정 점수를 보냅니다(1위 점수가 기준 이상일 때만). EMOTION_SHOW_ALL=1이면 기준 미만도 보냅니다.
EMOTION_SHOW_SCORE = os.getenv('EMOTION_SHOW_SCORE', '1') == '1'
EMOTION_SHOW_ALL = os.getenv('EMOTION_SHOW_ALL', '0') == '1'

for name, value in [('CHAT_EMOTION_TIMEOUT', CHAT_EMOTION_TIMEOUT),
                    ('CHAT_EMOTION_JUDGMENT_TIMEOUT', CHAT_EMOTION_JUDGMENT_TIMEOUT)]:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be finite and positive')

# --- 아이디·비밀번호 찾기 메일 (Gmail 예시) ---
# SMTP_USER: 보내는 Gmail 주소, SMTP_PASSWORD: Google 계정의 '앱 비밀번호'(16자리, 일반 비밀번호 아님)
# 비워 두면 메일 전송 요청은 실패 처리합니다. 이메일·인증번호는 로그에 출력하지 않습니다.
SMTP_HOST = os.getenv('SMTP_HOST', 'smtp.gmail.com')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER', '')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD', '').replace(' ', '')
MAIL_FROM = os.getenv('MAIL_FROM', SMTP_USER)
MAIL_FROM_NAME = os.getenv('MAIL_FROM_NAME', 'MIRROR:ME')
