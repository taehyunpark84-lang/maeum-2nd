"""Story-driven visual guidance, rather than randomly selected colors/brightness."""
from app.art_direction import EMOTIONAL_FIDELITY, SUBJECTS, choose_direction


def test_direction_guidance_does_not_force_an_unrelated_palette_or_healing_arc():
    guidance = choose_direction([])
    assert guidance == choose_direction(['코발트와 황금색, 밝은 바탕과 또렷한 명암'])
    assert '무작위 팔레트를 우선하지 않는다' in guidance
    for axis in ('색감:', '구도:', '행동과 자세:', '표정:', '배경:', '빛과 질감:'):
        assert axis in guidance
    assert '사용자가 승인한 이야기' in EMOTIONAL_FIDELITY
    assert '일괄적으로 위로·안정·희망·쉼으로 바꾸지 않는다' in EMOTIONAL_FIDELITY
    assert '복합적인 마음' in guidance


def test_dark_and_unresolved_feelings_are_permitted_without_diagnosis_or_invented_harm():
    assert '어두운 색' in EMOTIONAL_FIDELITY and '사용할 수 있다' in EMOTIONAL_FIDELITY
    assert '해결된 것으로 그리지 않는다' in EMOTIONAL_FIDELITY
    assert '실제 심리상태를 판독한 결과가 아니다' in EMOTIONAL_FIDELITY
    assert '자해 방법' in EMOTIONAL_FIDELITY and '새로 만들지 말고' in EMOTIONAL_FIDELITY
