"""실행: python -m app.worker

DB가 지속성 작업 큐 역할을 합니다. Redis 없이 로컬 실행 가능하며 API와 프로세스가 분리됩니다.
조건부 UPDATE로 작업을 가져오고 lease로 재시작을 복구합니다. 운영에서는 DB/파일 저장소를 공유하세요.
외부 API 호출의 exactly-once는 보장할 수 없습니다. 응답 직후 장애 시 중복 과금 가능성이 있습니다.
"""
import asyncio
from .ai_errors import public_ai_error
import time
from sqlalchemy import select, update, delete, or_, and_
from .db import Db, Job, ActiveJob, Diary, Conversation, Message, MessageEmotion, uid
from .config import DATA
from .tuning import JOB_LEASE_SECONDS, MAX_JOB_ATTEMPTS
from .ai import plan_art, draw, edit_image, describe_art, ArtPlan
from .art_edits import IMAGE_EDIT_VERSION
from .emotion_rules import CONFIRMED, dominant
from .data_actions import lock_account, remove_artwork_rows, cleanup_artwork_file
from .shared_history import acquire_turn, release_turn
from . import emotion_log

# 각 슬롯은 기획부터 최종 저장까지 한 작업만 맡습니다. 대기 작업을 미리 claim하지 않습니다.
MAX_CONCURRENT_JOBS = 8

def claim_job():
    now = time.time()
    eligible = or_(Job.status == 'queued', and_(Job.status == 'running', Job.lease_until < now))
    with Db() as db:
        candidate = db.scalar(select(Job.id).where(eligible).order_by(Job.created).limit(1))
        if not candidate:
            return None
        owner = uid()
        claimed = db.execute(update(Job).where(Job.id==candidate, eligible).values(
            status='running', lease_owner=owner, lease_until=now+JOB_LEASE_SECONDS,
            attempts=Job.attempts+1, updated=now))
        db.commit()
        return (candidate, owner) if claimed.rowcount else None

def patch_job(job_id, owner, **fields):
    with Db() as db:
        result = db.execute(update(Job).where(Job.id==job_id, Job.lease_owner==owner,
            Job.status=='running').values(**fields, updated=time.time()))
        db.commit()
        if not result.rowcount:
            raise RuntimeError('작업 소유권이 변경되었습니다.')

async def heartbeat(job_id, owner):
    while True:
        await asyncio.sleep(30)
        patch_job(job_id, owner, lease_until=time.time()+JOB_LEASE_SECONDS)

async def generate(job_id, owner):
    with Db() as db:
        job = db.get(Job, job_id)
    if not job or job.status != 'running' or job.lease_owner != owner:
        raise RuntimeError('작업 소유권이 변경되었습니다.')
    if job.attempts > MAX_JOB_ATTEMPTS:
        raise RuntimeError('자동 복구 횟수 초과')
    original_path = None
    if job.replaces_diary_id:
        with Db() as db:
            original = db.get(Diary, job.replaces_diary_id)
            if not original or original.user_id != job.user_id:
                raise RuntimeError('수정할 원본 작품을 찾을 수 없습니다.')
            source = db.get(Job, original.job_id)
            if not source or source.user_id != job.user_id or not source.approved_summary:
                raise RuntimeError('원본 작품의 승인 내용을 찾을 수 없습니다.')
        original_path = DATA/'images'/original.image_file
        if original_path.resolve().parent != (DATA/'images').resolve() or not original_path.is_file():
            raise RuntimeError('원본 이미지가 없어 수정할 수 없습니다.')
        # Existing queued revisions stored their request in approved_summary.
        instruction = job.revision_instruction or job.approved_summary
        plan = ArtPlan(title=original.title, poem=original.poem, interpretation='',
            image_prompt=instruction, image_edit_version=IMAGE_EDIT_VERSION)
        patch_job(job_id, owner, stage='writing', plan=plan.model_dump_json(),
            approved_summary=source.approved_summary, revision_instruction=instruction)
    elif job.plan:
        plan = ArtPlan.model_validate_json(job.plan)
    else:
        patch_job(job_id, owner, stage='writing')
        plan = await plan_art(job.user_id, job.approved_summary, job.gender_snapshot, confirmed_emotion(job))
        patch_job(job_id, owner, plan=plan.model_dump_json())
    patch_job(job_id, owner, stage='drawing')
    image_dir = DATA/'images'
    image_dir.mkdir(exist_ok=True)
    # A separate cache name prevents old text-only regeneration files from being reused.
    target = image_dir/(f'{job_id}-{IMAGE_EDIT_VERSION}.png' if job.replaces_diary_id else f'{job_id}.png')
    if not target.exists():
        content = (await edit_image(job.user_id, original_path.read_bytes(), plan.image_prompt)
                   if original_path else await draw(job.user_id, plan.image_prompt))
        temporary = image_dir/f'{job_id}.{owner}.tmp'
        try:
            temporary.write_bytes(content)
            with Db() as db:
                # 파일 교체가 끝날 때까지 행 잠금을 유지해 이전 소유자의 덮어쓰기를 막습니다.
                result = db.execute(update(Job).where(Job.id==job_id, Job.lease_owner==owner,
                    Job.status=='running').values(updated=time.time()))
                if not result.rowcount:
                    raise RuntimeError('작업 소유권이 변경되었습니다.')
                temporary.replace(target)
                db.commit()
        finally:
            temporary.unlink(missing_ok=True)
    patch_job(job_id, owner, stage='explaining')
    with Db() as db:
        place = db.get(Conversation, job.session_id).place_id
    explanation = await describe_art(job.user_id, place, plan, target.read_bytes())
    patch_job(job_id, owner, stage='saving')
    art_emotion = None if job.replaces_diary_id else confirmed_emotion(job)
    turn = None
    cleanup_file = None
    try:
        if job.replaces_diary_id:
            # Wait for an active chat before forgetting the old artwork/memory.
            while turn is None:
                turn = acquire_turn(job.user_id, 150)
                if turn is None:
                    await asyncio.sleep(.25)
        with Db() as db:
            if job.replaces_diary_id:
                lock_account(db, job.user_id)
            result = db.execute(update(Job).where(Job.id==job_id, Job.lease_owner==owner,
                Job.status=='running').values(status='completed', stage='completed', updated=time.time()))
            if not result.rowcount:
                raise RuntimeError('작업 소유권이 변경되었습니다.')
            if not db.scalar(select(Diary).where(Diary.job_id==job_id)):
                if job.replaces_diary_id:
                    original = db.get(Diary, job.replaces_diary_id)
                    if not original or original.user_id != job.user_id:
                        raise RuntimeError('수정할 원본 작품을 찾을 수 없습니다.')
                    cleanup_file = remove_artwork_rows(db, original, job.user_id)
                diary = Diary(user_id=job.user_id, job_id=job_id, title=plan.title, poem=plan.poem,
                    interpretation=explanation, image_file=target.name)
                db.add(diary)
                if not job.replaces_diary_id and art_emotion:
                    db.flush()
                    # 대화를 지워도 남도록 그림의 중심 감정을 리포트 기록부에 남깁니다(수정본은 같은 이야기라 제외).
                    emotion_log.record_art(db, job.user_id, diary.id, diary.created or time.time(), art_emotion)
            db.execute(delete(ActiveJob).where(ActiveJob.job_id==job_id))
            db.commit()
        cleanup_artwork_file(cleanup_file)
        if job.replaces_diary_id:
            legacy_file = f'{job_id}.png'
            with Db() as db:
                referenced = db.scalar(select(Diary.id).where(Diary.image_file == legacy_file).limit(1))
            if not referenced:
                cleanup_artwork_file(legacy_file)
    finally:
        if turn:
            release_turn(job.user_id, turn)


def confirmed_emotion(job):
    """이 작품의 대화 범위(source_after < id <= source_end)에서 채팅 중 확정된 감정 중 가장 많은 것.
    범위가 없는 예전 작업이나 확정 감정이 없으면 None -> 기존 방식(이야기 재분류 + GPT 일치)으로 그립니다."""
    if job.source_after is None or job.source_end is None:
        return None
    try:
        with Db() as db:
            rows = db.scalars(select(MessageEmotion.final_emotion)
                .join(Message, Message.id == MessageEmotion.message_id)
                .join(Conversation, Conversation.id == Message.session_id)
                .where(Conversation.user_id == job.user_id, MessageEmotion.status.in_(CONFIRMED),
                       MessageEmotion.message_id > job.source_after, MessageEmotion.message_id <= job.source_end)
                .order_by(MessageEmotion.message_id))
            return dominant(list(rows))
    except Exception as exc:  # 감정 기록 문제로 그림 생성이 막히면 안 됩니다.
        print('confirmed_emotion:', type(exc).__name__, flush=True)
        return None


async def process(job_id, owner):
    work = asyncio.create_task(generate(job_id, owner))
    beat = asyncio.create_task(heartbeat(job_id, owner))
    try:
        done, _ = await asyncio.wait((work, beat), return_when=asyncio.FIRST_COMPLETED)
        # heartbeat 실패도 즉시 감지해 소유권을 잃은 외부 호출을 중단합니다.
        for task in done:
            if task.cancelled():
                raise RuntimeError('작업 내부 처리가 중단되었습니다.')
            task.result()
    except Exception as exc:
        # 실패 상태를 공개하기 전에 외부 호출을 끝내야 같은 요청의 재시도와 겹치지 않습니다.
        work.cancel()
        beat.cancel()
        await asyncio.gather(work, beat, return_exceptions=True)
        # 외부 오류 본문/대화/키는 사용자나 로그에 노출하지 않습니다.
        print(f'job {job_id}: {type(exc).__name__}', flush=True)
        with Db() as db:
            result = db.execute(update(Job).where(Job.id==job_id, Job.lease_owner==owner,
                Job.status=='running').values(status='failed', stage='failed',
                    error=public_ai_error(exc), updated=time.time()))
            if result.rowcount:
                db.execute(delete(ActiveJob).where(ActiveJob.job_id==job_id))
                db.commit()
    finally:
        work.cancel()
        beat.cancel()
        await asyncio.gather(work, beat, return_exceptions=True)


async def run_slot():
    while True:
        try:
            claimed = claim_job()
            if claimed:
                await process(*claimed)
                continue
        except Exception as exc:
            # 접수/실패 기록 중 DB 장애가 나도 다른 슬롯과 작업자 전체를 종료하지 않습니다.
            print(f'worker: {type(exc).__name__}', flush=True)
        await asyncio.sleep(1)


async def run():
    print(f'그림일기 작업자 시작 (최대 동시 {MAX_CONCURRENT_JOBS}개)', flush=True)
    slots = [asyncio.create_task(run_slot()) for _ in range(MAX_CONCURRENT_JOBS)]
    try:
        await asyncio.gather(*slots)
    finally:
        # Ctrl+C/종료 시 작업과 heartbeat를 모두 회수합니다. 미완료 작업은 기존 lease로 복구합니다.
        for slot in slots:
            slot.cancel()
        await asyncio.gather(*slots, return_exceptions=True)

if __name__ == '__main__':
    asyncio.run(run())
