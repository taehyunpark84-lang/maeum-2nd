"""Cloud-only minimum app version policy. Empty minimum preserves local behavior."""
import re
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Scope, Receive, Send

VERSION_HEADER = 'X-Maeum-App-Version'
_VERSION = re.compile(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})')


def parse_version(value: str):
    match = _VERSION.fullmatch(value.strip())
    return tuple(map(int, match.groups())) if match else None


class MinimumAppVersionMiddleware:
    def __init__(self, app: ASGIApp, minimum_version: str = ''):
        self.app = app
        self.minimum = minimum_version.strip()
        self.required = parse_version(self.minimum) if self.minimum else None
        if self.minimum and self.required is None:
            raise ValueError('MIN_APP_VERSION must have numeric major.minor.patch format')

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if self.required and scope['type'] == 'http' and scope.get('path') != '/health' and scope['method'] != 'OPTIONS':
            supplied = parse_version(Headers(scope=scope).get(VERSION_HEADER, ''))
            if supplied is None or supplied < self.required:
                response = JSONResponse(
                    status_code=426,
                    content={
                        'detail': '새 버전의 앱이 필요해요. 최신 APK를 설치한 뒤 다시 실행해 주세요.',
                        'code': 'app_update_required',
                        'minimum_app_version': self.minimum,
                    },
                    headers={'Cache-Control': 'no-store'},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
