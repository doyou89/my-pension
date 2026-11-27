"""LLM 어댑터 계약 테스트 (RNP-19) — 같은 테스트를 Gemini · Claude 어댑터에 각각 (가짜 SDK, 외부 호출 없음).

확인: 같은 입력 → 같은 모양의 RawRecommendation · 같은 원인 코드 · 사용량,
보낸 글 = PromptBuilder 결과 그대로.
"""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import httpx2
import pytest
from google.genai import errors as gerrors
from google.genai import types as gtypes

from pension_manager.core.domain.models import DcRules, RecommendationRequest
from pension_manager.core.ports.external import LlmFormatError, LlmUnavailableError
from pension_manager.recommendation.adapters.llm.claude import WEB_SEARCH_TOOL, ClaudeRecommender
from pension_manager.recommendation.adapters.llm.factory import NoKeyRecommender, create_recommender
from pension_manager.recommendation.adapters.llm.gemini import GeminiRecommender
from pension_manager.recommendation.services.prompt import build_prompt
from tests.fakes.instruments import catalog

GOOD = {
    "strategy_summary": "분산",
    "cash_weight_pct": 5,
    "lines": [
        {"code": "069500", "name": "KODEX 200", "weight_pct": 40, "risk": "RISKY", "reason": "국내"},
        {"code": "360750", "name": "TIGER 미국S&P500", "weight_pct": 20, "risk": "RISKY", "reason": "해외"},
        {"code": "KR1035010A12", "name": "국고", "weight_pct": 35, "risk": "SAFE", "reason": "안정"},
    ],
    "sources": [
        {"title": "시장 동향", "url": "https://news.example/a"},
        {"title": "지어낸 주소", "url": "https://made-up.example/x"},
        {"title": "나쁜 주소", "url": "javascript:alert(1)"},
    ],
}
SEARCH_URLS = ["https://news.example/a", "javascript:alert(1)"]


def prompt(web: bool):
    c = catalog()
    return build_prompt(
        RecommendationRequest(Decimal(60)), DcRules(), c.tradable, c.price_date, web_search=web
    )


# ---------- 가짜 Gemini SDK ----------


def g_error(code: int, status: str, message: str) -> gerrors.APIError:
    cls = gerrors.ServerError if code >= 500 else gerrors.ClientError
    return cls(code, {"error": {"code": code, "message": message, "status": status}})


class FakeGeminiModels:
    def __init__(self, script):
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []
        self.gets = 0

    async def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        text, finish = item
        return SimpleNamespace(
            text=text,
            candidates=[SimpleNamespace(finish_reason=finish)],
            usage_metadata=SimpleNamespace(
                prompt_token_count=40_000, candidates_token_count=700, thoughts_token_count=1_300
            ),
        )

    async def get(self, *, model, config=None):
        self.gets += 1
        if self.script and isinstance(self.script[0], BaseException):
            raise self.script.pop(0)
        return SimpleNamespace(name=model)


class GeminiHarness:
    name = "gemini"

    def ok(self):
        return (json.dumps(GOOD, ensure_ascii=False), gtypes.FinishReason.STOP)

    def bad_json(self):
        return ("추천을 드리겠습니다", gtypes.FinishReason.STOP)

    def truncated(self):
        return ('{"lines": [', gtypes.FinishReason.MAX_TOKENS)

    def error(self, kind: str) -> BaseException:
        return {
            "quota": g_error(429, "RESOURCE_EXHAUSTED", "quota"),
            "server": g_error(503, "UNAVAILABLE", "overloaded"),
            "auth": g_error(400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key."),
            "bad_request": g_error(400, "INVALID_ARGUMENT", "bad"),
            "not_found": g_error(404, "NOT_FOUND", "model"),
            "timeout": httpx.ReadTimeout("slow"),
            "network": httpx.ConnectError("down"),
        }[kind]

    def make(self, script):
        self.models = FakeGeminiModels(script)
        client = SimpleNamespace(aio=SimpleNamespace(models=self.models))
        return GeminiRecommender("k", "gemini-4-hydrogen", client=client)


# ---------- 가짜 Anthropic SDK ----------


class Block(SimpleNamespace):
    def model_dump(self):
        def conv(v):
            if isinstance(v, Block):
                return v.model_dump()
            if isinstance(v, list):
                return [conv(x) for x in v]
            return v

        return {k: conv(v) for k, v in self.__dict__.items()}


def c_message(text: str, stop="end_turn", search=True):
    content = []
    if search:
        content += [
            Block(type="text", text="검색해 보겠습니다."),
            Block(type="server_tool_use", id="s1", name="web_search", input={"query": "ETF"}),
            Block(
                type="web_search_tool_result",
                tool_use_id="s1",
                content=[Block(type="web_search_result", url=u, title="t") for u in SEARCH_URLS],
            ),
        ]
    content.append(Block(type="text", text=text))
    usage = SimpleNamespace(
        input_tokens=1_000,
        cache_creation_input_tokens=39_000,
        cache_read_input_tokens=0,
        output_tokens=2_000,
        server_tool_use=SimpleNamespace(web_search_requests=2 if search else 0),
    )
    return SimpleNamespace(content=content, stop_reason=stop, usage=usage)


class FakeStream:
    def __init__(self, message):
        self.message = message

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        async def gen():
            for block in self.message.content:
                yield SimpleNamespace(type="content_block_start", content_block=block)

        return gen()

    async def get_final_message(self):
        return self.message


class FakeAnthropicMessages:
    def __init__(self, script):
        self.script = list(script)
        self.calls: list[dict[str, Any]] = []

    def stream(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        item = self.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return FakeStream(item)


REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def a_status(cls, code):
    return cls("err", response=httpx2.Response(code, request=REQ), body=None)


class ClaudeHarness:
    name = "claude"

    def ok(self):
        return c_message(json.dumps(GOOD, ensure_ascii=False))

    def bad_json(self):
        return c_message("추천을 드리겠습니다")

    def truncated(self):
        return c_message('{"lines": [', stop="max_tokens")

    def error(self, kind: str) -> BaseException:
        return {
            "quota": a_status(anthropic.RateLimitError, 429),
            "server": a_status(anthropic.InternalServerError, 529),
            "auth": a_status(anthropic.AuthenticationError, 401),
            "bad_request": a_status(anthropic.BadRequestError, 400),
            "not_found": a_status(anthropic.NotFoundError, 404),
            "timeout": anthropic.APITimeoutError(request=REQ),
            "network": anthropic.APIConnectionError(request=REQ),
        }[kind]

    def make(self, script):
        self.messages = FakeAnthropicMessages(script)
        check_errors = [s for s in script if isinstance(s, BaseException)]  # check() 테스트용

        class Models:
            gets = 0

            async def retrieve(inner, model, timeout=None):
                Models.gets += 1
                if check_errors:
                    raise check_errors.pop(0)

        self.models = Models()
        client = SimpleNamespace(messages=self.messages, models=self.models)
        return ClaudeRecommender("k", "claude-opus-5-5", client=client)


HARNESSES = [GeminiHarness, ClaudeHarness]


@pytest.fixture(params=HARNESSES, ids=lambda h: h.name)
def h(request):
    return request.param()


async def test_ok_same_shape_and_usage(h):
    adapter = h.make([h.ok()])
    stages: list[str] = []
    raw = await adapter.open_session(prompt(adapter.supports_web_search)).attempt(None, 120, stages.append)
    assert [ln.code for ln in raw.lines] == ["069500", "360750", "KR1035010A12"]
    assert raw.lines[0].weight == 40 and raw.cash_weight == 5 and raw.strategy_summary == "분산"
    assert raw.usage.input_tokens == 40_000 and raw.usage.output_tokens == 2_000


@pytest.mark.parametrize(
    ("kind", "reason", "transient"),
    [
        ("quota", "QUOTA", False),
        ("server", "API", True),
        ("auth", "AUTH", False),
        ("bad_request", "API", False),
        ("not_found", "API", False),
        ("timeout", "TIMEOUT", False),
        ("network", "NETWORK", True),
    ],
)
async def test_errors_same_reason(h, kind, reason, transient):
    adapter = h.make([h.error(kind)])
    with pytest.raises(LlmUnavailableError) as e:
        await adapter.open_session(prompt(adapter.supports_web_search)).attempt(None, 120, lambda s: None)
    assert (e.value.reason, e.value.transient) == (reason, transient)


@pytest.mark.parametrize("which", ["bad_json", "truncated"])
async def test_format_errors(h, which):
    adapter = h.make([getattr(h, which)()])
    with pytest.raises(LlmFormatError):
        await adapter.open_session(prompt(adapter.supports_web_search)).attempt(None, 120, lambda s: None)


async def test_sent_text_is_prompt_builder_output_rnp_11(h):
    """보낸 글 = PromptBuilder 결과 그대로 (어댑터가 글을 더하지 않음, Claude 웹 검색 도구 설정만 예외)."""
    adapter = h.make([h.ok(), h.ok()])
    p = prompt(adapter.supports_web_search)
    session = adapter.open_session(p)
    await session.attempt(None, 120, lambda s: None)
    await session.attempt("직전 추천안이 규칙을 어겼습니다", 100, lambda s: None)
    if h.name == "gemini":
        first, second = h.models.calls
        assert first["contents"] == f"{p.catalog}\n\n{p.task}"
        assert (
            second["contents"] == f"{p.catalog}\n\n{p.task}\n\n직전 추천안이 규칙을 어겼습니다"
        )  # 매번 새 요청
        assert first["config"].system_instruction == p.system
        assert first["config"].thinking_config.thinking_level == gtypes.ThinkingLevel.HIGH
        assert (
            first["config"].http_options.timeout == 120_000
            and second["config"].http_options.timeout == 100_000
        )
        assert first["config"].response_json_schema["required"]
    else:
        first, second = h.messages.calls
        assert [b["text"] for b in first["system"]] == [p.system, p.catalog]
        assert first["system"][1]["cache_control"] == {"type": "ephemeral"}
        assert first["messages"] == [{"role": "user", "content": p.task}]
        assert second["messages"][0] == {"role": "user", "content": p.task}  # 같은 대화를 이어 보냄
        assert second["messages"][1]["role"] == "assistant"
        assert second["messages"][2] == {"role": "user", "content": "직전 추천안이 규칙을 어겼습니다"}
        assert first["thinking"] == {"type": "adaptive"} and first["output_config"] == {"effort": "high"}
        assert first["timeout"] == 120 and second["timeout"] == 100


async def test_check_is_model_lookup(h):
    adapter = h.make([])
    await adapter.check(15)
    assert h.models.gets == 1


async def test_check_error_reason(h):
    adapter = h.make([h.error("auth")])
    with pytest.raises(LlmUnavailableError) as e:
        await adapter.check(15)
    assert e.value.reason == "AUTH"


# ---------- Claude 전용 (C1 B, RNP-14) ----------


async def test_claude_web_search_first_attempt_only():
    h = ClaudeHarness()
    adapter = h.make([h.ok(), c_message(json.dumps(GOOD), search=False)])
    session = adapter.open_session(prompt(True))
    stages: list[str] = []
    raw1 = await session.attempt(None, 120, stages.append)
    await session.attempt("다시", 100, lambda s: None)
    first, second = h.messages.calls
    assert first["tools"] == [WEB_SEARCH_TOOL] and WEB_SEARCH_TOOL["max_uses"] == 5
    assert "tools" not in second
    assert "웹 검색 중" in stages and raw1.usage.web_searches == 2


async def test_claude_sources_only_from_search_results():
    h = ClaudeHarness()
    adapter = h.make([h.ok(), c_message(json.dumps(GOOD), search=False)])
    session = adapter.open_session(prompt(True))
    raw1 = await session.attempt(None, 120, lambda s: None)
    raw2 = await session.attempt("다시", 100, lambda s: None)  # 재요청도 첫 시도의 검색 결과로 인정
    assert [s.url for s in raw1.sources] == ["https://news.example/a"]  # 지어낸 주소 · javascript: 제외
    assert [s.url for s in raw2.sources] == ["https://news.example/a"]


async def test_claude_retry_after_error_resends_same_request():
    h = ClaudeHarness()
    adapter = h.make([h.error("server"), h.ok()])
    session = adapter.open_session(prompt(True))
    with pytest.raises(LlmUnavailableError):
        await session.attempt(None, 120, lambda s: None)
    await session.attempt(None, 110, lambda s: None)
    assert h.messages.calls[1]["messages"] == [{"role": "user", "content": prompt(True).task}]
    assert h.messages.calls[1]["tools"] == [WEB_SEARCH_TOOL]


async def test_claude_pause_turn_resumed():
    h = ClaudeHarness()
    adapter = h.make([c_message("", stop="pause_turn"), h.ok()])
    raw = await adapter.open_session(prompt(True)).attempt(None, 120, lambda s: None)
    assert (
        raw.lines
        and len(h.messages.calls) == 2
        and h.messages.calls[1]["messages"][-1]["role"] == "assistant"
    )


# ---------- 조립 (RNP-15) ----------


def test_factory_creates_selected_provider_only():
    from pension_manager.core.adapters.settings import Settings

    gem = create_recommender(Settings(_env_file=None, llm_provider="gemini", gemini_api_key="g"))
    assert isinstance(gem, GeminiRecommender) and gem.model == "gemini-4-hydrogen"
    cla = create_recommender(
        Settings(_env_file=None, llm_provider="claude", anthropic_api_key="a", llm_model="claude-haiku-5-5")
    )
    assert isinstance(cla, ClaudeRecommender) and cla.model == "claude-haiku-5-5"
    none = create_recommender(Settings(_env_file=None, llm_provider="claude", gemini_api_key="g"))
    assert isinstance(none, NoKeyRecommender) and none.supports_web_search


async def test_no_key_recommender_never_sends():
    adapter = NoKeyRecommender("gemini", "gemini-4-hydrogen")
    with pytest.raises(LlmUnavailableError) as e:
        await adapter.open_session(prompt(False)).attempt(None, 10, lambda s: None)
    assert e.value.reason == "NO_KEY"
