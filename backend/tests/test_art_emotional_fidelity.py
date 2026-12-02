"""Capture actual planning/image SDK boundaries using synthetic stories and replies."""
import asyncio
import base64
from types import SimpleNamespace
import pytest
from test_shared_history import person
from app import ai
from app.art_direction import EMOTIONAL_FIDELITY, SUBJECTS
from app.emotion_art import HINTS

ELEMENTS = {
    'palette':'짙은 회색과 탁한 보라의 좁은 범위, 작은 색 대비',
    'composition':'의자를 화면 한쪽에 두고 다른 쪽의 빈 공간으로 거리감',
    'body_language':'휴대폰을 내려놓고 어깨를 낮춘 채 멈춰 있는 인물',
    'facial_expression':'입술을 다물고 시선을 낮춘 복합적인 표정',
    'setting':'사용자가 말한 실내 방, 창밖의 날씨는 특정하지 않음',
    'light_and_texture':'옆에서 들어오는 낮은 빛과 거친 종이 결',
}

@pytest.mark.parametrize('story',[
    '친구들이 나만 빼고 만났어. 화도 나고 서운해. 아직 풀리지 않았어. 혼자 방에서 휴대폰을 내려놓았어.',
    '발표는 끝났지만 전혀 후련하지 않아. 긴장감이 그대로 남아 있고 웃고 싶은 기분은 아니야.',
    '합격해서 기쁘지만 가족과 멀리 떨어져 지내야 해서 슬프고 걱정도 돼. 두 마음이 함께 있어.',
])
def test_approved_emotion_and_explicit_elements_reach_actual_image_request(person,monkeypatch,story):
    captured={}
    async def parse(**kwargs):
        captured['planning']=kwargs
        return SimpleNamespace(status='completed',usage=None,output_parsed=ai.ArtPlanDraft(
            title='한쪽의 빈자리',poem='아직 남아 있는 마음',interpretation='거리와 여백을 표현한 작품',
            style='색연필 세밀화',emotion='상처',visual_elements=ai.VisualElements(**ELEMENTS),
            image_prompt='승인 이야기의 인물과 빈자리를 중심으로 구성한 방 안의 장면'))
    async def generate(**kwargs):
        captured['image']=kwargs
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(b'fixture').decode())],usage=None)
    monkeypatch.setattr(ai,'AI_MODE','openai');monkeypatch.setattr(ai,'EMOTION_ART_HINT',False)
    monkeypatch.setattr(ai,'client',lambda:SimpleNamespace(responses=SimpleNamespace(parse=parse),images=SimpleNamespace(generate=generate)))
    plan=asyncio.run(ai.plan_art(person,story,'female'))
    assert captured['planning']['input']==story
    assert captured['planning']['text_format'] is ai.ArtPlanDraft
    assert captured['planning']['store'] is False
    instructions=captured['planning']['instructions']
    for text in [EMOTIONAL_FIDELITY,SUBJECTS,'복합적인 마음','근거 없는 위로·희망·회복으로 결말을 바꾸지 않는다']:
        assert text in instructions
    for text in ('위로와 쉼의 시각 언어로 재해석한다','장면 전체는 안정적이고 위로가 느껴지도록','안심이 되는 빛'):
        assert text not in instructions
    assert plan.visual_elements.model_dump()==ELEMENTS
    assert asyncio.run(ai.draw(person,plan.image_prompt))==b'fixture'
    assert captured['image']['prompt']==plan.image_prompt
    for text in [EMOTIONAL_FIDELITY,*ELEMENTS.values(),'현재 사용자 설정 성별은 여성']:
        assert text in captured['image']['prompt']
    assert ai.ArtPlan.model_validate_json(plan.model_dump_json()).image_prompt==plan.image_prompt


def test_largest_new_draft_still_round_trips_in_legacy_worker_plan_limit(person,monkeypatch):
    async def parse(**kwargs):
        return SimpleNamespace(status='completed',usage=None,output_parsed=ai.ArtPlanDraft(
            title='검증',poem='시',interpretation='설명',emotion='불안',
            visual_elements=ai.VisualElements(**{k:'가'*300 for k in ELEMENTS}),image_prompt='나'*2500))
    async def classify(_):return {'emotion':'불안','confidence':.9}
    monkeypatch.setattr(ai,'AI_MODE','openai');monkeypatch.setattr(ai,'EMOTION_ART_HINT',True)
    monkeypatch.setattr(ai,'client',lambda:SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    monkeypatch.setattr(ai,'classify_story',classify)
    plan=asyncio.run(ai.plan_art(person,'불안이 남아 있는 저녁','female'))
    assert len(plan.image_prompt)<=8000
    assert ai.ArtPlan.model_validate_json(plan.model_dump_json()).visual_elements is not None
    legacy=ai.ArtPlan.model_validate({'title':'기존','poem':'시','interpretation':'설명','image_prompt':'기존 저장 계획'})
    assert legacy.visual_elements is None


def test_preview_keeps_qualified_mixed_feelings_and_does_not_turn_ai_comfort_into_user_feeling(person,monkeypatch):
    captured={}
    original='조금 나아진 것 같기도 하지만 아직 서운함과 불안이 남아 있어.'
    async def parse(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status='completed',usage=None,output_parsed=ai.StoryDecision(has_new_material=True,story=original))
    monkeypatch.setattr(ai,'AI_MODE','openai');monkeypatch.setattr(ai,'client',lambda:SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    result=asyncio.run(ai.select_art_story(person,[{'role':'user','content':original}],[], '', ''))
    assert result.story==original
    assert '사용자의 표현과 AI의 추측을 구분' in captured['instructions']
    assert '부정·추측·과거/현재의 차이를 유지' in captured['instructions']
    assert '긍정적으로 순화하거나 강도를 과장하지 않는다' in captured['instructions']
    assert original in captured['input']


def test_finished_art_description_stays_visual_and_does_not_diagnose(person,monkeypatch):
    captured={}
    async def create(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status='completed',usage=None,output_text='인물의 낮은 시선과 넓은 빈 공간이 함께 표현되어 있어요.')
    monkeypatch.setattr(ai,'AI_MODE','openai');monkeypatch.setattr(ai,'client',lambda:SimpleNamespace(responses=SimpleNamespace(create=create)))
    plan=ai.ArtPlan(title='제목',poem='남아 있는 마음',interpretation='',image_prompt='방 안의 인물')
    asyncio.run(ai.describe_art(person,'forest',plan,b'fixture'))
    assert '심리상태·성격·병명·위험도를 판독하거나' in captured['instructions']
    assert '위로나 안심으로 바꾸어 설명하지 않는다' in captured['instructions']
    assert captured['input'][0]['content'][1]['type']=='input_image'


def test_art_hint_preserves_unresolved_emotions_without_prescribing_recovery():
    assert '가라앉히는 구도' not in HINTS['분노']
    assert '안심이 되는 빛' not in HINTS['불안']
    assert '이미 정리된 상태로 바꾸지 않는다' in HINTS['당황']
    assert '희망으로 덮지 않고' in HINTS['슬픔']
