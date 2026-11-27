"""외부 연동 포트 P1 · P2 · P3 — U1 은 정의만, 구현은 U2 (P1) · U3 (P2 · P3).

근거: aidlc-docs/inception/application-design/component-methods.md "포트" 표,
U3 functional-design/domain-entities.md 7절, U3 nfr-design RNP-03 · 04 · 11.

P2 는 "추천 1회 = 대화 1개" (RNP-04): `open_session(prompt)` 로 대화를 열고 시도마다 `attempt(...)`.
LLM 에 보내는 글은 PromptBuilder (U3 services/prompt.py) 만 만들고 (RNP-11), 어댑터는 그대로 보낸다.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol

from pension_manager.core.domain.models import SourceLink

ProgressFn = Callable[[str], None]

# ---------- P2 LLM ----------

# 실패 원인 코드 (BR-FB-01)
LLM_REASONS = ("NETWORK", "NO_KEY", "AUTH", "API", "QUOTA", "TIMEOUT")


class LlmUnavailableError(Exception):
    """P2: LLM 을 쓸 수 없음. reason ∈ LLM_REASONS, transient = 다시 시도하면 될 수 있는 오류 (5xx · 연결)."""

    def __init__(self, reason: str, message: str = "", *, transient: bool = False) -> None:
        super().__init__(message or reason)
        self.reason = reason
        self.transient = transient


@dataclass(frozen=True)
class LlmUsage:
    """요청 1번의 사용량. output_tokens 는 생각 토큰 포함 (RNP-17)."""

    input_tokens: int = 0
    output_tokens: int = 0
    web_searches: int = 0

    def __add__(self, other: LlmUsage) -> LlmUsage:
        return LlmUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.web_searches + other.web_searches,
        )


class LlmFormatError(Exception):
    """P2: 응답을 읽을 수 없음 (JSON 아님 · 잘림 · 거절). 재요청 대상 (BR-REC-03)."""

    def __init__(self, detail: str, usage: LlmUsage | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.usage = usage or LlmUsage()


@dataclass(frozen=True)
class LlmPrompt:
    """PromptBuilder 결과. system = 지시문, catalog = 매수 가능 종목 표, task = 추천 조건 · 요청."""

    system: str
    catalog: str
    task: str


@dataclass(frozen=True)
class RawLine:
    """정규화 전 종목 줄 — 값은 응답 그대로 (weight 가 숫자가 아닐 수 있음, BR-REC-03)."""

    code: str
    name: str
    weight: Any
    risk: str
    reason: str


@dataclass(frozen=True)
class RawRecommendation:
    lines: tuple[RawLine, ...]
    cash_weight: Any
    strategy_summary: str
    sources: tuple[SourceLink, ...] = ()
    usage: LlmUsage = field(default_factory=LlmUsage)


class LlmSession(Protocol):
    async def attempt(
        self, feedback: str | None, timeout_s: float, progress: ProgressFn
    ) -> RawRecommendation:
        """시도 1번 (요청 1번). feedback = 재요청 글 (첫 시도는 None).

        오류: LlmUnavailableError · LlmFormatError.
        """
        ...


class LlmRecommenderPort(Protocol):
    """P2 — U3 가 Gemini API (기본) · Claude API 어댑터로 구현 (PM_LLM_PROVIDER 로 선택)."""

    provider: str  # "gemini" · "claude"
    model: str
    supports_web_search: bool  # 참이면 BR-REC-09 (웹 출처 1개 이상) 적용

    def open_session(self, prompt: LlmPrompt) -> LlmSession: ...

    async def check(self, timeout_s: float) -> None:
        """연결 확인 = 모델 정보 조회 (토큰 · 요금 없음, RNP-18)."""
        ...


# ---------- P1 브라우저 (U2) ----------
# 근거: U2 nfr-design logical-components.md 3절. 로그인 완료는 사용자가 앱 버튼으로 알리고 (FD Q2 B),
# 세션은 화면 글자 (RawTables) 만 넘김 — 해석 · 변환 · 검증은 U2 도메인 (KNP-10).


class BrowserUnavailableError(Exception):
    """P1: 수집용 브라우저를 쓸 수 없음. reason ∈ NO_BROWSER · BROWSER_START_FAILED · BROWSER_CLOSED."""

    def __init__(self, reason: str, message: str = "") -> None:
        super().__init__(message or reason)
        self.reason = reason


class ReadFailureError(Exception):
    """P1: 화면 항목을 읽지 못함. field = 항목 이름 (화면 문구용), found_headers = 그때 표의 머리 글자."""

    def __init__(
        self, field: str, selector: str = "", found_headers: tuple[str, ...] = (), hint: str = ""
    ) -> None:
        super().__init__(f"{field} 항목을 읽지 못했습니다")
        self.field = field
        self.selector = selector
        self.found_headers = found_headers
        self.hint = (
            hint  # 실패 단서 (정해진 낱말만: TIMEOUT · COVERED · DETACHED · BLOCKED 등, 화면 글자 없음)
        )


@dataclass(frozen=True)
class RawTable:
    """화면 표 1개의 글자. headers = 머리 줄들 (없으면 빈 튜플), rows = 본문 줄들."""

    headers: tuple[tuple[str, ...], ...] = ()
    rows: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class RawTables:
    """계좌잔고 퇴직연금 탭에서 읽은 글자 묶음. account_labels 는 계좌유형만 (계좌번호 없음, KNP-08).

    DC 계좌가 정확히 1개가 아니면 세션은 계좌를 고르지 않고 account_labels 만 채워 돌려줌.
    """

    account_labels: tuple[str, ...]
    read_at: datetime
    products: RawTable = field(default_factory=RawTable)
    summary: RawTable = field(default_factory=RawTable)
    cash: RawTable = field(default_factory=RawTable)


class BrokerSession(Protocol):
    async def is_logged_in(self) -> bool:
        """로그인 표시가 화면에 있는지 (BR-LOGIN-04)."""
        ...

    async def wait_closed(self) -> None:
        """브라우저 창 · 연결이 닫히면 끝남."""
        ...

    async def read_dc_balance(self, progress: ProgressFn) -> RawTables:
        """계좌잔고 → DC 계좌 → 조회 → 퇴직연금 탭의 표 3개. 오류: ReadFailureError."""
        ...

    async def close(self) -> None:
        """연결만 끊음 — 창은 열어 둠 (BR-LOGIN-06)."""
        ...


class BrokerageCollectorPort(Protocol):
    """P1 — U2 가 Playwright 로 구현. 오류: BrowserUnavailableError."""

    async def open_login(self) -> BrokerSession: ...


# ---------- P3 종목 목록 ----------


class SourceUnavailableError(Exception):
    """P3: 종목 목록을 받지 못함. reason ∈ NO_KEY · NETWORK · API · FORMAT."""

    def __init__(self, reason: str, message: str = "") -> None:
        super().__init__(message or reason)
        self.reason = reason
        self.code = reason  # JobRunner 가 오류 코드로 씀


@dataclass(frozen=True)
class ListedInstrument:
    """출처 (공공데이터포털) 의 종목 1줄. type: "ETF" · "BOND". code 는 원래 코드 (표준화 전)."""

    code: str
    name: str
    type: str
    isin: str | None = None
    underlying_index: str | None = None
    close_price: int | None = None
    price_date: date | None = None
    change_rate: Decimal | None = None  # 등락률 % (ETF)
    net_assets: int | None = None  # 순자산총액 원 (ETF)
    yield_rate: Decimal | None = None  # 수익률 % (국채)
    maturity: str | None = None  # 만기 YYYY-MM (국채, 종목명에서)


class InstrumentSourcePort(Protocol):
    """P3 — U3 가 공공데이터포털 (금융위원회 OpenAPI) 로 구현. 전부 받거나 예외 (BR-CAT-02)."""

    async def fetch_listed(self, progress: ProgressFn) -> list[ListedInstrument]: ...
