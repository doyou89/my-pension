"""어댑터 고르기 (RLC-03, RNP-15 — CR-1 개정).

- `RecommenderSelector.current()`: 추천 시작 · 연결 확인 때 저장된 LLM 선택 (없으면 `.env` 처음 값) 을 읽어
  그 제공자 · 모델의 어댑터를 준다. 같은 선택이면 만들어 둔 어댑터를 다시 쓴다.
- 고르지 않은 제공자의 SDK 클라이언트는 만들지 않는다 (RNFR-SEC-07: 외부 연결은 고른 제공자와
  공공데이터포털뿐).
- 키가 없으면 NO_KEY 만 내는 어댑터 (요청을 보내지 않음).
"""

from __future__ import annotations

from collections.abc import Callable

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.adapters.settings import Settings
from pension_manager.core.ports.external import (
    LlmPrompt,
    LlmRecommenderPort,
    LlmUnavailableError,
    ProgressFn,
    RawRecommendation,
)
from pension_manager.recommendation.domain.llm_models import (
    DEFAULT_MODELS,
    LlmSelection,
    supports_web_search,
    valid_selection,
)
from pension_manager.recommendation.services.repositories import LlmSelectionRepository

log = get_logger("recommendation.llm")

BuildFn = Callable[[str, str, str], LlmRecommenderPort]


class _NoKeySession:
    async def attempt(
        self, feedback: str | None, timeout_s: float, progress: ProgressFn
    ) -> RawRecommendation:
        raise LlmUnavailableError("NO_KEY")


class NoKeyRecommender:
    """키가 없을 때: 추천 버튼은 비활성이고 (BR-REQ-05), 혹시 불려도 요청 없이 NO_KEY."""

    def __init__(self, provider: str, model: str) -> None:
        self.provider = provider
        self.model = model
        self.supports_web_search = supports_web_search(provider)

    def open_session(self, prompt: LlmPrompt) -> _NoKeySession:
        return _NoKeySession()

    async def check(self, timeout_s: float) -> None:
        raise LlmUnavailableError("NO_KEY")


def build_recommender(provider: str, model: str, api_key: str) -> LlmRecommenderPort:
    """그 제공자의 어댑터 1개. SDK 는 여기서 처음 import (고르지 않은 제공자는 불러오지 않음)."""
    if provider == "claude":
        from .claude import ClaudeRecommender

        return ClaudeRecommender(api_key, model)
    from .gemini import GeminiRecommender

    return GeminiRecommender(api_key, model)


def create_recommender(settings: Settings) -> LlmRecommenderPort:
    """`.env` 처음 값 (PM_LLM_PROVIDER · PM_LLM_MODEL) 으로 어댑터 1개."""
    provider = settings.llm_provider
    model = settings.resolved_llm_model()
    key = settings.api_key_for(provider)
    if key is None:
        return NoKeyRecommender(provider, model)
    return build_recommender(provider, model, key.get_secret_value())


class RecommenderSelector:
    """저장된 선택 → 어댑터 (서비스가 쓰는 `LlmSelectorPort` 구현)."""

    def __init__(
        self,
        settings: Settings,
        selections: LlmSelectionRepository | None = None,
        build: BuildFn = build_recommender,
    ) -> None:
        self.settings = settings
        self.selections = selections
        self.build = build
        self._cached: tuple[tuple[str, str], LlmRecommenderPort] | None = None

    def initial(self) -> LlmSelection:
        """화면에서 저장하기 전의 처음 값 (BR-LLM-01, Q4 A)."""
        provider = self.settings.llm_provider
        return LlmSelection(provider, self.settings.llm_model.strip() or DEFAULT_MODELS[provider])

    def selection(self) -> LlmSelection:
        """저장된 선택. 없거나 값이 온전하지 않거나 읽지 못하면 처음 값 (RNFR-REL-10)."""
        if self.selections is None:
            return self.initial()
        try:
            saved = self.selections.get()
        except Exception:
            log.warning("LLM 선택을 읽지 못해 처음 값을 씁니다")
            return self.initial()
        if saved is None or not valid_selection(saved.provider, saved.model):
            return self.initial()
        return saved

    def key_set(self, provider: str) -> bool:
        return self.settings.api_key_for(provider) is not None

    def current(self) -> tuple[LlmRecommenderPort, bool]:
        """(어댑터, 키 설정 여부). 선택이 그대로면 같은 어댑터를 돌려줌."""
        chosen = self.selection()
        ident = (chosen.provider, chosen.model)
        key = self.settings.api_key_for(chosen.provider)
        if self._cached is None or self._cached[0] != ident:
            adapter = (
                NoKeyRecommender(*ident)
                if key is None
                else self.build(chosen.provider, chosen.model, key.get_secret_value())
            )
            self._cached = (ident, adapter)  # 이전 제공자의 어댑터는 버림
        return self._cached[1], key is not None
