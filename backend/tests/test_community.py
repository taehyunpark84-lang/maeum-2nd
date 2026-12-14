"""Sharing is opt-in, scoped to the owner, and withdrawal preserves private records."""
from pathlib import Path
from PIL import Image
from sqlalchemy import select
from test_flow import client
from test_shared_history import person, enter, completed_work
from app.main import app
from app.security import current_user
from app.config import DATA
from app.db import Db, User, Diary, Job, PostComment, PostReaction, uid


def switch_user(user):
    app.dependency_overrides[current_user] = lambda: user


def another_user():
    with Db() as db:
        user = User(username=uid(), nickname='다른 회원', password_hash='unused')
        db.add(user)
        db.commit()
        return user.id


def artwork(user):
    sid = enter('forest')
    diary = completed_work(user, sid)
    directory = DATA / 'images'
    directory.mkdir(exist_ok=True)
    Image.new('RGB', (8, 8), 'ivory').save(directory / 'fixture.png')
    return diary


def publish(diary, **extra):
    return client.post('/posts', json={'diary_id': diary, 'title': '공개 제목', 'caption': '승인한 설명', **extra})


def test_opt_in_publication_allowlist_and_private_routes_remain_owned(person):
    diary = artwork(person)
    other = another_user()
    switch_user(other)
    assert all(p['title'] != '아직 비공개' for p in client.get('/feed').json())
    assert publish(diary).status_code == 404
    assert client.get(f'/diaries/{diary}/image').status_code == 404
    switch_user(person)
    result = publish(diary, private_session='must-not-leak', approved_summary='private')
    assert result.status_code == 200
    post = result.json()
    assert post['anonymous'] and post['author_name'] == '익명' and post['mine']
    assert set(post) == {'id', 'title', 'caption', 'poem', 'author_name', 'anonymous', 'created', 'image_url',
                         'reaction_counts', 'my_reaction', 'comment_count', 'mine'}
    assert post['poem'] == ''  # 고르지 않으면 시는 공개되지 않습니다.
    assert publish(diary).status_code == 409
    switch_user(other)
    response = client.get('/feed')
    assert response.headers['cache-control'] == 'private, no-store'
    shared = next(p for p in response.json() if p['id'] == post['id'])
    assert not shared['mine']
    image = client.get(post['image_url'])
    assert image.status_code == 200 and image.headers['cache-control'] == 'private, no-store'
    assert client.get(f'/diaries/{diary}/messages').status_code == 404


def test_reactions_comments_withdrawal_and_republication_preserve_private_artwork(person):
    diary = artwork(person)
    post = publish(diary, anonymous=False).json()
    post_id = post['id']
    assert post['author_name'] == '검증'
    other = another_user()
    switch_user(other)
    path = f'/posts/{post_id}'
    assert client.post(path + '/reaction', json={'reaction': 'heart'}).json()['reaction_counts']['heart'] == 1
    changed = client.post(path + '/reaction', json={'reaction': 'sad'}).json()
    assert changed['reaction_counts'] == {'heart': 0, 'like': 0, 'sad': 1}
    assert client.post(path + '/reaction', json={'reaction': 'sad'}).json()['my_reaction'] is None
    assert client.post(path + '/reaction', json={'reaction': 'like'}).status_code == 200
    assert client.post(path + '/comments', json={'text': 'agree'}).status_code == 200
    assert len(client.get(path + '/comments').json()) == 1
    assert client.delete(path).status_code == 404
    switch_user(person)
    assert client.delete(path).status_code == 200
    assert all(p['id'] != post_id for p in client.get('/feed').json())
    assert client.get(path + '/image').status_code == 404
    assert client.get(path + '/comments').status_code == 404
    assert client.post(path + '/comments', json={'text': 'listen'}).status_code == 404
    assert client.post(path + '/reaction', json={'reaction': 'heart'}).status_code == 404
    with Db() as db:
        original = db.get(Diary, diary)
        assert original is not None and db.get(Job, original.job_id) is not None
        assert not list(db.scalars(select(PostComment).where(PostComment.post_id == post_id)))
        assert not list(db.scalars(select(PostReaction).where(PostReaction.post_id == post_id)))
    assert client.get(f'/diaries/{diary}/image').status_code == 200
    assert publish(diary).json()['id'] != post_id


def test_auth_and_validation_for_all_publication_operations(person):
    diary = artwork(person)
    assert publish(diary, title='   ').status_code == 422
    post = publish(diary).json()
    path = f"/posts/{post['id']}"
    assert client.post(path + '/comments', json={'text': '  '}).status_code == 422
    assert client.post(path + '/comments', json={'text': '일반 텍스트 댓글'}).status_code == 422
    assert client.post(path + '/comments', json={'text': 'boil'}).status_code == 200
    assert client.post(path + '/reaction', json={'reaction': 'unknown'}).status_code == 422
    app.dependency_overrides.clear()
    for method, url, body in [('GET', '/feed', None), ('POST', '/posts', {'diary_id': diary, 'title': '제목'}),
                              ('GET', path+'/image', None), ('GET', path+'/comments', None),
                              ('POST', path+'/comments', {'text':'listen'}), ('POST', path+'/reaction', {'reaction':'heart'}),
                              ('DELETE', path, None)]:
        assert client.request(method, url, json=body).status_code == 401


def test_poem_is_shared_only_when_chosen(person):
    diary = artwork(person)
    with Db() as db:
        poem = db.get(Diary, diary).poem
    # 고르지 않으면 시를 보내도 공개되지 않습니다.
    other = artwork(person)
    hidden = publish(other, include_poem=False, poem='보내도 안 보이는 시')
    assert hidden.status_code == 200 and hidden.json()['poem'] == ''
    # 공유 화면에서 고친 시는 피드에만 쓰이고, 갤러리 원본 시는 그대로입니다.
    result = publish(diary, include_poem=True, poem='  고쳐 쓴 시\n두 번째 줄  ')
    assert result.status_code == 200 and result.json()['poem'] == '고쳐 쓴 시\n두 번째 줄'
    with Db() as db:
        assert db.get(Diary, diary).poem == poem
    shared = next(p for p in client.get('/feed').json() if p['id'] == result.json()['id'])
    assert shared['poem'] == '고쳐 쓴 시\n두 번째 줄'


def test_blank_edited_poem_falls_back_to_original(person):
    diary = artwork(person)
    with Db() as db:
        poem = db.get(Diary, diary).poem
    result = publish(diary, include_poem=True, poem='   ')
    assert result.status_code == 200 and result.json()['poem'] == poem.strip()


def test_sticker_catalog_accepts_all_mobile_ids_and_preserves_legacy_comments(person):
    import re
    catalog = (Path(__file__).resolve().parents[2] / 'mobile/src/config/squirrelStickers.ts').read_text(encoding='utf-8')
    ids = re.findall(r'\{ id: "([a-z_]+)"', catalog)
    assert len(ids) == len(set(ids)) == 22
    diary = artwork(person)
    post = publish(diary).json()
    path = f"/posts/{post['id']}/comments"
    with Db() as db:
        legacy = PostComment(post_id=post['id'], user_id=person,
                             author_name='이전 회원', text='예전에 남긴 글 댓글')
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id
    for sticker in ids:
        response = client.post(path, json={'text': sticker})
        assert response.status_code == 200, (sticker, response.text)
        assert response.json()['text'] == sticker
    response = client.post(path, json={'text': '  heart  '})
    assert response.status_code == 200 and response.json()['text'] == 'heart'
    comments = client.get(path).json()
    assert next(row for row in comments if row['id'] == legacy_id)['text'] == '예전에 남긴 글 댓글'
    assert set(ids).issubset({row['text'] for row in comments})
    for invalid in ['unknown', '글 댓글', '😀', 'listen heart']:
        assert client.post(path, json={'text': invalid}).status_code == 422
    # A newly created member can still see posts published before registration.
    newcomer = another_user()
    switch_user(newcomer)
    assert any(row['id'] == post['id'] for row in client.get('/feed').json())
    assert client.get(path).status_code == 200
