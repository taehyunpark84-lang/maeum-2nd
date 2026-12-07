from pathlib import Path
import os
import subprocess
import sys
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text, inspect
import test_flow
from app import db as database


def test_existing_accounts_default_off_and_preserve_original_rows(tmp_path, monkeypatch):
    engine=create_engine('sqlite:///'+(tmp_path/'upgrade.db').as_posix())
    monkeypatch.setattr(database,'engine',engine)
    cfg=Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    cfg.set_main_option('script_location',str(Path(__file__).resolve().parents[1]/'migrations'))
    cfg.set_main_option('path_separator','os')
    command.upgrade(cfg,'j119_private_actions_panel')
    with engine.begin() as c:
        c.execute(text("INSERT INTO users VALUES ('u','olduser','old nickname','hash','female',1)"))
        c.execute(text("INSERT INTO conversations (id,user_id,place_id,summary,summary_through,created) VALUES ('s','u','forest','old memory',0,1)"))
        c.execute(text("INSERT INTO messages (session_id,request_id,role,text,created) VALUES ('s','old-request','user','original private text',1)"))
    command.upgrade(cfg,'head');command.check(cfg)
    with engine.connect() as c:
        assert c.execute(text('select chat_emotion_reference_enabled from users')).scalar()==0
        assert c.execute(text('select text from messages')).scalar()=='original private text'
        assert c.execute(text('select summary from conversations')).scalar()=='old memory'
        assert not c.execute(text('pragma foreign_key_check')).fetchall()
        assert c.execute(text('pragma integrity_check')).scalar()=='ok'
    assert next(c for c in inspect(engine).get_columns('users') if c['name']=='chat_emotion_reference_enabled')['nullable'] is False
    command.downgrade(cfg,'j119_private_actions_panel');command.upgrade(cfg,'head')
    command.check(cfg);engine.dispose()

@pytest.mark.parametrize('name', ['CHAT_EMOTION_TIMEOUT', 'CHAT_EMOTION_JUDGMENT_TIMEOUT'])
@pytest.mark.parametrize('value', ['0','-1','nan','inf','garbage'])
def test_invalid_chat_settings_fail_startup_without_reading_real_env(tmp_path,name,value):
    source=Path(__file__).resolve().parents[1]/'app/config.py'
    target=tmp_path/'config.py';target.write_text(source.read_text(encoding='utf-8'),encoding='utf-8')
    env={**os.environ,'PYTHON_DOTENV_DISABLED':'1','OPENAI_API_KEY':'','DATA_DIR':str(tmp_path/'data'),name:value}
    p=subprocess.run([sys.executable,'-c','import config'],cwd=tmp_path,env=env,capture_output=True,timeout=15)
    assert p.returncode != 0


def test_old_threshold_is_ignored_and_does_not_prevent_startup(tmp_path):
    source=Path(__file__).resolve().parents[1]/'app/config.py'
    (tmp_path/'config.py').write_text(source.read_text(encoding='utf-8'),encoding='utf-8')
    env={**os.environ,'PYTHON_DOTENV_DISABLED':'1','DATA_DIR':str(tmp_path/'data'),'CHAT_EMOTION_MIN_CONFIDENCE':'nan'}
    p=subprocess.run([sys.executable,'-c','import config; assert not hasattr(config, "CHAT_EMOTION_MIN_CONFIDENCE")'],cwd=tmp_path,env=env,capture_output=True,timeout=15)
    assert p.returncode==0
