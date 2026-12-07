"""명시적으로 확인한 삭제만 처리합니다. 계정·마음회의·다른 사용자의 기록은 보존합니다."""
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update, delete
from .db import (Db, User, Conversation, Message, MessageEmotion, UserMemory, ArtPreview, Job,
                 ActiveJob, Diary, SharedPost, PostReaction, PostComment)
from .security import current_user
from .shared_history import acquire_turn, release_turn
from .config import DATA
from .thumbnails import thumbnail_path
from . import emotion_log

router = APIRouter(tags=['private-data'])
UserId = Annotated[str, Depends(current_user)]


def lock_account(db, user):
    # 다른 접수/삭제와 동일한 순서로 잠급니다. 네트워크 호출 중에는 유지하지 않습니다.
    db.execute(update(User).where(User.id == user).values(nickname=User.nickname))


def deletion_turn(user):
    owner = acquire_turn(user, 150)
    if owner is None:
        raise HTTPException(409, '대화나 작품 확인이 진행 중입니다. 완료 후 삭제해 주세요.')
    return owner


@router.delete('/chat-history')
def clear_chat_history(user: UserId, session_id: str | None = None, clear_emotions: bool = False):
    """clear_emotions=True면 감정 리포트 기록(emotion_log)도 함께 지웁니다. 기본은 남김."""
    owner = deletion_turn(user)
    try:
        with Db() as db:
            lock_account(db, user)
            current = db.get(Conversation, session_id) if session_id else None
            if session_id and (not current or current.user_id != user):
                raise HTTPException(404, '기록을 찾을 수 없습니다.')
            if current and current.history_cleared:
                fresh = db.scalar(select(Conversation).where(Conversation.user_id == user,
                    Conversation.history_cleared.is_(False)).order_by(Conversation.created.desc()).limit(1))
                if fresh:
                    return {'ok': True, 'session': {'id': fresh.id, 'place_id': fresh.place_id, 'created': fresh.created}}
            if (db.get(ActiveJob, user) or db.scalar(select(Job.id).where(
                    Job.user_id == user, Job.status.in_(('queued', 'running'))).limit(1))):
                raise HTTPException(409, '그림 작업이 진행 중입니다. 완료 후 대화를 삭제해 주세요.')
            sessions = select(Conversation.id).where(Conversation.user_id == user)
            # 감정 기록은 메시지를 참조하므로 먼저 지웁니다.
            db.execute(delete(MessageEmotion).where(MessageEmotion.session_id.in_(sessions)))
            db.execute(delete(Message).where(Message.session_id.in_(sessions)))
            db.execute(delete(UserMemory).where(UserMemory.user_id == user))
            if clear_emotions:
                emotion_log.clear(db, user)
            db.execute(delete(ArtPreview).where(ArtPreview.user_id == user))
            # FK의 출처 세션/완성 작품은 보존하되, 후속 AI가 참고할 과거 입력을 지웁니다.
            # 빈 승인 내용은 과거 작품의 채팅 재전달도 막는 삭제 표식입니다.
            db.execute(update(Job).where(Job.user_id == user).values(
                approved_summary='', revision_instruction='', plan='', source_through=None, source_after=None, source_end=None))
            # 삭제 전에 전송되었다가 늦게 도착한 채팅/생성 요청을 다시 살리지 않습니다.
            db.execute(update(Conversation).where(Conversation.user_id == user).values(
                history_cleared=True, summary='', summary_through=0))
            fresh = Conversation(user_id=user, place_id=current.place_id if current else 'forest')
            db.add(fresh)
            db.flush()
            result = {'id': fresh.id, 'place_id': fresh.place_id, 'created': fresh.created}
            db.commit()
        return {'ok': True, 'session': result}
    finally:
        release_turn(user, owner)



def remove_artwork_rows(db, work, user):
    job_id, image_file = work.job_id, work.image_file
    posts = select(SharedPost.id).where(SharedPost.diary_id == work.id)
    db.execute(delete(PostComment).where(PostComment.post_id.in_(posts)))
    db.execute(delete(PostReaction).where(PostReaction.post_id.in_(posts)))
    db.execute(delete(SharedPost).where(SharedPost.diary_id == work.id))
    sessions = select(Conversation.id).where(Conversation.user_id == user)
    db.execute(delete(Message).where(Message.session_id.in_(sessions), Message.request_id == job_id,
        Message.role == 'assistant'))
    # 이미 누적 요약에 들어간 작품 설명도 남지 않도록, 남아 있는 원문에서 다시 요약합니다.
    db.execute(delete(UserMemory).where(UserMemory.user_id == user))
    db.execute(delete(Diary).where(Diary.id == work.id))
    db.execute(update(Job).where(Job.id == job_id, Job.user_id == user).values(
        status='deleted', stage='deleted', approved_summary='', revision_instruction='', plan='',
        source_through=None, source_after=None, source_end=None))
    file_referenced = db.scalar(select(Diary.id).where(Diary.image_file == image_file).limit(1)) is not None
    return None if file_referenced else image_file


def cleanup_artwork_file(image_file):
    if not image_file:
        return
    # DB 실패 때 원본 파일부터 없어지지 않게 커밋 뒤에 처리합니다.
    # 파일 제거 실패 시에도 인증 조회는 이미 404이며 다른 작품은 건드리지 않습니다.
    path = DATA/'images'/image_file
    if path.parent == DATA/'images' and path.name == image_file:
        try:
            if path.is_file():
                thumbnail_path(path, DATA/'thumbnails').unlink(missing_ok=True)
            path.unlink(missing_ok=True)
        except OSError as error:
            print('artwork cleanup:', type(error).__name__, flush=True)

@router.delete('/diaries/{diary_id}')
def delete_artwork(diary_id: str, user: UserId):
    owner = deletion_turn(user)
    try:
        with Db() as db:
            lock_account(db, user)
            work = db.scalar(select(Diary).where(Diary.id == diary_id, Diary.user_id == user).with_for_update())
            if work is None:
                raise HTTPException(404, '기록을 찾을 수 없습니다.')
            job_id = work.job_id
            if db.scalar(select(ActiveJob.user_id).where(ActiveJob.job_id == job_id).limit(1)):
                raise HTTPException(409, '이 작품의 작업이 아직 진행 중입니다. 완료 후 삭제해 주세요.')
            if db.scalar(select(Job.id).where(Job.user_id == user, Job.replaces_diary_id == diary_id,
                    Job.status.in_(('queued', 'running'))).limit(1)):
                raise HTTPException(409, '수정 그림을 만드는 중입니다. 완료 후 삭제해 주세요.')
            cleanup_file = remove_artwork_rows(db, work, user)
            db.commit()
        cleanup_artwork_file(cleanup_file)
        return {'ok': True}
    finally:
        release_turn(user, owner)
