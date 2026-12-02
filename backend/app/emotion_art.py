"""그림 연출에 감정을 반영할지 결정합니다. 외부 라이브러리 없이 테스트할 수 있도록 분리했습니다."""
EMOTIONS = ('기쁨', '분노', '상처', '슬픔', '당황', '불안')

# Optional corroboration only. Approved context determines intensity and concrete visuals.
HINTS = {
    '기쁨': '이야기에 나온 활력·가벼움·자랑스러움·차분한 만족 중 실제 표현된 차이를 움직임·공간·빛으로 구체화한다. 과장된 환희나 미소를 일괄 추가하지 않는다',
    '분노': '무시되거나 불공정하다고 느낀 맥락의 긴장과 에너지를 몸짓·거리·선의 리듬에 반영한다. 차분해진 결말로 바꾸거나 말하지 않은 공격 행동을 추가하지 않는다',
    '상처': '서운함·소외·존중받지 못한 느낌이 이야기에서 어떻게 드러나는지 대상 사이 거리·시선·공간에 반영한다. 보호자나 화해를 임의로 추가하지 않는다',
    '슬픔': '슬픔·그리움·공허함의 강도와 지속 여부를 여백·자세·명암·질감에 반영한다. 따뜻한 동행이나 희망으로 덮지 않고 사용자가 말하지 않은 눈물도 단정하지 않는다',
    '당황': '예상하지 못한 상황의 멈춤·방향을 잡지 못한 느낌을 시선·비대칭·공간 리듬으로 표현한다. 이미 정리된 상태로 바꾸지 않는다',
    '불안': '걱정의 대상과 불확실성이 주는 긴장을 배치·자세·빛의 경계·반복되는 형태로 표현한다. 안정된 중심이나 안심하는 결말을 강제하지 않는다',
}


def decide(classifier, gpt_emotion, minimum):
    """(사용 여부, 이유). 분류 모델이 minimum 이상으로 확신하고 GPT의 독립 판단과 같을 때만 True."""
    if not classifier:
        return False, 'no_classifier'
    if classifier['confidence'] < minimum:
        return False, 'uncertain'
    gpt_emotion = (gpt_emotion or '').strip()
    if gpt_emotion not in EMOTIONS:
        return False, 'gpt_unclear'
    if gpt_emotion != classifier['emotion']:
        return False, 'disagree'
    return True, 'agreed'


def hint_text(emotion):
    return ('\n감정 참고: 승인된 이야기와 분류기가 함께 가리킨 중심 감정 후보는 ' + emotion + '이다. '
            '이 참고가 승인 내용·감정 강도·복합적인 마음을 덮어쓰지 않게 한다. '
            '구체적인 색과 화풍은 이야기의 맥락에 맞춰 결정한다: ' + HINTS[emotion])
