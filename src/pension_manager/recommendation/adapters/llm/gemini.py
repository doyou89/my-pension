"""GeminiRecommender (RLC-04, C15) — Gemini API 무료 등급 (기본 제공자).

- 시도마다 새 요청 (대화를 기억하지 않음, RNP-04): 지시 + 종목 표 + 조건 + (재요청 글)
- 생각 깊이 HIGH, 구조화 출력 (JSON 스키마), 웹 검색 없음 (무료 등급 불가)
- SDK 재시도는 retry_options 를 주지 않아 꺼짐 (google-genai 기본), 시간 제한 = 남은 시간 (밀리초)
- 오류 → 공통 원인 코드 (RNP-03). 틀린 키는 HTTP 400 + "API key not valid" 로 옴 (시험 호출 확인)
"""

from __future__ import annotations

from typing import Any

from google import genai
from google.genai import errors, types

from pension_manager.core.ports.external import (
    LlmFormatError,
    LlmPrompt,
    LlmUnavailableError,
    LlmUsage,
    ProgressFn,
    RawRecommendation,
)

from .schema import RESPONSE_SCHEMA, extract_json_object, to_raw

THINKING_LEVEL = "HIGH"  # NFR-REQ Q5 B


def _key_error(exc: errors.APIError) -> bool:
    text = f"{exc.message or ''} {exc.details or ''}".upper()
    return "API_KEY_INVALID" in text or "API KEY NOT VALID" in text or "API KEY EXPIRED" in text


def translate_error(exc: BaseException) -> LlmUnavailableError | None:
    """SDK · HTTP 예외 → 공통 원인 (RNP-03). 모르는 예외면 None."""
    if isinstance(exc, errors.APIError):
        code = exc.code or 0
        if code in (401, 403) or (code == 400 and _key_error(exc)):
            return LlmUnavailableError("AUTH", "Gemini 인증 오류")
        if code == 429:
            return LlmUnavailableError("QUOTA", "Gemini 사용 한도 초과")
        if code == 404:
            return LlmUnavailableError("API", "모델을 찾을 수 없습니다")
        if code >= 500:
            return LlmUnavailableError("API", f"Gemini 서버 오류 ({code})", transient=True)
        return LlmUnavailableError("API", f"Gemini 요청 오류 ({code})")
    name = type(exc).__name__
    module = type(exc).__module__.split(".")[0]
    if "Timeout" in name:
        return LlmUnavailableError("TIMEOUT", "응답 시간 초과")
    if module in ("httpx", "httpx2", "httpcore", "aiohttp") or isinstance(exc, ConnectionError | OSError):
        return LlmUnavailableError("NETWORK", "Gemini 연결 오류", transient=True)
    return None


def _usage(response: Any) -> LlmUsage:
    u = getattr(response, "usage_metadata", None)
    if u is None:
        return LlmUsage()
    output = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0)
    return LlmUsage(u.prompt_token_count or 0, output)


class GeminiSession:
    def __init__(self, owner: GeminiRecommender, prompt: LlmPrompt) -> None:
        self.owner = owner
        self.prompt = prompt

    def contents(self, feedback: str | None) -> str:
        parts = [self.prompt.catalog, self.prompt.task]
        if feedback:
            parts.append(feedback)
        return "\n\n".join(parts)

    def config(self, timeout_s: float) -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            system_instruction=self.prompt.system,
            response_mime_type="application/json",
            response_json_schema=RESPONSE_SCHEMA,
            thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL),
            http_options=types.HttpOptions(timeout=max(1, int(timeout_s * 1000))),
        )

    async def attempt(
        self, feedback: str | None, timeout_s: float, progress: ProgressFn
    ) -> RawRecommendation:
        try:
            response = await self.owner.client.aio.models.generate_content(
                model=self.owner.model, contents=self.contents(feedback), config=self.config(timeout_s)
            )
        except Exception as exc:
            err = translate_error(exc)
            if err is None:
                raise
            raise err from None
        usage = _usage(response)
        candidates = getattr(response, "candidates", None) or []
        finish = getattr(candidates[0], "finish_reason", None) if candidates else None
        if finish is not None and finish != types.FinishReason.STOP:
            raise LlmFormatError(f"응답이 끝나지 않았습니다 ({getattr(finish, 'value', finish)})", usage)
        data = extract_json_object(getattr(response, "text", None) or "")
        return to_raw(data, usage)


class GeminiRecommender:
    """P2 LlmRecommenderPort 구현 (Gemini)."""

    provider = "gemini"
    supports_web_search = False

    def __init__(self, api_key: str, model: str, *, client: Any = None) -> None:
        self.model = model
        self.client = client or genai.Client(api_key=api_key)

    def open_session(self, prompt: LlmPrompt) -> GeminiSession:
        return GeminiSession(self, prompt)

    async def check(self, timeout_s: float) -> None:
        """연결 확인 = 모델 정보 조회 (토큰 · 요금 없음, RNP-18)."""
        config = types.GetModelConfig(http_options=types.HttpOptions(timeout=int(timeout_s * 1000)))
        try:
            await self.client.aio.models.get(model=self.model, config=config)
        except Exception as exc:
            err = translate_error(exc)
            if err is None:
                raise
            raise err from None
