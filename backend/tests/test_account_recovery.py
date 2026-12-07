"""아이디 중복 확인·아이디 찾기·비밀번호 재설정(메일은 가로채서 확인)."""
import re
import pytest
from test_flow import client, ALL_CONSENTS
from app import mailer

sent = []


@pytest.fixture(autouse=True)
def capture_mail(monkeypatch):
    sent.clear()
    monkeypatch.setattr(mailer, 'send', lambda to, subject, body: sent.append((to, subject, body)))


def register(name, email):
    body = {'username': name, 'password': 'test-password-123', 'nickname': name,
            'email': email, 'consents': ALL_CONSENTS}
    assert client.post('/auth/register', json=body).status_code == 200
    return body


def test_username_check_and_email_required():
    assert client.get('/auth/check-username', params={'username': 'fresh_name1'}).json()['available'] is True
    register('taken_name1', 'taken@example.com')
    assert client.get('/auth/check-username', params={'username': 'TAKEN_name1'}).json()['available'] is False
    assert client.get('/auth/check-username', params={'username': 'a!'}).json()['available'] is False
    bad = {'username': 'no_mail_1', 'password': 'test-password-123', 'consents': ALL_CONSENTS, 'email': 'nope'}
    assert client.post('/auth/register', json=bad).status_code == 400


def test_find_id_mails_usernames_without_revealing_on_screen():
    register('findme_a1', 'Find@Example.com')
    result = client.post('/auth/find-id', json={'email': ' find@example.com '}).json()
    assert result == {'sent': True}
    assert sent and sent[-1][0] == 'find@example.com' and 'findme_a1' in sent[-1][2]
    sent.clear()
    assert client.post('/auth/find-id', json={'email': 'nobody@example.com'}).json() == {'sent': True}
    assert sent == []


def test_password_reset_with_code():
    body = register('reset_me_1', 'reset@example.com')
    old = client.post('/auth/login', json=body).json()['token']
    assert client.post('/auth/password-reset/request',
                       json={'username': 'reset_me_1', 'email': 'wrong@example.com'}).json() == {'sent': True}
    assert sent == []
    client.post('/auth/password-reset/request', json={'username': 'reset_me_1', 'email': 'reset@example.com'})
    code = re.search(r'\d{6}', sent[-1][2]).group()
    wrong = '000000' if code != '000000' else '111111'
    confirm = {'username': 'reset_me_1', 'code': wrong, 'new_password': 'brand-new-pass-1'}
    assert client.post('/auth/password-reset/confirm', json=confirm).status_code == 400
    assert client.post('/auth/password-reset/confirm', json={**confirm, 'code': code}).status_code == 200
    assert client.get('/me', headers={'Authorization': 'Bearer ' + old}).status_code == 401
    assert client.post('/auth/login', json={**body, 'password': 'brand-new-pass-1'}).status_code == 200
    assert client.post('/auth/password-reset/confirm', json={**confirm, 'code': code}).status_code == 400
