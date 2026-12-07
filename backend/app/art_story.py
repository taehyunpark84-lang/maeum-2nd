"""채팅의 공통 기억과 별도로, 이번 작품에 담을 최근 이야기를 준비합니다."""
from sqlalchemy import select, func
from .db import Db, Job, Diary, Message, UserMemory
from .shared_history import message_query, places_by_session
from .art_text import clean_art_story
from . import ai


def recent_items(rows, origins, max_chars=24000):
    selected = []
    size = 0
    for row in rows:  # DB에서 최신순으로 가져온 기록
        if selected and size + len(row.text) > max_chars:
            break
        selected.append(row)
        size += len(row.text)
    return [{'role':row.role, 'content':clean_art_story(row.text), 'place_id':origins[row.session_id]}
            for row in reversed(selected)]


async def prepare_story(user, include_source=False):
    with Db() as db:
        completed = select(Job).join(Diary, Diary.job_id == Job.id).where(
            Job.user_id == user, Diary.user_id == user, Job.status == 'completed', Job.approved_summary != '')
        last = db.scalar(completed.order_by(Job.created.desc(), Job.id.desc()).limit(1))
        # 오래된 실패 작업을 나중에 재시도해도 체크포인트가 뒤로 가지 않습니다.
        through = db.scalar(select(func.max(Job.source_through)).join(Diary, Diary.job_id == Job.id).where(
            Job.user_id == user, Diary.user_id == user, Job.status == 'completed')) or 0
        # 생성 작품의 설명/시는 새 대화 소재로 다시 투입하지 않습니다.
        query = message_query(user).where(~Message.request_id.in_(select(Job.id).where(Job.user_id == user)))
        source_end = db.scalar(query.with_only_columns(func.max(Message.id))) or 0
        latest_user = db.scalar(query.where(Message.role == 'user', Message.id <= source_end).order_by(Message.id.desc()).limit(1))
        snapshot = latest_user.id if latest_user else through
        previous_story = clean_art_story(last.approved_summary) if last else ''
        # 소비 체크포인트와 열람 범위를 분리합니다. 재해석 작품은 원래 범위를 재사용합니다.
        previous_range = (last.source_after, last.source_end) if last else (None, None)
        first_new = db.scalar(query.where(Message.role == 'user', Message.id > through, Message.id <= source_end)
            .order_by(Message.id).limit(1))
        source_range = (first_new.id - 1, source_end) if first_new else previous_range
        def result(story, bounds):
            return (story, snapshot, *bounds) if include_source else (story, snapshot)
        new_rows = list(db.scalars(query.where(Message.id > through, Message.id <= snapshot)
            .order_by(Message.id.desc()).limit(60)))
        if not any(row.role == 'user' for row in new_rows):
            return result(previous_story, previous_range)
        background = list(db.scalars(query.where(Message.id <= through).order_by(Message.id.desc()).limit(12)))
        origins = places_by_session(db, user)
        memory = db.get(UserMemory, user)
        reference = clean_art_story(memory.summary) if memory else ''
    decision = await ai.select_art_story(user, recent_items(new_rows, origins),
        recent_items(background, origins, 8000), reference, previous_story)
    if not decision.has_new_material and previous_story:
        return result(previous_story, previous_range)
    return result(clean_art_story(decision.story), source_range)


# ---- 방문 단위 그림 범위 ------------------------------------------------------
# 방에 들어올 때마다 새 대화 세션(Conversation)이 만들어집니다. 그림은 지금 세션(=이번 방문)에서
# 나눈 대화로만 그립니다. 방을 나가거나 앱이 꺼진 뒤 다시 들어오면 새 세션이라 이전 대화는 쓰지 않습니다.
ART_MIN_USER_MESSAGES = 3   # 이보다 적으면 앱이 "조금 더 이야기한 뒤 그려 보세요"를 한 번 안내합니다.
ART_MAX_MESSAGES = 60       # 이야기를 고를 때 보는 최근 메시지 수(사용자+챗봇)


def _visit_query(user, session_id):
    """이번 세션의 메시지. 작품 설명/시 메시지는 소재에서 뺍니다."""
    return message_query(user).where(Message.session_id == session_id,
        ~Message.request_id.in_(select(Job.id).where(Job.user_id == user)))


def session_checkpoint(db, user, session_id):
    """이번 세션에서 이미 그림으로 접수한 마지막 메시지 번호. 실패한 그림은 범위를 소비하지 않습니다."""
    return db.scalar(select(func.max(Job.source_end)).where(Job.user_id == user, Job.session_id == session_id,
        Job.status != 'failed', Job.replaces_diary_id.is_(None), Job.source_end.is_not(None))) or 0


def new_user_messages(db, user, session_id):
    """아직 그림으로 남기지 않은 이번 세션의 사용자 채팅 수."""
    after = session_checkpoint(db, user, session_id)
    return db.scalar(_visit_query(user, session_id).where(Message.role == 'user', Message.id > after)
        .with_only_columns(func.count(Message.id))) or 0


async def prepare_session_story(user, session_id):
    """(story, source_through, source_after, source_end). 새 사용자 채팅이 없으면 story는 ''."""
    with Db() as db:
        after = session_checkpoint(db, user, session_id)
        query = _visit_query(user, session_id)
        source_end = db.scalar(query.with_only_columns(func.max(Message.id))) or 0
        first_new = db.scalar(query.where(Message.role == 'user', Message.id > after).order_by(Message.id).limit(1))
        if first_new is None:
            return '', after, None, None
        latest_user = db.scalar(query.where(Message.role == 'user').order_by(Message.id.desc()).limit(1))
        rows = list(db.scalars(query.where(Message.id > after, Message.id <= source_end)
            .order_by(Message.id.desc()).limit(ART_MAX_MESSAGES)))
        origins = places_by_session(db, user)
    items = recent_items(rows, origins)
    # 이전 방문 대화와 누적 기억은 넣지 않습니다(이번 방문 이야기만).
    decision = await ai.select_art_story(user, items, [], '', '')
    story = clean_art_story(decision.story)
    if not story:  # 짧은 대화라도 사용자가 그리기를 원하면 사용자가 한 말로 그립니다.
        story = clean_art_story('\n'.join(item['content'] for item in items if item['role'] == 'user')[-1400:])
    return story, latest_user.id, first_new.id - 1, source_end
