"""내 정보 수정(닉네임·비밀번호)과 상담 추천 API."""
import time
import pytest
from test_flow import client, account, ALL_CONSENTS
from app.main import app
from app.security import current_user
from app.db import Db, User, Conversation, Message, MessageEmotion, uid
from app import emotion_log


def test_nickname_change_and_username_in_profile():
    headers = account('profile_a')
    me = client.get('/me', headers=headers).json()
    assert me['username'] == 'profile_a'
    saved = client.patch('/me', json={'nickname': '  새이름 '}, headers=headers).json()
    assert saved['nickname'] == '새이름'
    assert client.patch('/me', json={'nickname': '   '}, headers=headers).status_code == 400
    assert client.patch('/me', json={'nickname': 'x' * 41}, headers=headers).status_code == 422


def test_password_change_keeps_this_device_and_logs_out_others():
    body = {'username': 'profile_b', 'password': 'test-password-123', 'nickname': 'b', 'consents': ALL_CONSENTS,
            'email': 'b@example.com'}
    assert client.post('/auth/register', json=body).status_code == 200
    this = {'Authorization': 'Bearer ' + client.post('/auth/login', json=body).json()['token']}
    other = {'Authorization': 'Bearer ' + client.post('/auth/login', json=body).json()['token']}
    wrong = client.post('/me/password', json={'current_password': 'nope', 'new_password': 'another-pass-456'}, headers=this)
    assert wrong.status_code == 400
    ok = client.post('/me/password', json={'current_password': 'test-password-123', 'new_password': 'another-pass-456'}, headers=this)
    assert ok.status_code == 200
    assert client.get('/me', headers=this).status_code == 200
    assert client.get('/me', headers=other).status_code == 401
    assert client.post('/auth/login', json=body).status_code == 401
    assert client.post('/auth/login', json={**body, 'password': 'another-pass-456'}).status_code == 200


def test_counseling_suggestion_reads_confirmed_chat_emotions():
    headers = account('profile_c')
    user = client.get('/me', headers=headers).json()['id']
    assert client.get('/wellbeing/counseling-suggestion', headers=headers).json()['suggest'] is False
    client.post('/me/consents', json={'consents': {'counseling_alert': True}}, headers=headers)
    now = time.time()
    with Db() as db:
        for day in range(14):
            room = Conversation(user_id=user, place_id='forest', created=now - day * 86400)
            db.add(room)
            db.flush()
            msg = Message(session_id=room.id, request_id=f'req-{day:04d}', role='user', text='힘들어', created=now - day * 86400)
            db.add(msg)
            db.flush()
            row = MessageEmotion(message_id=msg.id, session_id=room.id, model_scores='{}', status='agreed',
                                 final_emotion='슬픔', ask_options='[]', created=msg.created, updated=msg.created)
            db.add(row)
            db.flush()
            emotion_log.sync_message(db, row)
        db.commit()
    result = client.get('/wellbeing/counseling-suggestion', headers=headers).json()
    assert result['suggest'] is True and result['streak_days'] == 14
    assert client.get('/wellbeing/counseling-suggestion').status_code == 401


def test_signup_requires_consents_and_records_them():
    base = {'username': 'consent_a', 'password': 'test-password-123', 'nickname': 'c', 'email': 'c@example.com'}
    assert client.post('/auth/register', json=base).status_code == 400
    partial = {**base, 'consents': {**ALL_CONSENTS, 'sensitive': False}}
    assert client.post('/auth/register', json=partial).status_code == 400
    assert client.post('/auth/register', json={**base, 'consents': ALL_CONSENTS}).status_code == 200
    headers = {'Authorization': 'Bearer ' + client.post('/auth/login', json=base).json()['token']}
    me = client.get('/me', headers=headers).json()
    assert me['consent_required'] is False and me['consents']['counseling_alert'] is False
    on = client.post('/me/consents', json={'consents': {'counseling_alert': True}}, headers=headers).json()
    assert on['consents']['counseling_alert'] is True
    assert client.post('/me/consents', json={'consents': {'privacy': False}}, headers=headers).status_code == 400


def test_counseling_alert_is_off_without_optional_consent():
    headers = account('consent_b')
    result = client.get('/wellbeing/counseling-suggestion', headers=headers).json()
    assert result['suggest'] is False and result['consent'] is False


def test_emotion_report_uses_confirmed_emotions_only():
    headers = account('report_a')
    user = client.get('/me', headers=headers).json()['id']
    now = time.time()
    with Db() as db:
        room = Conversation(user_id=user, place_id='forest', created=now)
        db.add(room)
        db.flush()
        for i, (status, final) in enumerate([('agreed', '불안'), ('uncertain', None), ('disagree', '분노'),
                                             ('user_confirmed', '기쁨')]):
            msg = Message(session_id=room.id, request_id=f'rep-{i:04d}', role='user', text='t', created=now + i)
            db.add(msg)
            db.flush()
            row = MessageEmotion(message_id=msg.id, session_id=room.id, model_scores='{}', status=status,
                                 final_emotion=final, ask_options='[]', created=now, updated=now)
            db.add(row)
            db.flush()
            emotion_log.sync_message(db, row)
        db.commit()
    report = client.get('/reports/emotions', headers=headers).json()
    today = [d for d in report['days']][-1]
    assert today['first'] == ['불안'] and today['last'] == ['기쁨'] and today['changed'] is True
    assert report['month_counts']['분노'] == 0
    assert client.get('/reports/emotions?month=2026-13', headers=headers).status_code == 422

    # 대화를 지워도 감정 리포트는 남습니다.
    assert client.delete('/chat-history', headers=headers).status_code == 200
    kept = client.get('/reports/emotions', headers=headers).json()
    assert kept['days'][-1]['first'] == ['불안'] and kept['total'] == 2
    # 감정 기록 지우기는 리포트만 비웁니다.
    assert client.delete('/reports/emotions', headers=headers).status_code == 200
    assert client.get('/reports/emotions', headers=headers).json()['total'] == 0

    # 대화 삭제 때 '감정 리포트 기록도 함께 지우기'를 고르면 함께 지워집니다.
    with Db() as db:
        room = Conversation(user_id=user, place_id='forest', created=time.time())
        db.add(room)
        db.flush()
        msg = Message(session_id=room.id, request_id='rep-9999', role='user', text='t', created=time.time())
        db.add(msg)
        db.flush()
        row = MessageEmotion(message_id=msg.id, session_id=room.id, model_scores='{}', status='agreed',
                             final_emotion='슬픔', ask_options='[]', created=now, updated=now)
        db.add(row)
        db.flush()
        emotion_log.sync_message(db, row)
        db.commit()
    assert client.get('/reports/emotions', headers=headers).json()['total'] == 1
    assert client.delete('/chat-history?clear_emotions=true', headers=headers).status_code == 200
    assert client.get('/reports/emotions', headers=headers).json()['total'] == 0


@pytest.mark.real_consent
def test_chat_and_report_need_required_consent():
    with Db() as db:
        user = User(username=uid(), nickname='동의 없음', password_hash='unused')
        db.add(user)
        db.commit()
    app.dependency_overrides[current_user] = lambda: user.id
    try:
        sid = client.post('/sessions', json={'place_id': 'forest'}).json()['id']
        chat = client.post(f'/sessions/{sid}/chat', json={'request_id': 'consent-chat-01', 'text': '안녕'})
        assert chat.status_code == 403
        assert client.get('/reports/emotions').status_code == 403
        assert client.get('/me').json()['consent_required'] is True
    finally:
        app.dependency_overrides.clear()


def test_emotion_log_follows_status_changes():
    headers = account('report_b')
    user = client.get('/me', headers=headers).json()['id']
    now = time.time()
    with Db() as db:
        room = Conversation(user_id=user, place_id='forest', created=now)
        db.add(room)
        db.flush()
        msg = Message(session_id=room.id, request_id='log-0001', role='user', text='t', created=now)
        db.add(msg)
        db.flush()
        row = MessageEmotion(message_id=msg.id, session_id=room.id, model_scores='{}', status='asked',
                             final_emotion=None, ask_options='["불안"]', created=now, updated=now)
        db.add(row)
        db.flush()
        emotion_log.sync_message(db, row)          # 묻는 중: 기록 안 함
        db.commit()
    assert client.get('/reports/emotions', headers=headers).json()['total'] == 0
    with Db() as db:
        row = db.get(MessageEmotion, msg.id)
        row.status, row.final_emotion = 'user_confirmed', '불안'
        emotion_log.sync_message(db, row)          # 사용자가 맞다고 함: 기록
        db.commit()
    assert client.get('/reports/emotions', headers=headers).json()['month_counts']['불안'] == 1
