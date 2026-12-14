"""발표·시연용: 감정 모델(KoELECTRA)과 GPT의 감정 판단을 같은 문장으로 비교합니다.

실행 (backend 폴더에서, 감정 서버 8001이 켜져 있어야 함)
    .venv\\Scripts\\python.exe demo_model_vs_gpt.py
    .venv\\Scripts\\python.exe demo_model_vs_gpt.py "오늘 발표 망쳐서 너무 속상해" "그냥 그래"
    .venv\\Scripts\\python.exe demo_model_vs_gpt.py --repeat 5 --db

보여 주는 것
  1) 판단 근거  : 모델의 6감정 점수(%)와 1·2등, 문장별 결과
  2) 애매할 때  : 실제 앱 규칙(emotion_rules.decide)으로 '확정 / 70% 미만이라 안 넘김 / 사용자에게 물어봄' 판정
  3) 재현성     : 같은 문장을 여러 번 넣었을 때 모델 점수와 GPT 답이 매번 같은지
  4) 정답 기준  : (--db) 실제 대화에서 저장된 감정 기록이 어떤 상태로 확정됐는지

GPT는 실제 API를 부르므로 문장 수 × (반복 횟수 + 1)번만큼 소량 과금됩니다(AI_MODE=openai일 때).
"""
import argparse
import asyncio
import json
import sys

from app import config
from app.emotion_classifier import classify_chat
from app import emotion_chat_ai
from app.emotion_rules import decide, EMOTIONS

DEFAULT_SENTENCES = [
    # 감정이 분명할 것 같은 문장
    "드디어 합격했어! 너무 기뻐서 소리 질렀어",
    "팀플에서 나만 일 다 했는데 발표는 다른 애가 생색냈어. 진짜 화나",
    # 감정이 섞인 문장(문장별 분류·되묻기가 나올 수 있음)
    "발표 망쳐서 짜증나는데 내일 또 해야 돼서 걱정돼",
    # 애매한 문장(70% 미만이 나올 수 있음)
    "그냥 그래. 별일 없었어",
    "친구가 답장을 안 하네",
]

STATUS_TEXT = {
    'agreed': '✅ 확정 (모델·GPT 일치) → 챗봇이 이 감정으로 공감, 리포트에 기록',
    'asked': '❓ 서로 다름 → 챗봇이 사용자에게 "이 감정이 맞나요?" 하고 물어봄',
    'disagree': '↔ 서로 다름 (최근에 이미 물어봐서 이번엔 안 물음) → 감정 안 넘김',
    'uncertain': '… 모델 점수 70% 미만 → 감정을 넘기지 않음 (추측하지 않음)',
    'gpt_unclear': '… GPT가 판단 보류 → 감정 안 넘김',
    'no_model': '⚠ 감정 서버(8001) 응답 없음',
}


def bar(value, width=20):
    filled = round(value / 100 * width)
    return '█' * filled + '·' * (width - filled)


def model_line(model):
    if not model:
        return '응답 없음'
    return f"{model['emotion']} {model['confidence'] * 100:.1f}%"


async def gpt_judge(text):
    return await emotion_chat_ai.classify_chat_emotion('demo', [{'role': 'user', 'content': text}])


async def analyze(text, repeat):
    print('=' * 72)
    print(f'문장: "{text}"')
    model = await classify_chat([text])
    if not model:
        print('\n⚠ 감정 서버(8001)에서 응답이 없어요. 서버가 켜져 있는지 확인해 주세요.')
        return
    print('\n[1] 판단 근거 - 모델 6감정 점수')
    for emotion in sorted(EMOTIONS, key=lambda e: -model['scores'][e]):
        print(f"   {emotion}  {bar(model['scores'][emotion])} {model['scores'][emotion]:>3}%")
    print(f"   → 1등 {model['emotion']} ({model['confidence'] * 100:.1f}%), 2등 {model['top2'][1]}")
    parts = list(zip(model.get('pieces') or [], model.get('parts') or []))
    if len(parts) > 1:
        print('   문장별:')
        for piece, (emotion, conf) in parts:
            print(f'     - "{piece}" → {emotion} {conf * 100:.1f}%')

    gpt = await gpt_judge(text)
    status, final, asked = decide(model, gpt, config.EMOTION_MIN_CONFIDENCE, True)
    print('\n[2] 앱 규칙으로 판정')
    print(f"   모델: {model_line(model)} / GPT: {', '.join(gpt) if gpt else '판단 보류'}")
    print(f'   결과: {STATUS_TEXT.get(status, status)}')
    if final:
        print(f'   확정 감정: {final}')
    if asked:
        print(f'   물어볼 감정: {asked}')

    if repeat > 1:
        print(f'\n[3] 재현성 - 같은 문장 {repeat}번')
        model_runs, gpt_runs = [], []
        for _ in range(repeat):
            m = await classify_chat([text])
            model_runs.append(json.dumps(m['scores'], ensure_ascii=False, sort_keys=True) if m else 'None')
            gpt_runs.append(','.join(await gpt_judge(text)) or '판단 보류')
        for i, (m, g) in enumerate(zip(model_runs, gpt_runs), 1):
            print(f'   {i}회  모델 {m}   GPT {g}')
        same_model = len(set(model_runs)) == 1
        same_gpt = len(set(gpt_runs)) == 1
        print(f"   → 모델: {'매번 같음 ✅' if same_model else '달라짐'} / GPT: {'매번 같음' if same_gpt else '달라짐 ⚠'}")


def show_db(limit=20):
    from sqlalchemy import select
    from app.db import Db, Message, MessageEmotion
    print('=' * 72)
    print(f'[4] 정답 기준 - 실제 대화에서 저장된 감정 기록 (최근 {limit}개)')
    with Db() as db:
        rows = db.execute(select(Message.text, MessageEmotion.model_emotion, MessageEmotion.model_confidence,
                                 MessageEmotion.gpt_emotion, MessageEmotion.status, MessageEmotion.final_emotion)
                          .join(Message, Message.id == MessageEmotion.message_id)
                          .order_by(MessageEmotion.message_id.desc()).limit(limit)).all()
    counts = {}
    for text, m_emo, m_conf, g_emo, status, final in rows:
        counts[status] = counts.get(status, 0) + 1
        conf = f'{m_conf * 100:.0f}%' if m_conf is not None else '-'
        short = (text[:24] + '…') if len(text) > 24 else text
        print(f'   [{status:<14}] 모델 {m_emo or "-"} {conf:>4} | GPT {g_emo or "-":<6} | 확정 {final or "-":<6} | "{short}"')
    print('   상태별 개수:', ', '.join(f'{k} {v}' for k, v in counts.items()) or '기록 없음')
    print('   * agreed(일치)와 user_confirmed(사용자 확인)만 감정 리포트에 들어갑니다.')


async def main():
    parser = argparse.ArgumentParser(description='감정 모델과 GPT 판단 비교')
    parser.add_argument('sentences', nargs='*', help='비교할 문장(없으면 기본 예시)')
    parser.add_argument('--repeat', type=int, default=3, help='재현성 확인 반복 횟수(기본 3, 1이면 생략)')
    parser.add_argument('--db', action='store_true', help='실제 대화의 저장된 감정 기록도 보기')
    args = parser.parse_args()
    if config.AI_MODE != 'openai':
        print('⚠ AI_MODE가 openai가 아니라 GPT 판단은 항상 "판단 보류"로 나와요. .env를 확인해 주세요.')
    for text in args.sentences or DEFAULT_SENTENCES:
        await analyze(text, max(1, args.repeat))
    if args.db:
        show_db()


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')  # Windows 명령 창에서 한글·기호가 깨지지 않게
    asyncio.run(main())
