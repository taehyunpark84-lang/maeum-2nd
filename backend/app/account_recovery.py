"""아이디 중복 확인, 아이디 찾기, 비밀번호 재설정(이메일 인증번호).

- 아이디 찾기: 입력한 이메일로 가입된 아이디를 메일로 보냅니다(화면에는 보여 주지 않음).
- 비밀번호 찾기: 아이디 + 이메일이 맞으면 6자리 인증번호를 메일로 보냅니다(10분 유효, 5번 틀리면 무효).
  인증번호가 맞으면 새 비밀번호로 바꾸고 모든 기기에서 로그아웃합니다.
- 가입 여부가 드러나지 않도록, 일치하는 회원이 없어도 똑같이 '보냈어요'라고 답합니다.
"""
import hashlib
import hmac
import re
import secrets
import time
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update, delete
from .db import Db, User, Login, EmailCode
from .limits import limit
from .security import hash_password
from . import mailer

router = APIRouter(tags=['account-recovery'])

EMAIL_RE = re.compile(r'^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$')
USERNAME_RE = re.compile(r'^[a-zA-Z0-9_]{4,40}$')
CODE_MINUTES = 10
MAX_ATTEMPTS = 5


def clean_email(value):
    email = (value or '').strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        raise HTTPException(400, '이메일 주소를 다시 확인해 주세요.')
    return email


def ip(request: Request):
    return request.client.host if request.client else 'unknown'


def code_hash(user_id, code):
    return hashlib.sha256(f'{user_id}:{code}'.encode()).hexdigest()


def send_or_fail(to, subject, body):
    try:
        mailer.send(to, subject, body)
    except Exception as exc:
        print('mail send failed:', type(exc).__name__, flush=True)
        raise HTTPException(503, '메일을 보내지 못했어요. 잠시 후 다시 시도해 주세요.')


class FindIdInput(BaseModel):
    email: str = Field(max_length=254)


class ResetRequestInput(BaseModel):
    username: str = Field(max_length=40)
    email: str = Field(max_length=254)


class ResetConfirmInput(BaseModel):
    username: str = Field(max_length=40)
    code: str = Field(pattern=r'^\d{6}$')
    new_password: str = Field(min_length=10, max_length=128)


@router.get('/auth/check-username')
def check_username(request: Request, username: str = Query(max_length=40)):
    limit(ip(request), 'check-username', 30)
    if not USERNAME_RE.match(username):
        return {'available': False, 'message': '영문·숫자·밑줄(_) 4~40자로 정해 주세요.'}
    with Db() as db:
        taken = db.scalar(select(User.id).where(User.username == username.lower())) is not None
    return {'available': not taken,
            'message': '이미 사용 중인 아이디예요.' if taken else '사용할 수 있는 아이디예요.'}


@router.post('/auth/find-id')
def find_id(body: FindIdInput, request: Request):
    email = clean_email(body.email)
    limit(ip(request), 'find-id', 5)
    limit(email, 'find-id-email', 3, 600)
    with Db() as db:
        names = list(db.scalars(select(User.username).where(User.email == email).order_by(User.username)))
    if names:
        send_or_fail(email, '[MIRROR:ME] 아이디 안내',
                     '이 이메일로 가입된 아이디입니다.\n\n' + '\n'.join(f'· {n}' for n in names) +
                     '\n\n본인이 요청하지 않았다면 이 메일은 무시해 주세요.')
    return {'sent': True}


@router.post('/auth/password-reset/request')
def request_reset(body: ResetRequestInput, request: Request):
    email = clean_email(body.email)
    username = body.username.strip().lower()
    limit(ip(request), 'reset-request', 5)
    limit(username, 'reset-request-user', 3, 600)
    with Db() as db:
        user = db.scalar(select(User).where(User.username == username, User.email == email))
        if user is None:
            return {'sent': True}
        code = f'{secrets.randbelow(10**6):06d}'
        db.execute(update(EmailCode).where(EmailCode.user_id == user.id, EmailCode.used == False)  # noqa: E712
                   .values(used=True))  # 새 번호를 보내면 이전 번호는 쓸 수 없습니다.
        db.add(EmailCode(user_id=user.id, purpose='reset_password', code_hash=code_hash(user.id, code),
                         expires=time.time() + CODE_MINUTES * 60))
        db.commit()
    send_or_fail(email, '[MIRROR:ME] 비밀번호 재설정 인증번호',
                 f'인증번호: {code}\n\n{CODE_MINUTES}분 안에 앱에 입력해 주세요.\n'
                 '본인이 요청하지 않았다면 이 메일은 무시해 주세요. 비밀번호는 바뀌지 않습니다.')
    return {'sent': True}


@router.post('/auth/password-reset/confirm')
def confirm_reset(body: ResetConfirmInput, request: Request):
    limit(ip(request), 'reset-confirm', 10)
    wrong = HTTPException(400, '인증번호가 맞지 않거나 만료되었어요. 다시 받아 주세요.')
    with Db() as db:
        user = db.scalar(select(User).where(User.username == body.username.strip().lower()))
        if user is None:
            raise wrong
        row = db.scalar(select(EmailCode).where(
            EmailCode.user_id == user.id, EmailCode.purpose == 'reset_password',
            EmailCode.used == False, EmailCode.expires > time.time())  # noqa: E712
            .order_by(EmailCode.id.desc()))
        if row is None:
            raise wrong
        if not hmac.compare_digest(row.code_hash, code_hash(user.id, body.code)):
            row.attempts += 1
            if row.attempts >= MAX_ATTEMPTS:
                row.used = True
            db.commit()
            raise wrong
        row.used = True
        user.password_hash = hash_password(body.new_password)
        db.execute(delete(Login).where(Login.user_id == user.id))
        db.commit()
    return {'ok': True}
