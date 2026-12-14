"""Cloud upgrade gate cannot bypass auth, modify data, or buffer chat streams."""
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from app.client_version import MinimumAppVersionMiddleware


def client(minimum='1.1.0'):
    app = FastAPI()
    app.add_middleware(MinimumAppVersionMiddleware, minimum_version=minimum)
    @app.get('/health')
    def health(): return {'status': 'ok'}
    @app.post('/auth/login')
    def login(): raise HTTPException(401, '로그인이 필요합니다.')
    @app.get('/stream')
    async def stream():
        async def chunks():
            yield 'first\n'
            yield 'second\n'
        return StreamingResponse(chunks())
    return TestClient(app)


@pytest.mark.parametrize('version', [None, '', '1.0.0', '1.0.999', 'garbage', '1.1', '01.1.0', '1.1.0-preview'])
def test_old_missing_and_invalid_versions_are_blocked_before_login(version):
    headers = {'X-Maeum-App-Version': version} if version is not None else {}
    response = client().post('/auth/login', json={}, headers=headers)
    assert response.status_code == 426
    assert response.json()['code'] == 'app_update_required'
    assert response.json()['minimum_app_version'] == '1.1.0'
    assert response.headers['cache-control'] == 'no-store'


@pytest.mark.parametrize('version', ['1.1.0', '1.1.1', '1.10.0', '2.0.0'])
def test_supported_version_still_requires_authentication(version):
    response = client().post('/auth/login', headers={'X-Maeum-App-Version': version})
    assert response.status_code == 401


def test_local_default_and_health_remain_available_without_app_version():
    assert client().get('/health').status_code == 200
    assert client('').post('/auth/login').status_code == 401


def test_supported_stream_keeps_all_chunks():
    response = client().get('/stream', headers={'X-Maeum-App-Version': '1.1.0'})
    assert response.status_code == 200
    assert response.text == 'first\nsecond\n'


def test_invalid_minimum_fails_closed_at_startup():
    with pytest.raises(ValueError, match='MIN_APP_VERSION'):
        MinimumAppVersionMiddleware(FastAPI(), 'invalid')
