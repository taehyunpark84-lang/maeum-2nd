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
