"""감정 모델이 실제로 도움이 되는지 숫자로 확인합니다.

정답이 있는 문장(emotion_eval_300.csv: 공감형 대화 깨끗한 test에서 감정별 50개)으로
  - 모델 혼자 / GPT 혼자 / 모델+GPT가 일치할 때만
세 방식의 감정 판단 정확도를 비교합니다.

앱과 똑같은 조건으로 평가합니다.
  - 모델: 감정 서버(EMOTION_URL)의 /predict_batch
  - GPT : 앱과 같은 모델(TEXT_PROFILES['chat_emotion'])과 같은 지시문(CHAT_EMOTION_INSTRUCTIONS)
  - 기준: EMOTION_MIN_CONFIDENCE (기본 0.7)

실행 (backend 폴더에서, 감정 서버를 켜 둔 상태로):
    .venv\\Scripts\\python evaluate_emotion_agreement.py
    .venv\\Scripts\\python evaluate_emotion_agreement.py --limit 30      # 먼저 30문장만 시험
결과:
    emotion_eval_results.csv   문장별 결과
    emotion_eval_summary.txt   요약표
"""
import argparse
import asyncio
import csv
import json
import time
import urllib.request
from collections import Counter
from pathlib import Path

from app import config
from app.tuning import TEXT_PROFILES
from app.ai import client
from app.emotion_chat_ai import ChatEmotion, CHAT_EMOTION_INSTRUCTIONS

ROOT = Path(__file__).resolve().parent
EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')
UNCLEAR = '판단 어려움'


def load(path, limit):
    with open(path, encoding='utf-8-sig') as file:
        rows = list(csv.DictReader(file))
    return rows[:limit] if limit else rows


def model_predict(texts):
    """감정 서버에 32개씩 보내 1위 감정과 확률을 받습니다."""
    out = []
    for start in range(0, len(texts), 32):
        batch = texts[start:start + 32]
        request = urllib.request.Request(config.EMOTION_URL.rstrip('/') + '/predict_batch',
            data=json.dumps({'texts': batch}, ensure_ascii=False).encode('utf-8'),
            headers={'Content-Type': 'application/json'}, method='POST')
        with urllib.request.urlopen(request, timeout=60) as response:
            results = json.loads(response.read().decode('utf-8'))['results']
        if len(results) != len(batch):
            raise RuntimeError('감정 서버가 빈 문장을 건너뛰었습니다. CSV에 빈 문장이 있는지 확인하세요.')
        out += [(row['emotion'], float(row['confidence'])) for row in results]
        print(f'  모델 {min(start + 32, len(texts))}/{len(texts)}', flush=True)
    return out


async def gpt_predict(texts, concurrency):
    """앱과 같은 지시문으로 GPT 판단. 실패는 '오류'로 따로 셉니다."""
    gate = asyncio.Semaphore(concurrency)
    done = 0

    async def one(text):
        nonlocal done
        async with gate:
            error = 'incomplete'
            for attempt in range(3):
                try:
                    response = await asyncio.wait_for(client().responses.parse(
                        **TEXT_PROFILES['chat_emotion'], instructions=CHAT_EMOTION_INSTRUCTIONS,
                        input=json.dumps([{'role': 'user', 'content': text}], ensure_ascii=False),
                        text_format=ChatEmotion, store=False), 60)
                    if response.status == 'completed' and response.output_parsed is not None:
                        result = response.output_parsed.main   # 평가는 GPT의 1순위 감정으로 비교
                        break
                except Exception as exc:
                    error = type(exc).__name__
                await asyncio.sleep(2 * (attempt + 1))
            else:
                result = '오류:' + error
            done += 1
            if done % 25 == 0 or done == len(texts):
                print(f'  GPT {done}/{len(texts)}', flush=True)
            return result

    return await asyncio.gather(*(one(text) for text in texts))


def rate(hit, total):
    return f'{hit / total * 100:5.1f}% ({hit}/{total})' if total else '   -  (0/0)'


def summarize(rows, threshold):
    n = len(rows)
    lines = []
    add = lines.append
    model_ok = sum(r['model'] == r['label'] for r in rows)
    gpt_decided = [r for r in rows if r['gpt'] in EMOTIONS]
    gpt_ok = sum(r['gpt'] == r['label'] for r in gpt_decided)
    confident = [r for r in rows if r['model_conf'] >= threshold]
    agreed = [r for r in confident if r['gpt'] == r['model']]
    disagree = [r for r in confident if r['gpt'] in EMOTIONS and r['gpt'] != r['model']]
    errors = sum(r['gpt'].startswith('오류') for r in rows)

    add(f'감정 판단 비교 (문장 {n}개, 기준 {threshold:.0%}, GPT 모델 {TEXT_PROFILES["chat_emotion"]["model"]})')
    add('=' * 72)
    add('1) 각자 혼자 판단했을 때')
    add(f'   모델 혼자 정확도 (항상 하나를 고름)        {rate(model_ok, n)}')
    add(f'   GPT 혼자 정확도 (판단 어려움도 틀림으로)    {rate(gpt_ok, n)}')
    add(f'   GPT가 판단 어려움이라고 한 비율             {rate(sum(r["gpt"] == UNCLEAR for r in rows), n)}')
    if errors:
        add(f'   GPT 호출 오류                               {rate(errors, n)}  ← 많으면 결과를 믿기 어려움')
    add('')
    add('2) 앱에서 감정별 대응을 "적용했을 때" 맞은 비율 (← 핵심)')
    add('   B. GPT 혼자 감정을 정해서 적용')
    add(f'      적용한 비율 {rate(len(gpt_decided), n)}')
    add(f'      적용했을 때 맞은 비율 {rate(gpt_ok, len(gpt_decided))}   틀린 감정으로 대응 {len(gpt_decided) - gpt_ok}번')
    add(f'   C. 모델 {threshold:.0%} 이상 + GPT 일치할 때만 적용 (지금 앱)')
    agreed_ok = sum(r['model'] == r['label'] for r in agreed)
    add(f'      적용한 비율 {rate(len(agreed), n)}')
    add(f'      적용했을 때 맞은 비율 {rate(agreed_ok, len(agreed))}   틀린 감정으로 대응 {len(agreed) - agreed_ok}번')
    add(f'   참고) 모델 {threshold:.0%} 이상이지만 GPT와 달라서 사용자에게 물어볼 문장 {len(disagree)}개')
    if disagree:
        add(f'         그중 모델이 맞은 것 {sum(r["model"] == r["label"] for r in disagree)}개, '
            f'GPT가 맞은 것 {sum(r["gpt"] == r["label"] for r in disagree)}개')
    add('')
    add('3) 감정별 "적용했을 때 맞은 비율"')
    add(f'   {"감정":<4} {"B. GPT 혼자":>22} {"C. 모델+GPT 일치":>24}')
    for emotion in EMOTIONS:
        b = [r for r in gpt_decided if r['gpt'] == emotion]
        c = [r for r in agreed if r['model'] == emotion]
        add(f'   {emotion:<4} {rate(sum(r["label"] == emotion for r in b), len(b)):>22} '
            f'{rate(sum(r["label"] == emotion for r in c), len(c)):>24}')
    add('')
    add('읽는 법')
    add('- "적용했을 때 맞은 비율"이 C가 B보다 높으면: 모델이 있으면 감정을 잘못 짚은 대응이 줄어든다.')
    add('- "적용한 비율"은 C가 더 낮을 수밖에 없다. 나머지는 감정 없이 대화하거나 사용자에게 물어본다.')
    add('- C의 정확도가 높은 이유에는 "확실한 문장에만 적용해서"도 포함된다. 그래서 발표할 때는')
    add('  "적용 비율이 X%로 줄어든 대신, 틀린 감정으로 대응한 횟수가 B의 N번에서 C의 M번으로 줄었다"처럼 둘을 함께 말한다.')
    add('- 정답은 대화 전체에 붙은 감정이라, 문장만으로는 누구도 맞히기 어려운 문장이 섞여 있다(라벨 한계).')
    add('  그래서 절대 점수보다 B와 C의 차이를 보는 것이 중요하다.')
    return '\n'.join(lines)


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', default=str(ROOT / 'emotion_eval_300.csv'))
    parser.add_argument('--limit', type=int, default=0, help='앞에서부터 N문장만 평가')
    parser.add_argument('--concurrency', type=int, default=6, help='GPT 동시 요청 수')
    args = parser.parse_args()

    if not config.API_KEY:
        raise SystemExit('backend/.env에 OPENAI_API_KEY가 없습니다.')
    rows = load(args.csv, args.limit)
    texts = [row['text'] for row in rows]
    started = time.perf_counter()
    print(f'문장 {len(rows)}개 평가 시작', flush=True)
    try:
        model = model_predict(texts)
    except Exception as exc:
        raise SystemExit(f'감정 서버에 연결하지 못했습니다({type(exc).__name__}). '
                         f'scripts\\emotion_server에서 감정 서버를 먼저 켜 주세요. 주소: {config.EMOTION_URL}')
    gpt = await gpt_predict(texts, args.concurrency)

    results = []
    for row, (m_emotion, m_conf), g_emotion in zip(rows, model, gpt):
        results.append({'id': row['id'], 'label': row['label'], 'text': row['text'],
                        'model': m_emotion, 'model_conf': m_conf, 'gpt': g_emotion})
    threshold = config.EMOTION_MIN_CONFIDENCE
    for r in results:
        confident = r['model_conf'] >= threshold
        r['app_status'] = ('uncertain' if not confident else 'agreed' if r['gpt'] == r['model']
                           else 'asked' if r['gpt'] in EMOTIONS else 'gpt_unclear')

    with open(ROOT / 'emotion_eval_results.csv', 'w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=['id', 'label', 'model', 'model_conf', 'gpt', 'app_status', 'text'])
        writer.writeheader()
        for r in results:
            writer.writerow({**r, 'model_conf': round(r['model_conf'], 4)})
    summary = summarize(results, threshold)
    (ROOT / 'emotion_eval_summary.txt').write_text(summary, encoding='utf-8')
    print('\n' + summary)
    print(f'\n걸린 시간 {time.perf_counter() - started:.0f}초. 문장별 결과: emotion_eval_results.csv')


if __name__ == '__main__':
    asyncio.run(main())
