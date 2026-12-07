"""테스트가 로컬 실서비스 .env/키/DB를 읽지 못하게 합니다."""
import os

os.environ['PYTHON_DOTENV_DISABLED'] = '1'
os.environ['EMOTION_ART_HINT'] = '0'

import pytest


def pytest_configure(config):
    config.addinivalue_line('markers', 'real_consent: 동의 검사를 실제로 실행하는 테스트')


@pytest.fixture(autouse=True)
def _skip_consent_check(request, monkeypatch):
    """기존 테스트는 DB에 바로 만든 회원으로 채팅하므로 동의 검사를 건너뜁니다.
    동의 검사 자체는 @pytest.mark.real_consent 테스트에서 확인합니다.
    (app 모듈은 각 테스트 파일이 DB 환경변수를 정한 뒤 불러오도록 여기서 직접 import 하지 않습니다.)"""
    if 'real_consent' not in request.keywords:
        monkeypatch.setattr('app.consents.require', lambda db, user: None)


@pytest.fixture(autouse=True)
def _independent_rate_windows():
    # Each test gets its own rate window; real limit behavior remains active within a test.
    from app.db import Db, RateBucket
    from sqlalchemy import delete
    with Db() as db:
        db.execute(delete(RateBucket))
        db.commit()
