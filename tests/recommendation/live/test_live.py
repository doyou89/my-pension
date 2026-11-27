"""실제 호출 시험 (RNFR-MNT-05) — `uv run pytest -m live` 로만 실행. 키가 없으면 건너뜀.

- Gemini 추천 1회 (무료 한도 사용), 공공데이터포털 ETF · 채권 각 1페이지 (필드 이름 확인)
- Claude 추천 1회는 요금이 들어 `PM_LIVE_CLAUDE=1` 일 때만 (Code Generation Question 1 = A)
- 종목 표는 테스트용 작은 목록 (개인 정보 없음). 키 값은 출력하지 않음
"""

from __future__ import annotations

import os
import time
from datetime import date

import httpx
import pytest

from pension_manager.core.adapters.settings import Settings
from pension_manager.core.domain.formatting import KST
from pension_manager.core.domain.models import DcRules, RecommendationRequest
from pension_manager.core.ports.external import SourceUnavailableError
from pension_manager.recommendation.adapters.data_go_kr import (
    BOND_URL,
    ETF_URL,
    FIELDS,
    KEY_MESSAGE,
    DataGoKrClient,
)
from pension_manager.recommendation.adapters.llm.claude import ClaudeRecommender
from pension_manager.recommendation.adapters.llm.gemini import GeminiRecommender
from pension_manager.recommendation.domain.draft import check_recommendation, normalize
from pension_manager.recommendation.services.prompt import build_prompt
from tests.fakes.data import builtin_classes
from tests.fakes.instruments import catalog

pytestmark = pytest.mark.live


def settings() -> Settings:
    return Settings()  # 작업 공간의 .env


def today() -> date:
    from datetime import datetime

    return datetime.now(KST).date()


async def _recommend(adapter) -> None:
    cat = catalog()
    request = RecommendationRequest(
        target_risk_pct=__import__("decimal").Decimal("60"), min_count=3, max_count=5
    )
    prompt = build_prompt(
        request, DcRules(), cat.tradable, cat.price_date, web_search=adapter.supports_web_search
    )
    stages: list[str] = []
    start = time.monotonic()
    raw = await adapter.open_session(prompt).attempt(None, 170, stages.append)
    elapsed = time.monotonic() - start
    draft, fmt = normalize(raw, cat, {}, builtin_classes())
    violations = fmt + check_recommendation(
        draft, request, cat, DcRules(), require_sources=adapter.supports_web_search
    )
    print(
        f"\n{adapter.provider} {adapter.model}: {elapsed:.1f}초, 입력 {raw.usage.input_tokens} · 출력 "
        f"{raw.usage.output_tokens} · 검색 {raw.usage.web_searches}, 종목 {len(draft.lines)}개, "
        f"위반 {[v.rule for v in violations]}, 출처 {len(raw.sources)}개"
    )
    assert draft.lines and draft.strategy_summary
    assert elapsed < 170


async def test_live_gemini_recommendation():
    key = settings().gemini_api_key
    if key is None or not key.get_secret_value():
        pytest.skip("GEMINI_API_KEY 없음")
    await _recommend(GeminiRecommender(key.get_secret_value(), "gemini-4-hydrogen"))


async def test_live_gemini_check():
    key = settings().gemini_api_key
    if key is None or not key.get_secret_value():
        pytest.skip("GEMINI_API_KEY 없음")
    await GeminiRecommender(key.get_secret_value(), "gemini-4-hydrogen").check(15)


async def test_live_claude_recommendation():
    if os.environ.get("PM_LIVE_CLAUDE") != "1":
        pytest.skip("요금 발생 — PM_LIVE_CLAUDE=1 일 때만 실행")
    key = settings().anthropic_api_key
    if key is None or not key.get_secret_value():
        pytest.skip("ANTHROPIC_API_KEY 없음")
    model = settings().llm_model.strip() or "claude-opus-5-5"
    await _recommend(ClaudeRecommender(key.get_secret_value(), model))


@pytest.mark.parametrize(("label", "url"), [("ETF", ETF_URL), ("BOND", BOND_URL)])
async def test_live_data_go_kr_fields(label, url):
    """공식 명세의 필드 이름이 실제 응답에 있는지 (NFR Design Q6 A)."""
    key = settings().catalog_key()
    if not key:
        pytest.skip("PM_DATA_GO_KR_KEY 없음")
    client = DataGoKrClient(key, today=today)
    async with httpx.AsyncClient(timeout=30) as http:
        try:
            day = await client._find_base_date(http)
        except SourceUnavailableError as exc:
            if str(exc) == KEY_MESSAGE:
                pytest.skip("공공데이터포털 인증키 미승인 — 필드 미확인")
            raise
        body = await client._get(http, url, day, page=1, rows=5)
    items = body["items"]["item"]
    items = items if isinstance(items, list) else [items]
    missing = sorted({f for f in FIELDS[label].values() if f not in items[0]})
    print(f"\n{label} 기준일 {day} totalCount {body.get('totalCount')} 필드 {sorted(items[0])}")
    assert missing == [], f"명세와 다른 필드: {missing}"
