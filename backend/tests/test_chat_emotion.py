"""Synthetic classifier + captured SDK input; no real secrets, model, or network."""
import asyncio
import json
import math
import time
from types import SimpleNamespace
import httpx
import pytest
from sqlalchemy import select
from test_flow import client
from test_shared_history import person, enter, add_message
from app import ai, main, config, chat_emotion as emotion
from app.db import Db, User, Metric, Message, uid

FIELD = 'chat_emotion_reference_enabled'

def result(label='불안', score=.82):
    return {'emotion': label, 'confidence': score, 'scores': {
        e: score if e == label else (1-score)/5 for e in emotion.EMOTIONS}}

@pytest.fixture
def wire(monkeypatch):
    captured, analyzed = [], []
    state = {'response': result(), 'failure': False, 'delay': 0, 'http_error': False, 'judgment': '불안', 'safety_priority': False, 'judge_failure': False, 'judge_delay': 0, 'judge_invalid': False, 'judged': [], 'order': [], 'emotion_relevant': True, 'clarification_needed': True, 'answer': '합성 답변입니다.'}
    class Stream:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        def __aiter__(self): return self.events()
        async def events(self):
            if state['failure']: raise RuntimeError('synthetic SDK failure')
            if state['answer']:
                yield SimpleNamespace(type='response.output_text.delta', delta=state['answer'])
        async def get_final_response(self): return SimpleNamespace(status='completed', usage=None)
    def stream(**kwargs):
        state['order'].append('answer')
        captured.append(kwargs)
        return Stream()
    async def parse(**kwargs):
        state['order'].append('judge')
        state['judged'].append(kwargs)
        if state['judge_delay']: await asyncio.sleep(state['judge_delay'])
        if state['judge_failure']: raise RuntimeError('synthetic judgment failure')
        parsed = {'emotion': 'invalid'} if state['judge_invalid'] else {
            'emotion':state['judgment'], 'safety_priority':state['safety_priority'],
            'emotion_relevant':state['emotion_relevant'], 'clarification_needed':state['clarification_needed']}
        return SimpleNamespace(status='completed', output_parsed=parsed, usage=None)
    async def handler(request):
        analyzed.append(json.loads(request.content))
        if state['delay']: await asyncio.sleep(state['delay'])
        if state['http_error']: raise httpx.ConnectError('synthetic', request=request)
        return httpx.Response(200, json=state['response'])
    original = httpx.AsyncClient
    monkeypatch.setattr(emotion.httpx, 'AsyncClient', lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(ai, 'AI_MODE', 'openai')
    monkeypatch.setattr(main, 'AI_MODE', 'openai')
    monkeypatch.setattr(ai, 'client', lambda: SimpleNamespace(responses=SimpleNamespace(stream=stream, parse=parse)))
    return state, captured, analyzed

def send(sid, enabled=False, text='합성 현재 메시지', request=None, omit=False):
    body = {'request_id': request or uid(), 'text': text}
    if not omit: body[FIELD] = enabled
    response = client.post(f'/sessions/{sid}/chat', json=body)
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]

def reference(events): return next(e for e in events if e['type']=='emotion_reference')


def test_account_default_and_patch_false_omission_and_isolation(person):
    assert client.get('/me').json()[FIELD] is False
    assert client.patch('/me', json={FIELD:True}).json()[FIELD] is True
    assert client.patch('/me', json={'gender':'female'}).json()[FIELD] is True
    assert client.patch('/me', json={FIELD:False}).json()[FIELD] is False
    with Db() as db:
        assert db.get(User,person).chat_emotion_reference_enabled is False
        other=User(username=uid(), nickname='other',password_hash='unused')
        db.add(other); db.commit()
        assert other.chat_emotion_reference_enabled is False

@pytest.mark.parametrize('bad',[None,'false','true',0,1,[],{}])
def test_strict_boolean_contract(person,bad):
    assert client.patch('/me',json={FIELD:bad}).status_code==422
    sid=enter('forest')
    assert client.post(f'/sessions/{sid}/chat',json={'request_id':uid(),'text':'hello',FIELD:bad}).status_code==422

@pytest.mark.parametrize('label',emotion.EMOTIONS)
@pytest.mark.parametrize('score',[.17,.6999,.7])
def test_all_valid_scores_include_six_directions_and_preserve_raw_context(person, wire, label, score):
    included = True
    state,captured,analyzed=wire
    state['response']=result(label,score)
    sid=enter('forest'); add_message(sid,'보존할 과거 대화'); add_message(sid,'과거 답변','assistant')
    text=('지금 내 이야기. '+('긴 메시지를 축약하지 않아요. '*100)).strip()
    e=reference(send(sid,True,text))
    assert len(analyzed)==1 and analyzed[0]=={'text':text}
    assert e['confidence']==score and e['included'] is included
    assert e['reason']=='included' and e['threshold'] is None
    assert e['scores']==state['response']['scores'] and e['policy']=='all_scores_v3'
    assert state['order']==['judge','answer']
    judgment=state['judged'][0]
    assert judgment['input']==captured[0]['input']
    assert '[현재 사용자 메시지의 감정 참고]' not in judgment['instructions']
    assert 'KoELECTRA' not in judgment['instructions']
    assert all(direction not in judgment['instructions'] for direction in emotion.DIRECTIONS.values())
    assert judgment['store'] is False
    instructions=captured[0]['instructions']
    assert '[공통 안전 대응 원칙]' in instructions and '토리' in instructions
    assert ('[현재 사용자 메시지의 감정 참고]' in instructions) is included
    assert all(direction in instructions for direction in emotion.DIRECTIONS.values())
    assert json.dumps(state['response']['scores'],ensure_ascii=False) in instructions
    assert text in json.dumps(captured[0]['input'],ensure_ascii=False)
    assert '보존할 과거 대화' in json.dumps(captured[0]['input'],ensure_ascii=False)
    # Another request does not inherit the first request's reference block.
    send(sid,False)
    assert len(analyzed)==1 and '[현재 사용자 메시지의 감정 참고]' not in captured[1]['instructions']
    assert len(state['judged'])==1


def test_off_body_overrides_true_and_omission_uses_account_without_saving_body(person,wire):
    _,captured,analyzed=wire
    sid=enter('forest')
    client.patch('/me',json={FIELD:True})
    assert reference(send(sid,False))['reason']=='disabled'
    assert not analyzed
    assert reference(send(sid,omit=True))['included'] is True
    assert client.get('/me').json()[FIELD] is True
    client.patch('/me',json={FIELD:False})
    send(sid,True)
    assert client.get('/me').json()[FIELD] is False

@pytest.mark.parametrize('text',['응','네',' [이모티콘:미소] '])
def test_short_text_never_calls_model(person,wire,text):
    _,captured,analyzed=wire
    assert reference(send(enter('cafe'),True,text))['reason']=='too_short'
    assert not analyzed and len(captured)==1

@pytest.mark.parametrize('bad',[None,{}, {'scores':{}}, 'invalid',
    {'emotion':'알수없음','confidence':.8,'scores':result()['scores']}])
def test_invalid_shape_falls_back(person,wire,bad):
    state,captured,_=wire;state['response']=bad
    events=send(enter('ocean'),True)
    assert reference(events)['reason']=='invalid_result' and events[-1]['type']=='done'
    assert '[현재 사용자 메시지의 감정 참고]' not in captured[0]['instructions']

@pytest.mark.parametrize('bad',[-.1,1.1,'0.82',True,float('nan'),float('inf')])
def test_invalid_numeric_scores(bad):
    data=result();data['scores']['불안']=bad
    with pytest.raises(ValueError): emotion.valid_result(data)

def test_validation_consistency_ties_and_sum_tolerance():
    for change in [{'emotion':'슬픔'}, {'confidence':.81}, {'confidence':True}]:
        data={**result(),**change}
        with pytest.raises(ValueError): emotion.valid_result(data)
    data=result();del data['scores']['당황']
    with pytest.raises(ValueError): emotion.valid_result(data)
    data=result();data['scores']['당황']+=.0009
    assert emotion.valid_result(data)==('불안',.82)
    data['scores']['당황']+=.0002
    with pytest.raises(ValueError): emotion.valid_result(data)
    data={'emotion':'상처','confidence':.5,'scores':{e: .5 if e in ('상처','불안') else 0 for e in emotion.EMOTIONS}}
    assert emotion.valid_result(data)==('상처',.5)


def test_timeout_unavailable_and_mock_fallback(person,wire,monkeypatch):
    state,captured,analyzed=wire
    monkeypatch.setattr(config,'CHAT_EMOTION_TIMEOUT',.025)
    state['delay']=.15
    events=send(enter('forest'),True)
    assert reference(events)['reason']=='timeout' and reference(events)['elapsed_ms']<140
    state['delay']=0;state['http_error']=True
    assert reference(send(enter('forest'),True))['reason']=='unavailable'
    state['http_error']=False
    monkeypatch.setattr(main,'AI_MODE','mock');monkeypatch.setattr(ai,'AI_MODE','mock')
    count=len(analyzed)
    assert reference(send(enter('forest'),True))['reason']=='mock_mode'
    assert len(analyzed)==count


def test_duplicate_retry_and_sdk_failure_metrics_independent(person,wire,monkeypatch):
    state,captured,analyzed=wire;sid=enter('garden');req=uid()
    state['failure']=True
    events=send(sid,True,request=req)
    assert events[-1]['type']=='error' and reference(events)['included'] is True
    first=reference(events)['attempt_id']
    state['failure']=False
    events=send(sid,False,request=req)
    assert events[-1]['type']=='done' and reference(events)['reason']=='disabled'
    assert reference(events)['attempt_id']!=first
    events=send(sid,True,request=req)
    e=reference(events)
    assert e['reason']=='reused_response' and e['included'] is None and e['threshold'] is None
    assert len(captured)==2 and len(analyzed)==1
    with Db() as db:
        rows=list(db.scalars(select(Metric).where(Metric.user_id==person,Metric.kind=='chat_emotion')))
        assert len(rows)==3
        assert all('합성 현재 메시지' not in row.settings for row in rows)
    monkeypatch.setattr(ai,'record',lambda *a,**k: (_ for _ in ()).throw(RuntimeError('metrics')))
    from app import db as db_module
    monkeypatch.setattr(db_module,'Metric',lambda **kwargs: (_ for _ in ()).throw(RuntimeError('metric insert failed')))
    # Record storage failure still allows event and completed response.
    assert send(sid,True)[-1]['type']=='done'


def test_request_snapshot_survives_account_toggle_while_analyzing(person,wire,monkeypatch):
    _,captured,_=wire
    sid=enter('forest')
    original=main.classify_message
    async def change(text,enabled,**kw):
        with Db() as db:
            row=db.get(User,person);row.chat_emotion_reference_enabled=not enabled;db.commit()
        return await original(text,enabled,**kw)
    monkeypatch.setattr(main,'classify_message',change)
    assert reference(send(sid,True))['included'] is True
    assert client.get('/me').json()[FIELD] is False
    assert reference(send(sid,False))['reason']=='disabled'


def test_cancellation_and_overall_timeout_do_not_start_gpt(person,wire,monkeypatch):
    state,captured,_=wire;state['delay']=1
    async def cancel():
        task=asyncio.create_task(emotion.classify_message('합성 입력',True))
        await asyncio.sleep(.01);task.cancel()
        with pytest.raises(asyncio.CancelledError): await task
    asyncio.run(cancel())
    monkeypatch.setattr(main,'CHAT_TIMEOUT_SECONDS',.015)
    events=send(enter('forest'),True)
    assert events[-1]['type']=='error' and not captured
    assert not any(e['type']=='emotion_reference' and e['included'] for e in events)

def test_new_account_login_and_relogin_keep_saved_setting():
    from fastapi.testclient import TestClient
    local = TestClient(main.app, client=('emotion-contract-test', 50100))
    credentials={'username':'emot_'+uid().replace('-',''),'password':'synthetic-password-123','nickname':'합성 검증'}
    assert local.post('/auth/register',json=credentials).status_code==200
    token=local.post('/auth/login',json=credentials).json()['token']
    headers={'Authorization':'Bearer '+token}
    assert local.get('/me',headers=headers).json()[FIELD] is False
    assert local.patch('/me',json={FIELD:True},headers=headers).json()[FIELD] is True
    assert local.post('/auth/logout',headers=headers).status_code==200
    token=local.post('/auth/login',json=credentials).json()['token']
    headers={'Authorization':'Bearer '+token}
    assert local.get('/me',headers=headers).json()[FIELD] is True

def test_identical_synthetic_context_off_on_comparison(person,wire):
    from app.security import current_user
    state,captured,analyzed=wire
    state['response']=result('불안',.82)
    with Db() as db:
        other=User(username=uid(),nickname='독립 합성 비교',password_hash='unused')
        db.add(other);db.commit();other_id=other.id
    for user,enabled in [(person,False),(other_id,True)]:
        main.app.dependency_overrides[current_user]=lambda user=user:user
        sid=enter('forest')
        add_message(sid,'오늘 발표를 준비했어')
        add_message(sid,'어떤 준비를 했는지 들려줘','assistant')
        send(sid,enabled,'실수할까 봐 걱정돼. 지금은 그냥 들어줬으면 좋겠어.')
    assert captured[0]['input']==captured[1]['input']
    assert '[현재 사용자 메시지의 감정 참고]' not in captured[0]['instructions']
    assert emotion.DIRECTIONS['불안'] in captured[1]['instructions']
    assert len(analyzed)==1

@pytest.mark.parametrize('label',emotion.EMOTIONS)
def test_matching_decisions_do_not_force_a_question(person,wire,label):
    state, captured, _=wire
    state['judgment']=label; state['response']=result(label,.25)
    events=send(enter('forest'),True)
    e=reference(events)
    output=''.join(row['text'] for row in events if row['type']=='delta')
    assert e['gpt_emotion']==label and e['mismatch'] is False
    assert e['clarification_required'] is False and output=='합성 답변입니다.'
    assert state['order']==['judge','answer']

@pytest.mark.parametrize('judgment', ['기쁨','슬픔','상처','분노','당황'])
def test_mismatch_appends_exactly_one_confirmation_in_stream_and_saved_reply(person,wire,judgment):
    state,captured,_=wire; state['judgment']=judgment;state['response']=result('불안',.25)
    sid=enter('cafe');events=send(sid,True)
    e=reference(events)
    question=emotion.Reference(True,emotion='불안',scores=state['response']['scores'],gpt_emotion=judgment,judgment_status='completed',emotion_relevant=True,clarification_needed=True).clarification_question()
    text=''.join(row['text'] for row in events if row['type']=='delta')
    assert text=='합성 답변입니다.\n\n'+question and text.count('?')==1
    assert events[-1]['message']['text']==text
    assert e['mismatch'] is True and e['clarification_required'] is True
    assert e['gpt_emotion']==judgment and e['scores']==state['response']['scores']
    assert '별도의 질문을 쓰지 말고' in captured[0]['instructions']
    with Db() as db:
        assert db.get(Message,events[-1]['message']['id']).text==text


def test_urgent_safety_takes_priority_over_mismatch_question(person,wire):
    state,captured,_=wire;state['judgment']='슬픔';state['safety_priority']=True
    events=send(enter('temple'),True)
    assert reference(events)['mismatch'] is True
    assert reference(events)['clarification_required'] is False
    assert reference(events)['safety_priority'] is True
    assert events[-1]['message']['text']=='합성 답변입니다.'
    assert '[공통 안전 대응 원칙]' in captured[0]['instructions']
    assert '긴급한 안전 대응을 감정 확인 때문에 지연하지 않는다' in captured[0]['instructions']

@pytest.mark.parametrize('failure,status',[('judge_failure','unavailable'),('judge_invalid','invalid_result'),('judge_delay','timeout')])
def test_judgment_failure_keeps_all_scores_but_does_not_invent_comparison(person,wire,monkeypatch,failure,status):
    state,captured,_=wire
    state[failure]=.15 if failure=='judge_delay' else True
    monkeypatch.setattr(ai,'CHAT_EMOTION_JUDGMENT_TIMEOUT',.025)
    events=send(enter('ocean'),True)
    e=reference(events)
    assert e['judgment_status']==status and e['gpt_emotion'] is None
    assert e['mismatch'] is None and e['clarification_required'] is False
    assert e['included'] is True and e['scores']==state['response']['scores']
    assert events[-1]['type']=='done' and events[-1]['message']['text']=='합성 답변입니다.'


def test_off_and_mock_have_no_additional_gpt_judgment(person,wire,monkeypatch):
    state,captured,_=wire
    send(enter('forest'),False)
    assert state['judged']==[]
    monkeypatch.setattr(main,'AI_MODE','mock');monkeypatch.setattr(ai,'AI_MODE','mock')
    e=reference(send(enter('forest'),True))
    assert e['reason']=='mock_mode' and e['judgment_status']=='not_run'
    assert state['judged']==[]


def test_cancellation_during_first_gpt_stage_never_starts_final_answer(person,wire,monkeypatch):
    state,captured,_=wire;state['judge_delay']=1
    monkeypatch.setattr(main,'CHAT_TIMEOUT_SECONDS',.035)
    events=send(enter('forest'),True)
    assert events[-1]['type']=='error' and not captured
    assert len(state['judged'])==1


def test_completed_replay_makes_no_extra_judgment_and_retries_use_fresh_one(person,wire):
    state,captured,analyzed=wire;sid=enter('garden');req=uid()
    state['failure']=True
    assert send(sid,True,request=req)[-1]['type']=='error'
    state['failure']=False;state['judgment']='상처'
    assert reference(send(sid,True,request=req))['gpt_emotion']=='상처'
    assert reference(send(sid,True,request=req))['reason']=='reused_response'
    assert len(state['judged'])==2 and len(captured)==2 and len(analyzed)==2


def test_empty_final_reply_is_not_replaced_with_a_confirmation_question(person,wire):
    state,captured,_=wire;state['judgment']='상처';state['answer']=''
    events=send(enter('forest'),True)
    assert events[-1]['type']=='error'
    assert not any(e['type']=='done' for e in events)
    assert not any(e['type']=='delta' for e in events)


def test_model_echo_of_the_server_question_does_not_append_it_twice(person,wire):
    state,captured,_=wire;state['judgment']='상처'
    question=emotion.Reference(True,emotion='불안',scores=state['response']['scores'],gpt_emotion='상처',judgment_status='completed',emotion_relevant=True,clarification_needed=True).clarification_question()
    state['answer']='합성 답변입니다.\n\n'+question
    events=send(enter('forest'),True)
    assert events[-1]['message']['text'].count(question)==1


def test_extremely_large_invalid_numbers_are_rejected_without_overflow():
    data=result();data['scores']['분노']=10**1000
    with pytest.raises(ValueError): emotion.valid_result(data)

@pytest.mark.parametrize('text', ['뭐해?', '배가고프다', '뭐 먹을까?', '오늘 날씨 알려줘', '오늘 발표가 끝났어'])
def test_casual_physical_and_task_messages_have_no_forced_emotion_or_question(person,wire,text):
    state,captured,_=wire
    state['emotion_relevant']=False;state['clarification_needed']=False;state['judgment']=None
    state['response']=result('분노',.85)
    state['answer']='일상적인 합성 답변입니다.'
    events=send(enter('cafe'),True,text)
    e=reference(events)
    assert e['judgment_status']=='completed' and e['gpt_emotion'] is None
    assert e['emotion_relevant'] is False and e['clarification_needed'] is False
    assert e['mismatch'] is None and e['clarification_required'] is False
    assert e['scores']==state['response']['scores'] and e['included'] is True
    assert events[-1]['message']['text']==state['answer']
    assert '감정 확인 질문을 하지 않는다' in captured[0]['instructions']
    assert '감정 판단 대상이 아닌 일상 발화' in captured[0]['instructions']


def test_emotional_mismatch_without_a_need_to_clarify_keeps_natural_response(person,wire):
    state,captured,_=wire;state['judgment']='상처';state['clarification_needed']=False
    events=send(enter('forest'),True,'오늘 속상했어. 그냥 들어줘.')
    e=reference(events)
    assert e['gpt_emotion']=='상처' and e['emotion_relevant'] is True
    assert e['mismatch'] is True and e['clarification_required'] is False
    assert events[-1]['message']['text']=='합성 답변입니다.'
    assert '감정 확인 질문을 하지 말고' in captured[0]['instructions']


@pytest.mark.parametrize('patch', [
    {'judgment_status':'not_run'}, {'emotion_relevant':None}, {'emotion_relevant':False},
    {'clarification_needed':None}, {'clarification_needed':False}, {'safety_priority':True},
    {'gpt_emotion':None}, {'gpt_emotion':'불안'}, {'scores':None},
])
def test_question_requires_all_gates_and_fails_closed_without_confirmed_values(patch):
    from dataclasses import replace
    ref=emotion.Reference(True,emotion='불안',scores=result()['scores'],gpt_emotion='상처',
        judgment_status='completed',emotion_relevant=True,clarification_needed=True)
    assert ref.clarification_required is True
    changed=replace(ref,**patch)
    assert changed.clarification_required is False and changed.clarification_question()==''


@pytest.mark.parametrize('value', [
    {'emotion':None,'emotion_relevant':True,'clarification_needed':False,'safety_priority':False},
    {'emotion':'불안','emotion_relevant':False,'clarification_needed':False,'safety_priority':False},
    {'emotion':None,'emotion_relevant':False,'clarification_needed':True,'safety_priority':False},
    {'emotion':'불안','emotion_relevant':'true','clarification_needed':True,'safety_priority':False},
    {'emotion':'불안','emotion_relevant':True,'clarification_needed':'false','safety_priority':False},
    {'emotion':'불안','safety_priority':False},
])
def test_decision_schema_rejects_inconsistent_or_missing_question_gates(value):
    from pydantic import ValidationError
    with pytest.raises(ValidationError): ai.ChatEmotionDecision.model_validate(value)
