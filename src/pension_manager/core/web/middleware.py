"""요청 출처 검사 (LC-09, NP-12 · CNFR-SEC-07).

- 모든 요청: Host 이름이 127.0.0.1 · localhost 가 아니면 403 (DNS rebinding 방지)
- 상태를 바꾸는 요청 (GET · HEAD · OPTIONS 외): Origin (없으면 Referer 의 출처) 이
  `http://<Host>` 와 같아야 함
"""

from __future__ import annotations

from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

ALLOWED_HOSTNAMES = frozenset({"127.0.0.1", "localhost"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _hostname(host: str) -> str:
    return urlsplit(f"//{host}").hostname or ""


def _request_origin(headers: Headers) -> str | None:
    origin = headers.get("origin")
    if origin and origin != "null":
        return origin
    referer = headers.get("referer")
    if referer:
        parts = urlsplit(referer)
        if parts.scheme and parts.netloc:
            return f"{parts.scheme}://{parts.netloc}"
    return None


class OriginGuardMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        if _hostname(host) not in ALLOWED_HOSTNAMES:
            await PlainTextResponse("허용되지 않은 주소입니다", status_code=403)(scope, receive, send)
            return
        if scope["method"] not in SAFE_METHODS and _request_origin(headers) != f"http://{host}":
            await PlainTextResponse("다른 사이트에서 보낸 요청은 처리하지 않습니다", status_code=403)(
                scope, receive, send
            )
            return
        await self.app(scope, receive, send)
