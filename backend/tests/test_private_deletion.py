"""실제 외래 키/트랜잭션을 사용하되 모든 기록과 이미지는 임시 테스트 저장소에 한정합니다."""
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select, event, text
from test_flow import client
from test_shared_history import person, enter, add_message, completed_work
from app.db import (Db, engine, User, Conversation, Message, UserMemory, ArtPreview,
                    Job, ActiveJob, Diary, SharedPost, PostReaction, PostComment, uid)
from app import ai, main
from app.config import DATA
from app.shared_history import acquire_turn, release_turn


def image_work(user, sid):
    diary_id = completed_work(user, sid)
    with Db() as db:
        work = db.get(Diary, diary_id)
        work.image_file = work.job_id + '.png'
        job = db.get(Job, work.job_id)
        job.plan = ai.ArtPlan(title='old-title', poem='old-poem', interpretation='old-explanation', image_prompt='old-prompt').model_dump_json()
        job.source_after = 0
        job.source_end = job.source_through = 100
        db.commit()
        path = DATA/'images'/work.image_file
    path.parent.mkdir(exist_ok=True)
    from PIL import Image
    Image.new('RGB', (8, 12), 'green').save(path)
    return diary_id, path


def share(diary):
    response = client.post('/posts', json={'diary_id': diary, 'title': 'shared', 'caption': '', 'anonymous': True})
    assert response.status_code == 200, response.text
    post = response.json()
    assert client.post(f"/posts/{post['id']}/reaction", json={'reaction': 'heart'}).status_code == 200
    assert client.post(f"/posts/{post['id']}/comments", json={'text': 'comment'}).status_code == 200
    return post


def test_clear_forgets_all_space_context_without_deleting_art_account_or_council(person, monkeypatch):
    forest, ocean = enter('forest'), enter('ocean')
    add_message(forest, '삭제할 원문')
    add_message(ocean, '다른 공간의 원문')
    diary, path = image_work(person, forest)
    post = share(diary)
    assert client.post(f'/sessions/{forest}/artworks/deliver').status_code == 200
    with Db() as db:
        db.add(UserMemory(user_id=person, summary='과거 기억', summary_through=10))
        db.add(ArtPreview(id=uid(), user_id=person, session_id=forest, source_through=10, story='과거 미리보기'))
        db.commit()
    council = client.post('/discussions/prepare', json={'topic': '보존할 안건', 'request_id': uid(), 'protocol_version': 2}).json()
    response = client.delete(f'/chat-history?session_id={forest}')
    assert response.status_code == 200, response.text
    fresh = response.json()['session']['id']
    assert fresh != forest
    assert client.get(f'/sessions/{fresh}/messages').json() == []
    assert client.post(f'/sessions/{fresh}/artworks/deliver').json() == {'waiting': False}
    assert client.get(f'/sessions/{fresh}/messages').json() == []
    assert client.get('/diaries').json()[0]['id'] == diary
    assert client.get(f'/discussions/{council["id"]}').json()['topic'] == '보존할 안건'
    assert client.get('/me').json()['id'] == person
    assert client.get(post['image_url']).status_code == 200 and path.is_file()
    assert client.get(f'/diaries/{diary}/messages').json() == {'available': False, 'messages': []}
    with Db() as db:
        assert db.get(UserMemory, person) is None
        assert db.scalar(select(ArtPreview).where(ArtPreview.user_id == person)) is None
        jobs = list(db.scalars(select(Job).where(Job.user_id == person)))
        assert all(not row.plan and not row.approved_summary for row in jobs)
        assert db.get(Conversation, forest).history_cleared
    # 삭제 전 세션/미리보기/실패 요청을 늦게 재전송해도 원문을 다시 저장하지 않습니다.
    assert client.post(f'/sessions/{forest}/chat', json={'request_id': uid(), 'text': '늦은 원문'}).status_code == 409
    assert client.post('/jobs', json={'session_id': forest, 'request_id': uid(), 'approved_summary': '늦은 요약'}).status_code == 409
    assert client.post(f'/sessions/{forest}/preview').status_code == 409
    assert client.post(f'/sessions/{fresh}/preview').status_code == 422
    histories = []
    async def stream(user, place, history, **kwargs):
        histories.extend(history)
        yield '새 답변'
    monkeypatch.setattr(ai, 'stream_chat', stream)
    assert client.post(f'/sessions/{fresh}/chat', json={'request_id': uid(), 'text': '새 이야기'}).status_code == 200
    assert all('과거' not in row['content'] and '삭제할' not in row['content'] for row in histories)
    # 응답 유실 후 같은 삭제 요청을 재전송해도 새로 시작한 대화까지 다시 지우지 않습니다.
    assert client.delete(f'/chat-history?session_id={forest}').json()['session']['id'] == fresh
    assert len(client.get(f'/sessions/{fresh}/messages').json()) == 2


def test_clear_rejects_active_chat_or_job_without_partial_deletion(person):
    sid = enter('forest')
    add_message(sid, '보존할 내용')
    owner = acquire_turn(person, 30)
    try:
        assert client.delete(f'/chat-history?session_id={sid}').status_code == 409
    finally:
        release_turn(person, owner)
    job = client.post('/jobs', json={'session_id': sid, 'request_id': uid(), 'approved_summary': '진행 중'}).json()
    try:
        assert client.delete(f'/chat-history?session_id={sid}').status_code == 409
        assert client.get(f'/sessions/{sid}/messages').json()[0]['text'] == '보존할 내용'
    finally:
        with Db() as db:
            db.get(Job, job['id']).status = 'failed'
            db.delete(db.get(ActiveJob, person))
            db.commit()


def test_artwork_delete_removes_feed_interactions_and_chat_but_not_other_art(person):
    sid = enter('forest')
    add_message(sid, '남아야 하는 대화')
    diary, path = image_work(person, sid)
    other, other_path = image_work(person, sid)
    with Db() as db:
        original_request = db.get(Diary, diary).job_id
    add_message(sid, '요청 ID가 같아도 사용자 원문은 보존', request=original_request)
    post = share(diary)
    client.post(f'/sessions/{sid}/artworks/deliver')
    thumbnail = client.get(f'/diaries/{diary}/thumbnail')
    assert thumbnail.status_code == 200
    assert client.delete(f'/diaries/{diary}').status_code == 200
    rows = client.get(f'/sessions/{sid}/messages').json()
    assert any(row['text'] == '남아야 하는 대화' for row in rows)
    assert any(row['text'] == '요청 ID가 같아도 사용자 원문은 보존' for row in rows)
    assert not any(row.get('artwork', {}).get('id') == diary for row in rows if row.get('artwork'))
    assert [item['id'] for item in client.get('/diaries').json()] == [other]
    assert not path.exists() and other_path.exists()
    assert client.get(post['image_url']).status_code == 404
    assert client.get(f'/diaries/{diary}/image').status_code == 404
    client.post(f'/sessions/{sid}/artworks/deliver')
    assert len(client.get(f'/sessions/{sid}/messages').json()) == len(rows)
    with Db() as db:
        assert db.scalar(select(SharedPost).where(SharedPost.id == post['id'])) is None
        assert db.scalar(select(PostReaction).where(PostReaction.post_id == post['id'])) is None
        assert db.scalar(select(PostComment).where(PostComment.post_id == post['id'])) is None


def test_failed_database_delete_rolls_back_all_relations_and_keeps_image(person):
    sid = enter('forest')
    diary, path = image_work(person, sid)
    post = share(diary)
    client.post(f'/sessions/{sid}/artworks/deliver')
    def fail(connection, cursor, statement, parameters, context, many):
        if statement.startswith('DELETE FROM diaries'):
            raise RuntimeError('synthetic storage failure')
    event.listen(engine, 'before_cursor_execute', fail)
    try:
        with pytest.raises(RuntimeError):
            client.delete(f'/diaries/{diary}')
    finally:
        event.remove(engine, 'before_cursor_execute', fail)
    assert path.is_file()
    assert client.get(post['image_url']).status_code == 200
    assert any(row.get('artwork', {}).get('id') == diary for row in client.get(f'/sessions/{sid}/messages').json() if row.get('artwork'))
    with Db() as db:
        assert db.get(Diary, diary) is not None
        assert db.scalar(select(PostReaction).where(PostReaction.post_id == post['id'])) is not None
        assert db.scalar(select(PostComment).where(PostComment.post_id == post['id'])) is not None


def test_clear_cannot_finish_during_inflight_preview(person, monkeypatch):
    sid = enter('forest')
    add_message(sid, '진행 중 미리보기')
    started, finish = threading.Event(), threading.Event()
    async def slow(*args, **kwargs):
        started.set()
        while not finish.is_set():
            await asyncio.sleep(.01)
        return ('확인할 이야기', 1, 0, 1)
    monkeypatch.setattr(main, 'prepare_session_story', slow)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, f'/sessions/{sid}/preview')
        try:
            assert started.wait(5)
            assert client.delete(f'/chat-history?session_id={sid}').status_code == 409
        finally:
            finish.set()
        assert pending.result().status_code == 200
    assert client.delete(f'/chat-history?session_id={sid}').status_code == 200


def test_other_users_records_and_foreign_key_sources_are_never_deleted(person):
    sid = enter('forest')
    add_message(sid, '내 기록')
    with Db() as db:
        other = User(id=uid(), username=uid(), nickname='other', password_hash='unused')
        db.add(other)
        db.flush()
        room = Conversation(id=uid(), user_id=other.id, place_id='ocean')
        db.add(room)
        db.flush()
        row = Message(session_id=room.id, request_id=uid(), role='user', text='다른 사용자 원문')
        db.add(row)
        db.add(UserMemory(user_id=other.id, summary='다른 사용자 기억', summary_through=0))
        db.commit()
        other_id, room_id, message_id = other.id, room.id, row.id
    diary, path = image_work(other_id, room_id)
    assert client.delete(f'/diaries/{diary}').status_code == 404
    assert client.delete(f'/chat-history?session_id={room_id}').status_code == 404
    assert client.delete(f'/chat-history?session_id={sid}').status_code == 200
    with Db() as db:
        assert db.get(Message, message_id).text == '다른 사용자 원문'
        assert db.get(UserMemory, other_id).summary == '다른 사용자 기억'
        assert db.get(Conversation, room_id).history_cleared is False
        assert db.get(Diary, diary) is not None and path.is_file()
        assert list(db.execute(text('PRAGMA foreign_key_check'))) == []


def test_clear_rolls_back_originals_memory_and_sources_if_any_write_fails(person):
    sid = enter('forest')
    message_id = add_message(sid, '삭제 실패 시 보존할 원문')
    diary, path = image_work(person, sid)
    with Db() as db:
        db.add(UserMemory(user_id=person, summary='보존할 기억', summary_through=message_id))
        db.commit()
    def fail(connection, cursor, statement, parameters, context, many):
        if statement.startswith('UPDATE jobs SET'):
            raise RuntimeError('synthetic clear failure')
    event.listen(engine, 'before_cursor_execute', fail)
    try:
        with pytest.raises(RuntimeError):
            client.delete(f'/chat-history?session_id={sid}')
    finally:
        event.remove(engine, 'before_cursor_execute', fail)
    with Db() as db:
        assert db.get(Message, message_id).text == '삭제 실패 시 보존할 원문'
        assert db.get(UserMemory, person).summary == '보존할 기억'
        assert db.get(Conversation, sid).history_cleared is False
        assert db.get(Job, db.get(Diary, diary).job_id).approved_summary
    assert path.is_file()


def test_publish_racing_artwork_delete_leaves_no_dangling_public_relations(person):
    sid = enter('forest')
    diary, _ = image_work(person, sid)
    def publish():
        return client.post('/posts', json={'diary_id': diary, 'title': 'race', 'caption': '', 'anonymous': True})
    with ThreadPoolExecutor(max_workers=2) as pool:
        deletion = pool.submit(client.delete, f'/diaries/{diary}')
        posting = pool.submit(publish)
        assert deletion.result().status_code == 200
        assert posting.result().status_code in (200, 404)
    with Db() as db:
        assert db.get(Diary, diary) is None
        assert db.scalar(select(SharedPost).where(SharedPost.diary_id == diary)) is None


def test_artwork_with_an_active_job_reference_is_protected_from_deletion(person):
    sid = enter('forest')
    diary, path = image_work(person, sid)
    with Db() as db:
        job_id = db.get(Diary, diary).job_id
        db.add(ActiveJob(user_id=person, job_id=job_id))
        db.commit()
    try:
        assert client.delete(f'/diaries/{diary}').status_code == 409
        with Db() as db:
            assert db.get(Diary, diary) is not None
            assert db.get(ActiveJob, person).job_id == job_id
        assert path.is_file()
    finally:
        # 합성 테스트 레코드만 정리합니다. conftest의 .env 차단과 test_flow의 임시 DB를 사용합니다.
        with Db() as db:
            db.delete(db.get(ActiveJob, person))
            db.commit()
