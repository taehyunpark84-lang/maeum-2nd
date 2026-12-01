"""SQLite 이전 스키마에서 새 열을 추가해도 관계/본문을 보존하는 실제 Alembic 검사."""
from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text, inspect
import test_flow
from app import db as database


def test_upgrade_preserves_old_rows_and_foreign_keys_with_safe_defaults(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + (tmp_path/'migration.db').as_posix())
    monkeypatch.setattr(database, 'engine', engine)
    config = Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'))
    config.set_main_option('script_location', str(Path(__file__).resolve().parents[1]/'migrations'))
    config.set_main_option('path_separator', 'os')
    try:
        command.upgrade(config, 'i118_community_feed')
        with engine.begin() as db:
            db.execute(text("PRAGMA foreign_keys=ON"))
            inserts = [
                "INSERT INTO users VALUES ('u','user','nickname','hash','female',1)",
                "INSERT INTO conversations VALUES ('c','u','forest','old summary',4,1.0)",
                "INSERT INTO messages (session_id,request_id,role,text,created) VALUES ('c','r','user','old original',1.0)",
                "INSERT INTO jobs (id,user_id,session_id,request_id,approved_summary,status,stage,plan,error,attempts,lease_until,created,updated) VALUES ('j','u','c','req','story','completed','completed','{}','',1,0,1.0,1.0)",
                "INSERT INTO diaries VALUES ('d','u','j','title','poem','explanation','j.png',1.0)",
                "INSERT INTO shared_posts VALUES ('p','d','u','public','caption','anonymous',1,1.0)",
                "INSERT INTO post_reactions VALUES ('p','u','heart',1.0)",
                "INSERT INTO post_comments VALUES ('comment','p','u','anonymous','hello',1.0)",
                "INSERT INTO discussion_sessions (id,user_id,request_id,topic,bots,state,next_speaker_index,completed_turns,revision,reply_lease_until,created,updated,protocol_version) VALUES ('meeting','u','mr','old topic','[]','active',10,0,11,0,1.0,1.0,2)",
                "INSERT INTO discussion_messages VALUES ('m','meeting','mreq',11,'moderator','old bridge',1,1.0)",
            ]
            for sql in inserts: db.execute(text(sql))
        tables = [table for table in inspect(engine).get_table_names() if table != 'alembic_version']
        columns = {table: [col['name'] for col in inspect(engine).get_columns(table)] for table in tables}
        def snapshot():
            with engine.connect() as db:
                return {table: sorted([tuple(row) for row in db.execute(text(
                    'SELECT '+','.join('"'+column+'"' for column in columns[table])+' FROM "'+table+'"'))], key=repr) for table in tables}
        before = snapshot()
        command.upgrade(config, 'head')
        assert snapshot() == before
        with engine.connect() as db:
            assert db.scalar(text('SELECT history_cleared FROM conversations')) == 0
            assert db.scalar(text('SELECT selected_panel FROM discussion_sessions')) is None
            assert list(db.execute(text('PRAGMA foreign_key_check'))) == []
            assert db.scalar(text('PRAGMA integrity_check')) == 'ok'
        command.check(config)
        # downgrade/upgrade도 기존 본문을 바꾸지 않으며 안전한 기본값으로 복구합니다.
        command.downgrade(config, 'i118_community_feed')
        command.upgrade(config, 'head')
        assert snapshot() == before
    finally:
        engine.dispose()
