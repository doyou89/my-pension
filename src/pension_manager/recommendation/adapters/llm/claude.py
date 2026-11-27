"""ClaudeRecommender (RLC-05, C15) — Claude API (선택 제공자, 유료).

- 추천 1회 = 대화 1개 (RNP-04): 첫 시도는 웹 검색 도구 (최대 5회), 재요청은 같은 대화를 이어 검색 없이
- 생각: adaptive + effort high (Opus 5.5 는 생각이 항상 켜져 있고 깊이는 effort 로 조절)
- 응답 형식: JSON 을 글로 받아 프로그램이 읽고 검증. 웹 검색 결과에는 인용이 항상 붙고, 구조화 출력
  (output_config.format) 은 인용과 함께 쓰면 400 이라 웹 검색과 함께 쓰지 않음 (2026-11-27 문서 확인)
- 스트리밍으로 받아 검색 단계를 알리고, 끝난 전체 응답만 씀 (RNP-09). 지시 + 종목 표는 프롬프트 캐시
- 출처는 이 대화의 웹 검색 결과에 실제로 있던 http(s) 주소만 인정 (RNP-14)
- SDK 자동 재시도는 끔 (max_retries=0), 재시도는 앱이 관리 (RNP-02)
"""

from __future__ import annotations

from typing import Any

import anthropic

from pension_manager.core.ports.external import (
    LlmFormatError,
    LlmPrompt,
    LlmUnavailableError,
    LlmUsage,
    ProgressFn,
    RawRecommendation,
)

from .schema import extract_json_object, to_raw

MAX_TOKENS = 16_000
WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}  # RNFR-USE-04
MAX_PAUSE_RESUMES = 3


def translate_error(exc: BaseException) -> LlmUnavailableError | None:
    """SDK 예외 → 공통 원인 (RNP-03). 모르는 예외면 None."""
    if isinstance(exc, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return LlmUnavailableError("AUTH", "Claude 인증 오류")
    if isinstance(exc, anthropic.RateLimitError):
        return LlmUnavailableError("QUOTA", "Claude 사용 한도 초과")
    if isinstance(exc, anthropic.APITimeoutError):  # APIConnectionError 의 하위 → 먼저 검사
        return LlmUnavailableError("TIMEOUT", "응답 시간 초과")
    if isinstance(exc, anthropic.APIConnectionError):
        return LlmUnavailableError("NETWORK", "Claude 연결 오류", transient=True)
    if isinstance(exc, anthropic.NotFoundError):
        return LlmUnavailableError("API", "모델을 찾을 수 없습니다")
    if isinstance(exc, anthropic.APIStatusError):
        if exc.status_code >= 500:
            return LlmUnavailableError("API", f"Claude 서버 오류 ({exc.status_code})", transient=True)
        return LlmUnavailableError("API", f"Claude 요청 오류 ({exc.status_code})")
    return None


def _dump(block: Any) -> Any:
    return block.model_dump() if hasattr(block, "model_dump") else block


def collect_result_urls(blocks: Any) -> set[str]:
    """응답 내용에서 웹 검색 결과 (web_search_result) · 인용 (web_search_result_location) 의 주소를 모음."""
    urls: set[str] = set()

    def walk(node: Any) -> None:
        node = _dump(node)
        if isinstance(node, dict):
            if node.get("type") in ("web_search_result", "web_search_result_location") and node.get("url"):
                urls.add(str(node["url"]))
            for value in node.values():
                walk(value)
        elif isinstance(node, list | tuple):
            for item in node:
                walk(item)

    walk(list(blocks or []))
    return urls


def _final_text(message: Any) -> str:
    """마지막 text 블록들 (도구 결과 뒤에 나온 글) 을 이어 붙임."""
    texts: list[str] = []
    for block in message.content:
        btype = getattr(block, "type", None)
        if btype == "text":
            texts.append(block.text)
        elif btype in ("server_tool_use", "web_search_tool_result"):
            texts = []  # 검색 전 글은 버림
    return "".join(texts)


def _usage(message: Any) -> LlmUsage:
    u = getattr(message, "usage", None)
    if u is None:
        return LlmUsage()
    input_tokens = (
        (u.input_tokens or 0)
        + (getattr(u, "cache_creation_input_tokens", 0) or 0)
        + (getattr(u, "cache_read_input_tokens", 0) or 0)
    )
    server = getattr(u, "server_tool_use", None)
    searches = (getattr(server, "web_search_requests", 0) or 0) if server else 0
    return LlmUsage(input_tokens, u.output_tokens or 0, searches)


class ClaudeSession:
    def __init__(self, owner: ClaudeRecommender, prompt: LlmPrompt) -> None:
        self.owner = owner
        self.prompt = prompt
        self.messages: list[dict[str, Any]] = []
        self.allowed_urls: set[str] = set()

    def system(self) -> list[dict[str, Any]]:
        return [
            {"type": "text", "text": self.prompt.system},
            {"type": "text", "text": self.prompt.catalog, "cache_control": {"type": "ephemeral"}},
        ]

    async def _stream(
        self, tools: list[dict[str, Any]] | None, timeout_s: float, progress: ProgressFn
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": self.owner.model,
            "max_tokens": MAX_TOKENS,
            "system": self.system(),
            "messages": self.messages,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": "high"},
            "timeout": timeout_s,
        }
        if tools:
            kwargs["tools"] = tools
        async with self.owner.client.messages.stream(**kwargs) as stream:
            async for event in stream:
                if getattr(event, "type", None) != "content_block_start":
                    continue
                btype = getattr(getattr(event, "content_block", None), "type", None)
                if btype == "server_tool_use":
                    progress("웹 검색 중")
                elif btype == "text":
                    progress("추천 생성 중")
            return await stream.get_final_message()

    async def attempt(
        self, feedback: str | None, timeout_s: float, progress: ProgressFn
    ) -> RawRecommendation:
        first = not self.messages
        start_len = len(self.messages)  # 실패하면 이 길이로 되돌려 같은 요청을 다시 보낼 수 있게
        if first:
            self.messages.append({"role": "user", "content": self.prompt.task})
        elif feedback:
            self.messages.append({"role": "user", "content": feedback})
        tools = [WEB_SEARCH_TOOL] if first else None  # 재요청에는 웹 검색 도구를 넣지 않음 (C1 B)
        usage = LlmUsage()
        try:
            message = await self._stream(tools, timeout_s, progress)
            usage = usage + _usage(message)
            resumes = 0
            while getattr(message, "stop_reason", None) == "pause_turn" and resumes < MAX_PAUSE_RESUMES:
                self.messages.append({"role": "assistant", "content": message.content})
                message = await self._stream(tools, timeout_s, progress)
                usage = usage + _usage(message)
                resumes += 1
        except Exception as exc:
            err = translate_error(exc)
            if err is None:
                raise
            del self.messages[start_len:]
            raise err from None
        self.messages.append({"role": "assistant", "content": message.content})
        if first:
            self.allowed_urls |= collect_result_urls(message.content)
        stop = getattr(message, "stop_reason", None)
        if stop in ("max_tokens", "refusal", "pause_turn"):
            raise LlmFormatError(f"응답이 끝나지 않았습니다 ({stop})", usage)
        raw = to_raw(extract_json_object(_final_text(message)), usage)
        # RNP-14: 검색 결과에 있던 http(s) 주소만
        sources = tuple(
            s
            for s in raw.sources
            if s.url in self.allowed_urls and s.url.lower().startswith(("http://", "https://"))
        )
        return RawRecommendation(raw.lines, raw.cash_weight, raw.strategy_summary, sources, usage)


class ClaudeRecommender:
    """P2 LlmRecommenderPort 구현 (Claude)."""

    provider = "claude"
    supports_web_search = True

    def __init__(self, api_key: str, model: str, *, client: Any = None) -> None:
        self.model = model
        self.client = client or anthropic.AsyncAnthropic(api_key=api_key, max_retries=0)

    def open_session(self, prompt: LlmPrompt) -> ClaudeSession:
        return ClaudeSession(self, prompt)

    async def check(self, timeout_s: float) -> None:
        """연결 확인 = 모델 정보 조회 (토큰 · 요금 없음, RNP-18)."""
        try:
            await self.client.models.retrieve(self.model, timeout=timeout_s)
        except Exception as exc:
            err = translate_error(exc)
            if err is None:
                raise
            raise err from None
