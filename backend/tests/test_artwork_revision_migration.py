from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, MetaData, Table, inspect, text
import test_flow
from app import db as database


def test_existing_jobs_and_private_records_survive_revision_migration(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + (tmp_path/'revision.db').as_posix())
    monkeypatch.setattr(database, 'engine', engine)
    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root/'alembic.ini'))
    cfg.set_main_option('script_location', str(root/'migrations'))
    cfg.set_main_option('path_separator', 'os')
    command.upgrade(cfg, 'k120_chat_emotion_reference')
    jobs = Table('jobs', MetaData(), autoload_with=engine)
    original = dict(id='j', user_id='u', session_id='s', request_id='r', approved_summary='old approval',
        source_through=2, source_after=0, source_end=2, gender_snapshot='male', status='completed',
        stage='completed', plan='old plan', error='', attempts=1, lease_until=0, created=1, updated=1)
    with engine.begin() as c:
        c.execute(text("INSERT INTO users VALUES ('u','olduser','nickname','hash','male',0,0)"))
        c.execute(text("INSERT INTO conversations (id,user_id,place_id,summary,summary_through,created) VALUES ('s','u','forest','old memory',0,1)"))
        c.execute(jobs.insert().values(**original))
    command.upgrade(cfg, 'head')
    command.check(cfg)
    with engine.connect() as c:
        current = c.execute(text('SELECT * FROM jobs')).mappings().one()
        assert all(current[k] == v for k, v in original.items())
        assert current['replaces_diary_id'] is None
        assert current['revision_instruction'] == ''
        assert c.execute(text('SELECT summary FROM conversations')).scalar() == 'old memory'
        assert c.execute(text('PRAGMA integrity_check')).scalar() == 'ok'
        assert c.execute(text('PRAGMA foreign_key_check')).all() == []
    assert 'ix_jobs_replaces_diary_id' in {i['name'] for i in inspect(engine).get_indexes('jobs')}
    engine.dispose()
