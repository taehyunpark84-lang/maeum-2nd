"""70% 기반 ZIP 채팅 정책의 스트리밍/재시도/동의/확정 기록 회귀. 외부 호출 없음."""
import asyncio
import json
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from test_shared_history import person, enter
from test_flow import client
from app import main, emotion_chat_ai
from app.db import Db, MessageEmotion, EmotionLog, UserChatLock, uid


@pytest.fixture
def wire(monkeypatch):
    state = {'score': .8, 'gpt': ['슬픔'], 'calls': [], 'hints': [], 'fail': False, 'missing': False}
    async def model(texts):
        state['calls'].append('model')
        if state['missing']:
            return None
        score = state['score']
        return {'emotion':'슬픔', 'confidence':score, 'top2':'불안',
                'scores':{'슬픔':score, '불안':1-score}, 'parts':[], 'pieces':[]}
    async def judge(user, history):
        state['calls'].append('gpt')
        assert all('scores' not in item for item in history)
        return state['gpt']
    async def stream(user, place, history, *, emotion_hint=''):
        state['calls'].append('answer')
        state['hints'].append(emotion_hint)
        if state['fail']:
            raise RuntimeError('synthetic failure')
        yield '합성 답변입니다.'
    monkeypatch.setattr(main, 'EMOTION_CHAT', True)
    monkeypatch.setattr(main, 'classify_chat', model)
    monkeypatch.setattr(emotion_chat_ai, 'classify_chat_emotion', judge)
    monkeypatch.setattr(main.ai, 'stream_chat', stream)
    return state


def send(sid, **patch):
    payload={'request_id':uid(), 'text':'마음이 가라앉았어', **patch}
    response=client.post(f'/sessions/{sid}/chat', json=payload)
    assert response.status_code==200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


@pytest.mark.parametrize('score,expected',[(.69,'uncertain'),(.7,'agreed'),(.9,'agreed')])
def test_threshold_and_independent_judgment_order(person, wire, score, expected):
    wire['score']=score
    events=send(enter('forest'))
    assert events[0]['type']=='emotion' and events[0]['emotion']['status']==expected
    assert events[-1]['type']=='done'
    assert wire['calls']==(['model','gpt','answer'] if score>=.7 else ['model','answer'])
    assert bool(wire['hints'][0]) is (score>=.7)


@pytest.mark.parametrize('enabled',[False,True])
def test_old_app_toggle_does_not_disable_zip_policy(person, wire, enabled):
    events=send(enter('forest'),chat_emotion_reference_enabled=enabled)
    assert events[0]['emotion']['status']=='agreed'
    assert wire['calls']==['model','gpt','answer']


def test_completed_replay_does_not_repeat_judgment_or_answer(person, wire):
    sid=enter('forest');request=uid()
    first=send(sid,request_id=request)
    calls=wire['calls'].copy()
    second=send(sid,request_id=request)
    assert wire['calls']==calls
    assert second[-1]['message']['id']==first[-1]['message']['id']


def test_mismatch_question_frequency_and_user_confirmation(person, wire, monkeypatch):
    sid=enter('forest');wire['gpt']=['기쁨']
    first=send(sid)
    assert first[0]['emotion']['status']=='asked'
    assert first[0]['emotion']['options']==['슬픔','기쁨']
    assert '슬프고 가라앉는 마음' in wire['hints'][-1]
    async def interpret(*args):
        return 'yes',['슬픔']
    monkeypatch.setattr(emotion_chat_ai,'interpret_emotion_answer',interpret)
    second=send(sid,text='슬픈 마음이야')
    assert second[0]['emotion']['status']=='answer'
    assert second[0]['emotion']['final']=='슬픔'
    third=send(sid,text='조금 쉬고 있어')
    assert third[0]['emotion']['status']=='disagree'
    with Db() as db:
        row=db.get(MessageEmotion,first[0]['emotion']['message_id'])
        assert row.status=='user_confirmed' and row.final_emotion=='슬픔'
        assert db.scalar(select(EmotionLog).where(EmotionLog.user_id==person)).emotions=='슬픔'


def test_gpt_abstention_can_ask_under_zip_policy(person, wire):
    wire['gpt']=[]
    assert send(enter('forest'),text='뭐해?')[0]['emotion']['status']=='asked'


def test_gpt_second_rank_agreement_confirms_both_under_zip_policy(person, wire):
    wire['gpt']=['불안']
    assert send(enter('forest'))[0]['emotion']['finals']==['슬픔','불안']


def test_unavailable_model_keeps_chat_and_releases_lock(person, wire):
    wire['missing']=True
    events=send(enter('forest'))
    assert events[0]['emotion']['status']=='no_model'
    assert wire['calls']==['model','answer'] and wire['hints']==['']
    with Db() as db:
        assert db.get(UserChatLock,person) is None


def test_retry_after_answer_failure_reuses_saved_judgment(person, wire):
    sid=enter('forest');request=uid();wire['fail']=True
    assert send(sid,request_id=request)[-1]['type']=='error'
    wire['fail']=False
    assert send(sid,request_id=request)[-1]['type']=='done'
    assert wire['calls']==['model','gpt','answer','answer']


@pytest.mark.real_consent
def test_missing_consent_blocks_before_analysis(person, wire):
    response=client.post(f'/sessions/{enter("forest")}/chat',json={'request_id':uid(),'text':'안녕'})
    assert response.status_code==403 and wire['calls']==[]


def test_independent_gpt_receives_only_history(monkeypatch):
    captured={}
    async def parse(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status='completed',usage=None,
            output_parsed=emotion_chat_ai.ChatEmotion(main='슬픔',second='없음'))
    monkeypatch.setattr(emotion_chat_ai,'AI_MODE','openai')
    monkeypatch.setattr(emotion_chat_ai,'client',lambda:SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    answer=asyncio.run(emotion_chat_ai.classify_chat_emotion('synthetic',[{'role':'user','content':'혼자 남아 허전해'}]))
    assert answer==['슬픔']
    assert '혼자 남아 허전해' in json.dumps(captured['input'],ensure_ascii=False)
    assert '0.8' not in str(captured['input']) and 'scores' not in str(captured['input'])
