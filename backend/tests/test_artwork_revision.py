"""Synthetic artwork replacement, including failure/ownership/SDK boundaries."""
import asyncio
from types import SimpleNamespace
import base64
import io
from PIL import Image
import pytest
from sqlalchemy import select
from test_flow import client
from test_shared_history import person, enter, completed_work, add_message
from test_private_deletion import image_work, share
from app.art_edits import IMAGE_EDIT_VERSION
from app.config import DATA
from app import ai, worker
from app.db import Db, Diary, Job, ActiveJob, UserMemory, SharedPost, User, Conversation, uid


def revise(diary, request=None, story='파란 옷, 오른쪽 고양이 한 마리, 회색 하늘'):
    return client.post(f'/diaries/{diary}/revise', json={
        'request_id': request or uid(), 'edit_instruction': story})


def png_bytes():
    buffer = io.BytesIO()
    Image.new('RGB', (8, 12), 'blue').save(buffer, format='PNG')
    return buffer.getvalue()


def mocks(monkeypatch, *, fail=False):
    edits = []
    async def forbidden(*_, **kwargs):
        raise AssertionError('revision must not plan a new artwork or generate from text')
    async def edit(user, original, instruction):
        edits.append((original, instruction))
        if fail:
            raise RuntimeError('synthetic failure')
        return png_bytes()
    async def describe(*_):
        return '새 작품 설명'
    monkeypatch.setattr(worker, 'plan_art', forbidden)
    monkeypatch.setattr(worker, 'draw', forbidden)
    monkeypatch.setattr(worker, 'edit_image', edit)
    monkeypatch.setattr(worker, 'describe_art', describe)
    return edits


def run_job(job):
    claim = worker.claim_job()
    assert claim and claim[0] == job['id']
    asyncio.run(worker.process(*claim))


def test_original_summary_ownership_and_idempotent_success(person, monkeypatch):
    sid = enter('forest')
    add_message(sid, '원본과 무관한 나중 대화')
    original, path = image_work(person, sid)
    other = completed_work(person, sid)
    post = share(original)
    client.post(f'/sessions/{sid}/artworks/deliver')
    with Db() as db:
        db.add(UserMemory(user_id=person, summary='원래 작품의 기억', summary_through=0))
        db.commit()
    edit = client.get(f'/diaries/{original}/edit').json()
    assert edit['approved_summary'] == '검증'
    assert client.get(f'/diaries/{uid()}/edit').status_code == 404
    key = uid()
    job = revise(original, key).json()
    assert revise(original, key).json()['id'] == job['id']
    assert revise(original, key, story='같은 요청 키에 다른 수정').status_code == 409
    assert revise(other, key).status_code == 409
    assert client.post('/jobs', json={'request_id': key, 'session_id': sid, 'approved_summary': 'normal'}).status_code == 409
    assert client.delete(f'/diaries/{original}').status_code == 409
    flags = mocks(monkeypatch)
    assert path.exists() and client.get(post['image_url']).status_code == 200
    original_bytes = path.read_bytes()
    run_job(job)
    assert flags == [(original_bytes, '파란 옷, 오른쪽 고양이 한 마리, 회색 하늘')]
    assert not path.exists()
    assert client.get(post['image_url']).status_code == 404
    works = client.get('/diaries').json()
    replacement = next(w for w in works if w['job_id'] == job['id'])
    assert replacement['id'] != original and all(w['id'] != original for w in works)
    assert any(w['id'] == other for w in works)
    # A lost response can be retried even after the old diary was removed.
    assert revise(original, key).json()['id'] == job['id']
    assert client.get(f"/diaries/{replacement['id']}/edit").json()['approved_summary'] == '검증'
    assert replacement['title'] == edit['title'] and replacement['poem'] == '보존할 시'
    with Db() as db:
        assert db.get(UserMemory, person) is None
        assert db.scalar(select(SharedPost).where(SharedPost.diary_id == replacement['id'])) is None
        assert db.get(ActiveJob, person) is None
    client.post(f'/sessions/{sid}/artworks/deliver')
    rows = client.get(f'/sessions/{sid}/messages').json()
    assert all(not m['artwork'] or m['artwork']['id'] != original for m in rows)
    assert any(m['artwork'] and m['artwork']['id'] == replacement['id'] for m in rows)
    assert any(m['text'] == '원본과 무관한 나중 대화' for m in rows)
    assert client.delete(f'/chat-history?session_id={sid}').status_code == 200
    with Db() as db:
        assert db.get(Job, job['id']).revision_instruction == ''


def test_failed_revision_keeps_original_and_retries_same_job(person, monkeypatch):
    sid = enter('ocean')
    original, path = image_work(person, sid)
    post = share(original)
    job = revise(original).json()
    mocks(monkeypatch, fail=True)
    run_job(job)
    assert path.exists() and client.get(post['image_url']).status_code == 200
    with Db() as db:
        assert db.get(Job, job['id']).status == 'failed'
        assert db.get(Diary, original) is not None
    retry = client.post(f"/jobs/{job['id']}/retry")
    assert retry.status_code == 202
    flags = mocks(monkeypatch)
    run_job(job)
    assert len(flags) == 1  # retry edits the same original image, never a fresh scene
    assert not path.exists()


def test_final_transaction_failure_rolls_back_old_artwork_and_post(person, monkeypatch):
    sid = enter('forest')
    original, path = image_work(person, sid)
    post = share(original)
    job = revise(original).json()
    mocks(monkeypatch)
    remove = worker.remove_artwork_rows
    def fail_after_delete(*args):
        remove(*args)
        raise RuntimeError('synthetic transaction failure')
    monkeypatch.setattr(worker, 'remove_artwork_rows', fail_after_delete)
    run_job(job)
    assert path.exists() and client.get(post['image_url']).status_code == 200
    with Db() as db:
        assert db.get(Diary, original) is not None
        assert db.get(Job, job['id']).status == 'failed'
        assert db.scalar(select(Diary).where(Diary.job_id == job['id'])) is None


def test_deleted_approval_cannot_be_recreated_or_retried(person):
    sid = enter('forest')
    original = completed_work(person, sid)
    with Db() as db:
        db.get(Job, db.get(Diary, original).job_id).approved_summary = ''
        db.commit()
    assert client.get(f'/diaries/{original}/edit').status_code == 409
    assert revise(original).status_code == 409
    assert revise(original, story='   ').status_code == 422


def test_other_accounts_original_cannot_be_read_or_revised(person):
    with Db() as db:
        other = User(username=uid(), nickname='other', password_hash='unused')
        db.add(other)
        db.flush()
        session = Conversation(user_id=other.id, place_id='forest')
        db.add(session)
        db.commit()
    original = completed_work(other.id, session.id)
    assert client.get(f'/diaries/{original}/edit').status_code == 404
    assert revise(original).status_code == 404


@pytest.mark.parametrize('instruction', ['머리카락만 더 짧게', '색감만 더 밝게', '흑백으로 바꿔줘', '인물만 더 크게'])
def test_exact_original_and_change_request_reach_edit_sdk(person, monkeypatch, instruction):
    captured = {}
    original = png_bytes()
    async def edit(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(original).decode())], usage=None)
    async def forbidden(**kwargs):
        raise AssertionError('text-only generation is forbidden for image edits')
    monkeypatch.setattr(ai, 'AI_MODE', 'openai')
    monkeypatch.setattr(ai, 'client', lambda: SimpleNamespace(images=SimpleNamespace(edit=edit, generate=forbidden)))
    assert asyncio.run(ai.edit_image(person, original, instruction)) == original
    assert captured['image'] == ('original.png', original, 'image/png')
    assert instruction in captured['prompt']
    assert 'Preserve every unrequested element' in captured['prompt']
    assert 'gender presentation' in captured['prompt']
    assert 'input_fidelity' not in captured
    assert captured['size'] == 'auto' and captured['output_format'] == 'png'


@pytest.mark.parametrize('data', [None, [], [SimpleNamespace(b64_json='')], [SimpleNamespace(b64_json='bm90LXBpbmc=')]])
def test_bad_edit_output_never_falls_back_to_new_generation(person, monkeypatch, data):
    async def edit(**kwargs):
        return SimpleNamespace(data=data, usage=None)
    async def forbidden(**kwargs):
        raise AssertionError('must preserve original instead of generating a substitute')
    monkeypatch.setattr(ai, 'AI_MODE', 'openai')
    monkeypatch.setattr(ai, 'client', lambda: SimpleNamespace(images=SimpleNamespace(edit=edit, generate=forbidden)))
    with pytest.raises((RuntimeError, ValueError, OSError)):
        asyncio.run(ai.edit_image(person, png_bytes(), '머리만 짧게'))


def test_old_revision_plan_and_cached_new_scene_are_not_reused(person, monkeypatch):
    sid = enter('forest')
    original, path = image_work(person, sid)
    job = revise(original).json()
    original_bytes = path.read_bytes()
    stale = DATA/'images'/f"{job['id']}.png"
    stale.write_bytes(b'old text-generated image')
    with Db() as db:
        row = db.get(Job, job['id'])
        row.approved_summary = row.revision_instruction  # simulate a pre-fix queued job
        row.revision_instruction = ''
        row.plan = ai.ArtPlan(title='wrong person', poem='wrong poem', interpretation='', image_prompt='new scene').model_dump_json()
        db.commit()
    edits = mocks(monkeypatch)
    run_job(job)
    assert len(edits) == 1 and edits[0][0] == original_bytes
    with Db() as db:
        work = db.scalar(select(Diary).where(Diary.job_id == job['id']))
        row = db.get(Job, job['id'])
        assert IMAGE_EDIT_VERSION in work.image_file
        assert work.title == '작품' and work.poem == '보존할 시'
        assert row.approved_summary == '검증'
        assert row.revision_instruction.startswith('파란 옷')
    assert not stale.exists()


def test_missing_source_is_rejected_and_request_is_separate_from_story(person):
    sid = enter('forest')
    original, path = image_work(person, sid)
    instruction = '가' * 6000
    key = uid()
    response = client.post(f'/diaries/{original}/revise', json={'request_id': key, 'approved_summary': instruction})
    assert response.status_code == 202  # older mobile request name remains accepted
    with Db() as db:
        row = db.get(Job, response.json()['id'])
        assert row.approved_summary == '검증' and row.revision_instruction == instruction
        row.status = 'failed'
        db.query(ActiveJob).filter(ActiveJob.job_id == row.id).delete()
        db.commit()
    path.unlink()
    assert client.post(f"/jobs/{response.json()['id']}/retry").status_code == 409
    assert revise(original).status_code == 409


def test_retry_after_description_failure_reuses_edited_png(person, monkeypatch):
    sid = enter('forest')
    original, path = image_work(person, sid)
    job = revise(original).json()
    edits = mocks(monkeypatch)
    async def failed_description(*_):
        raise RuntimeError('synthetic description failure')
    monkeypatch.setattr(worker, 'describe_art', failed_description)
    run_job(job)
    assert path.exists() and len(edits) == 1
    assert client.post(f"/jobs/{job['id']}/retry").status_code == 202
    async def description(*_):
        return '편집된 그림의 설명'
    monkeypatch.setattr(worker, 'describe_art', description)
    run_job(job)
    assert len(edits) == 1 and not path.exists()


def test_repeated_revision_uses_the_latest_selected_image(person, monkeypatch):
    sid = enter('forest')
    original, _ = image_work(person, sid)
    job = revise(original, story='머리만 짧게').json()
    mocks(monkeypatch)
    run_job(job)
    with Db() as db:
        revised = db.scalar(select(Diary).where(Diary.job_id == job['id']))
        latest = (DATA/'images'/revised.image_file).read_bytes()
    next_job = revise(revised.id, story='흑백으로').json()
    edits = mocks(monkeypatch)
    run_job(next_job)
    assert edits == [(latest, '흑백으로')]
    with Db() as db:
        assert db.get(Diary, revised.id) is None
        assert db.get(Job, next_job['id']).approved_summary == '검증'


def test_ordinary_generation_still_uses_generate_and_never_edit(person, monkeypatch):
    captured = {}
    async def generate(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(data=[SimpleNamespace(b64_json=base64.b64encode(png_bytes()).decode())], usage=None)
    async def forbidden(**kwargs):
        raise AssertionError('ordinary generation must not enter image editing mode')
    monkeypatch.setattr(ai, 'AI_MODE', 'openai')
    monkeypatch.setattr(ai, 'client', lambda: SimpleNamespace(images=SimpleNamespace(edit=forbidden, generate=generate)))
    asyncio.run(ai.draw(person, '새 작품의 자유로운 연출'))
    assert captured['prompt'] == '새 작품의 자유로운 연출'
    assert 'image' not in captured and captured['size'] == '1024x1536'
