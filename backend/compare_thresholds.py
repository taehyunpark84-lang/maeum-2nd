"""감정 모델 기준(70%, 75%, 80% …)을 바꾸면 결과가 어떻게 달라지는지 비교합니다.

evaluate_emotion_agreement.py를 한 번 실행해 만든 emotion_eval_results.csv만 읽으므로
감정 서버나 GPT를 다시 부르지 않습니다(비용 없음, 바로 끝남).

실행 (backend 폴더에서):
    .venv\\Scripts\\python.exe compare_thresholds.py
    .venv\\Scripts\\python.exe compare_thresholds.py --thresholds 0.6 0.7 0.75 0.8 0.85 0.9
결과: 화면 표 + threshold_compare.txt
"""
import argparse
import csv
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')


def wilson(hit, total, z=1.96):
    """95% 신뢰구간(윌슨). 문장 수가 적으면 구간이 넓어져 '우연일 수 있는 차이'를 보여 줍니다."""
    if not total:
        return (0.0, 0.0)
    p = hit / total
    center = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return (max(0.0, center - half), min(1.0, center + half))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', default=str(ROOT / 'emotion_eval_results.csv'))
    parser.add_argument('--thresholds', type=float, nargs='*',
                        default=[0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95])
    args = parser.parse_args()
    path = Path(args.csv)
    if not path.exists():
        raise SystemExit(f'{path.name}이 없어요. 먼저 evaluate_emotion_agreement.py를 한 번 실행해 주세요.')
    with open(path, encoding='utf-8-sig') as file:
        rows = [{**r, 'model_conf': float(r['model_conf'])} for r in csv.DictReader(file)]
    n = len(rows)

    gpt_decided = [r for r in rows if r['gpt'] in EMOTIONS]
    gpt_ok = sum(r['gpt'] == r['label'] for r in gpt_decided)
    lines = [f'기준별 비교 (평가 문장 {n}개)',
             f'참고) GPT 혼자 적용: 적용 {len(gpt_decided) / n:.1%}, 맞은 비율 '
             f'{gpt_ok / max(1, len(gpt_decided)):.1%}, 틀린 감정으로 대응 {len(gpt_decided) - gpt_ok}번',
             '',
             f'{"기준":>5} | {"적용 비율":>14} | {"적용했을 때 맞은 비율":>20} | {"95% 범위":>13} | {"틀림":>4} | {"물어봄":>5} | {"모델 혼자(기준 이상)":>18}',
             '-' * 100]
    for t in sorted(args.thresholds):
        confident = [r for r in rows if r['model_conf'] >= t]
        agreed = [r for r in confident if r['gpt'] == r['model']]
        ok = sum(r['model'] == r['label'] for r in agreed)
        asked = sum(r['gpt'] in EMOTIONS and r['gpt'] != r['model'] for r in confident)
        model_only_ok = sum(r['model'] == r['label'] for r in confident)
        low, high = wilson(ok, len(agreed))
        acc = f'{ok / len(agreed):.1%} ({ok}/{len(agreed)})' if agreed else '-'
        model_only = f'{model_only_ok / len(confident):.1%} ({model_only_ok}/{len(confident)})' if confident else '-'
        lines.append(f'{t:>5.0%} | {len(agreed) / n:>6.1%} ({len(agreed):>3}개) | {acc:>20} | '
                     f'{low:>5.1%}~{high:<6.1%} | {len(agreed) - ok:>4} | {asked:>5} | {model_only:>18}')
    lines += ['',
              '읽는 법',
              '- 적용 비율: 모델 기준 이상 + GPT 일치로 감정을 챗봇에 넘긴 문장 비율',
              '- 적용했을 때 맞은 비율: 넘긴 감정이 정답과 맞은 비율 (지금 앱 70% 기준의 93%가 이 값)',
              '- 95% 범위: 문장 수가 적어 생기는 오차 범위. 두 기준의 범위가 많이 겹치면 차이가 우연일 수 있음',
              '- 틀림: 틀린 감정으로 대응한 횟수 / 물어봄: 기준 이상인데 GPT와 달라 사용자에게 물어볼 문장 수',
              '- 모델 혼자(기준 이상): GPT 확인 없이 모델 점수만으로 넘겼을 때 맞은 비율 (GPT 교차 확인 효과 비교용)']
    text = '\n'.join(lines)
    (ROOT / 'threshold_compare.txt').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
