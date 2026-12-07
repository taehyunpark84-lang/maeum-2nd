"""과금/개발 DB 접근 없이 실제 작업자와 파일형 SQLite로 동시 처리 경계를 검증합니다."""
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

import httpx
from openai import RateLimitError, APITimeoutError
import pytest
from sqlalchemy import create_engine, event, select, update, func
from sqlalchemy.orm import sessionmaker

# 기존 통합 테스트와 같은 안전한 import 순서로 전역 설정도 임시 DB/mock에 고정합니다.
import test_flow
from app import worker
from app.db import Base, Job, User, Conversation, ActiveJob, Diary, uid


@pytest.fixture
def queue(tmp_path, monkeypatch):
    engine = create_engine('sqlite:///' + (tmp_path/'queue.db').as_posix(),
        connect_args={'check_same_thread': False, 'timeout': 10})

    @event.listens_for(engine, 'connect')
    def pragmas(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA journal_mode=WAL')

    Base.metadata.create_all(engine)
    db_factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(worker, 'Db', db_factory)
    monkeypatch.setattr(worker, 'DATA', tmp_path)

    async def plan(user, story, gender, confirmed_emotion=None):
        return worker.ArtPlan(title=user, poem=story, image_prompt=user, interpretation='plan')

    async def draw(user, prompt):
        await asyncio.sleep(0)
        assert prompt == user
        return user.encode()

    async def describe(user, place, plan, content):
        assert plan.title == user and content == user.encode()
        assert place == 'forest'
        return 'explanation:' + user

    monkeypatch.setattr(worker, 'plan_art', plan)
    monkeypatch.setattr(worker, 'draw', draw)
    monkeypatch.setattr(worker, 'describe_art', describe)

    def seed(count):
        jobs = []
        with db_factory() as db:
            for index in range(count):
                user = User(id=uid(), username=uid(), nickname='test', password_hash='unused')
                db.add(user)
                db.flush()
                room = Conversation(id=uid(), user_id=user.id, place_id='forest')
                db.add(room)
                db.flush()
                job = Job(id=uid(), user_id=user.id, session_id=room.id, request_id=uid(),
                    approved_summary='story:' + user.id, created=time.time()+index)
                db.add(job)
                db.flush()
                db.add(ActiveJob(user_id=user.id, job_id=job.id))
                jobs.append(job)
            db.commit()
        return jobs

    yield seed
    engine.dispose()


async def until(predicate):
    async def poll():
        while not predicate():
            await asyncio.sleep(.01)
    await asyncio.wait_for(poll(), timeout=10)


def count_status(status):
    with worker.Db() as db:
        return db.scalar(select(func.count()).select_from(Job).where(Job.status == status))


async def stop(task):
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    # 작업자, 작업 본체, heartbeat 중 어느 것도 이벤트 루프에 남으면 안 됩니다.
    assert asyncio.all_tasks() == {asyncio.current_task()}


def assert_completed(jobs):
    with worker.Db() as db:
        assert db.scalar(select(func.count()).select_from(ActiveJob)) == 0
        diaries = list(db.scalars(select(Diary)))
        assert len(diaries) == len(jobs)
        by_job = {row.job_id: row for row in diaries}
        assert len(by_job) == len(jobs)
        for job in jobs:
            row = db.get(Job, job.id)
            diary = by_job[job.id]
            assert row.status == 'completed'
            assert diary.user_id == job.user_id
            assert diary.title == job.user_id
            assert diary.poem == job.approved_summary
            assert diary.interpretation == 'explanation:' + job.user_id
            assert (worker.DATA/'images'/diary.image_file).read_bytes() == job.user_id.encode()
    assert not list((worker.DATA/'images').glob('*.tmp'))


def test_eight_jobs_overlap_and_ninth_waits_for_a_free_slot(queue, monkeypatch):
    jobs = queue(17)
    original_draw = worker.draw

    async def scenario():
        started = []
        gates = {job.user_id: asyncio.Event() for job in jobs}
        active = 0
        peak = 0

        async def draw(user, prompt):
            nonlocal active, peak
            started.append(user)
            active += 1
            peak = max(peak, active)
            try:
                await gates[user].wait()
                return await original_draw(user, prompt)
            finally:
                active -= 1

        monkeypatch.setattr(worker, 'draw', draw)
        runner = asyncio.create_task(worker.run())
        try:
            await until(lambda: len(started) == 8)
            assert count_status('running') == 8
            assert count_status('queued') == 9
            with worker.Db() as db:
                assert all(db.get(Job, job.id).attempts == 0 for job in jobs[8:])
            # 한 작업만 끝나도 다른 7개의 완료를 기다리지 않고 다음 작업을 시작합니다.
            gates[jobs[3].user_id].set()
            await until(lambda: len(started) == 9)
            assert set(started) == {job.user_id for job in jobs[:9]}
            assert count_status('completed') == 1
            assert count_status('running') == 8
            for gate in gates.values():
                gate.set()
            await until(lambda: count_status('completed') == 17)
            assert len(started) == len(set(started)) == 17
            assert peak == 8
            assert_completed(jobs)
        finally:
            await stop(runner)

    asyncio.run(scenario())


@pytest.mark.parametrize('stage', ['plan', 'rate_limit', 'timeout', 'explain', 'save', 'cancelled'])
def test_one_job_failure_does_not_stop_other_jobs_or_leak_locks(queue, monkeypatch, capsys, stage):
    jobs = queue(10)
    failed_user = jobs[0].user_id
    original_plan, original_draw, original_describe = worker.plan_art, worker.draw, worker.describe_art
    request = httpx.Request('POST', 'https://example.invalid/images')

    async def plan(user, *args):
        if user == failed_user and stage == 'plan':
            raise RuntimeError('private-error-body')
        return await original_plan(user, *args)

    async def draw(user, *args):
        if user == failed_user:
            if stage == 'rate_limit':
                raise RateLimitError('private-error-body', response=httpx.Response(429, request=request), body=None)
            if stage == 'timeout':
                raise APITimeoutError(request=request)
            if stage == 'cancelled':
                raise asyncio.CancelledError()
        return await original_draw(user, *args)

    async def describe(user, *args):
        if user == failed_user and stage == 'explain':
            raise RuntimeError('private-error-body')
        return await original_describe(user, *args)

    original_replace = Path.replace

    def replace(path, target):
        if path.name.startswith(jobs[0].id) and stage == 'save':
            raise OSError('private-error-body')
        return original_replace(path, target)

    monkeypatch.setattr(worker, 'plan_art', plan)
    monkeypatch.setattr(worker, 'draw', draw)
    monkeypatch.setattr(worker, 'describe_art', describe)
    monkeypatch.setattr(Path, 'replace', replace)

    async def scenario():
        runner = asyncio.create_task(worker.run())
        try:
            await until(lambda: count_status('completed') == 9 and count_status('failed') == 1)
            with worker.Db() as db:
                assert db.scalar(select(func.count()).select_from(ActiveJob)) == 0
                assert db.scalar(select(Diary).where(Diary.job_id == jobs[0].id)) is None
                row = db.get(Job, jobs[0].id)
                assert 'private-error-body' not in row.error
                if stage == 'rate_limit':
                    assert '요청이 일시적으로 많습니다' in row.error
                if stage == 'timeout':
                    assert '대기 시간이 초과' in row.error
        finally:
            await stop(runner)

    asyncio.run(scenario())
    assert 'private-error-body' not in capsys.readouterr().out
    assert not list((worker.DATA/'images').glob('*.tmp'))


def test_shutdown_and_restart_reuse_saved_plan_and_image_once(queue, monkeypatch):
    jobs = queue(10)
    planned, drawn = Counter(), Counter()
    original_plan, original_draw, original_describe = worker.plan_art, worker.draw, worker.describe_art

    async def scenario():
        explaining = []
        cleaned = []
        gate = asyncio.Event()

        async def plan(user, *args):
            planned[user] += 1
            return await original_plan(user, *args)

        async def draw(user, *args):
            drawn[user] += 1
            return await original_draw(user, *args)

        async def describe(user, *args):
            explaining.append(user)
            try:
                await gate.wait()
                return await original_describe(user, *args)
            finally:
                # 실제 AI 어댑터의 HTTP/감정모델 하위 작업처럼 비동기 정리까지 기다립니다.
                await asyncio.sleep(.01)
                cleaned.append(user)

        monkeypatch.setattr(worker, 'plan_art', plan)
        monkeypatch.setattr(worker, 'draw', draw)
        monkeypatch.setattr(worker, 'describe_art', describe)
        runner = asyncio.create_task(worker.run())
        try:
            await until(lambda: len(explaining) == 8)
        finally:
            await stop(runner)
        assert len(cleaned) == 8
        assert count_status('running') == 8 and count_status('queued') == 2
        # 기존 장애 복구 규칙: lease가 만료된 미완료 작업만 다시 획득합니다.
        with worker.Db() as db:
            db.execute(update(Job).where(Job.status == 'running').values(lease_until=0))
            db.commit()
        gate.set()
        runner = asyncio.create_task(worker.run())
        try:
            await until(lambda: count_status('completed') == 10)
            assert_completed(jobs)
            assert all(planned[job.user_id] == drawn[job.user_id] == 1 for job in jobs)
        finally:
            await stop(runner)

    asyncio.run(scenario())


@pytest.mark.parametrize('heartbeat_failure', [False, True])
def test_lost_owner_cannot_overwrite_image_or_release_new_owner(queue, monkeypatch, heartbeat_failure):
    job = queue(1)[0]
    claim = worker.claim_job()
    assert claim[0] == job.id
    replacement = uid()

    async def scenario():
        drawing = asyncio.Event()
        resume = asyncio.Event()
        owner_lost = asyncio.Event()
        cancelled = asyncio.Event()

        async def draw(*args):
            drawing.set()
            try:
                await resume.wait()
                return b'old-owner-image'
            finally:
                cancelled.set()

        async def heartbeat(job_id, owner):
            await owner_lost.wait()
            worker.patch_job(job_id, owner, lease_until=time.time()+900)

        monkeypatch.setattr(worker, 'draw', draw)
        if heartbeat_failure:
            monkeypatch.setattr(worker, 'heartbeat', heartbeat)
        runner = asyncio.create_task(worker.process(*claim))
        try:
            await asyncio.wait_for(drawing.wait(), 10)
            with worker.Db() as db:
                db.execute(update(Job).where(Job.id == job.id).values(lease_owner=replacement))
                db.commit()
            target = worker.DATA/'images'/f'{job.id}.png'
            target.write_bytes(b'new-owner-image')
            if heartbeat_failure:
                # draw가 아직 응답하지 않아도 heartbeat 소유권 상실만으로 취소되어야 합니다.
                owner_lost.set()
            else:
                resume.set()
            await asyncio.wait_for(runner, 10)
            assert cancelled.is_set()
            assert target.read_bytes() == b'new-owner-image'
            with worker.Db() as db:
                row = db.get(Job, job.id)
                assert row.status == 'running' and row.lease_owner == replacement
                assert db.get(ActiveJob, job.user_id).job_id == job.id
                assert db.scalar(select(Diary).where(Diary.job_id == job.id)) is None
            assert not list(target.parent.glob('*.tmp'))
        finally:
            await stop(runner)

    asyncio.run(scenario())


def test_stale_claim_never_calls_ai_and_attempt_limit_still_applies(queue, monkeypatch):
    jobs = queue(2)
    first, second = worker.claim_job(), worker.claim_job()
    with worker.Db() as db:
        db.execute(update(Job).where(Job.id == jobs[0].id).values(lease_owner='replacement'))
        db.execute(update(Job).where(Job.id == jobs[1].id).values(attempts=worker.MAX_JOB_ATTEMPTS+1))
        db.commit()

    async def forbidden(*args):
        pytest.fail('AI must not be called')

    monkeypatch.setattr(worker, 'plan_art', forbidden)
    asyncio.run(worker.process(*first))
    asyncio.run(worker.process(*second))
    with worker.Db() as db:
        assert db.get(Job, jobs[0].id).status == 'running'
        assert db.get(ActiveJob, jobs[0].user_id) is not None
        assert db.get(Job, jobs[1].id).status == 'failed'
        assert db.get(ActiveJob, jobs[1].user_id) is None


def test_parallel_claims_do_not_assign_same_job_twice(queue):
    jobs = queue(16)

    def drain():
        claims = []
        for _ in range(32):
            claim = worker.claim_job()
            if claim:
                claims.append(claim)
        return claims

    with ThreadPoolExecutor(max_workers=8) as pool:
        claims = [claim for batch in pool.map(lambda _: drain(), range(8)) for claim in batch]
    assert len(claims) == len({claim[0] for claim in claims}) == len(jobs)


def test_transient_claim_and_unhandled_process_errors_do_not_kill_slots(queue, monkeypatch, capsys):
    jobs = queue(10)
    original_claim, original_process = worker.claim_job, worker.process
    claims = 0
    failed_once = False

    def claim():
        nonlocal claims
        claims += 1
        if claims == 1:
            raise OSError('private-db-error')
        return original_claim()

    async def process(job_id, owner):
        nonlocal failed_once
        if not failed_once:
            failed_once = True
            # 실패 상태 쓰기까지 실패한 상황: lease 복구 후 해당 작업만 다시 처리합니다.
            with worker.Db() as db:
                db.execute(update(Job).where(Job.id == job_id).values(lease_until=0))
                db.commit()
            raise OSError('private-db-error')
        await original_process(job_id, owner)

    monkeypatch.setattr(worker, 'claim_job', claim)
    monkeypatch.setattr(worker, 'process', process)

    async def scenario():
        runner = asyncio.create_task(worker.run())
        try:
            await until(lambda: count_status('completed') == 10)
            assert_completed(jobs)
        finally:
            await stop(runner)

    asyncio.run(scenario())
    assert failed_once and 'private-db-error' not in capsys.readouterr().out
