"""공공데이터포털 클라이언트 (RLC-10, C16 · P3 구현) — 금융위원회 증권상품시세 (ETF) · 채권시세 (국채).

- 기준일 탐색: 오늘 (한국 시간) 부터 하루씩 거슬러 최대 10일 (RNFR-REL-09)
- 1,000건씩 페이지 조회를 차례로, 요청당 30초, 일시 오류는 2번 재시도 (2초 → 6초)
- 전부 받거나 예외 (BR-CAT-02)
- 인증키는 요청 주소에 들어가므로 주소 · 응답 원문을 예외 · 로그에 넣지 않음 (RNP-12)
- 필드 이름은 공식 명세 기준 (인증키 승인 전이라 실제 응답 미확인, NFR Design Q6 A) — FIELDS 한 곳만 고치면 됨
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

import httpx

from pension_manager.core.ports.external import ListedInstrument, ProgressFn, SourceUnavailableError
from pension_manager.recommendation.domain.catalog import is_gov_bond_name
from pension_manager.recommendation.services.retry import SystemTimer, Timer

BASE_URL = "https://apis.data.go.kr/1160100"
ETF_URL = f"{BASE_URL}/GetSecuritiesProductInfoService_V2/getETFPriceInfo_V2"
BOND_URL = f"{BASE_URL}/GetBondSecuritiesInfoService_V2/getBondPriceInfo_V2"
PAGE_SIZE = 1000
REQUEST_TIMEOUT_S = 30.0
RETRY_WAITS_S = (2.0, 6.0)
LOOKBACK_DAYS = 10

# 공식 명세의 응답 필드 (RNP-08). 실제 응답이 다르면 여기만 고침
FIELDS = {
    "ETF": {
        "code": "srtnCd",
        "isin": "isinCd",
        "name": "itmsNm",
        "close": "clpr",
        "date": "basDt",
        "change_rate": "fltRt",
        "net_assets": "nPptTotAmt",
        "index": "bssIdxIdxNm",
    },
    "BOND": {
        "isin": "isinCd",
        "name": "itmsNm",
        "close": "clprPrc",
        "date": "basDt",
        "yield_rate": "clprBnfRt",
    },
}
KEY_NOT_REGISTERED = "SERVICE_KEY_IS_NOT_REGISTERED"
KEY_MESSAGE = "공공데이터포털 인증키가 등록되지 않았습니다 (포털의 활용 신청 승인 · 인증키를 확인하세요)"
_MATURITY = re.compile(r"-(\d{2})(\d{2})")


class _HiddenKey(str):
    """요청 주소에 넣을 인증키. repr 로는 값이 보이지 않음.

    오류 화면 · traceback 의 인자 표시에 키가 찍히지 않게 (RNP-12).
    """

    def __repr__(self) -> str:
        return "'*****'"


class _Transient(Exception):
    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def _dec(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).replace(",", "").strip())
    except InvalidOperation:
        return None


def _int(value: Any) -> int | None:
    d = _dec(value)
    return None if d is None else int(d.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _date(value: Any) -> date | None:
    text = str(value or "")
    if not re.fullmatch(r"\d{8}", text):
        return None
    return date(int(text[:4]), int(text[4:6]), int(text[6:]))


def maturity_from_name(name: str) -> str | None:
    """국고채 이름의 만기 표기 (예: 국고02750-2706(22-4) → 2027-06)."""
    m = _MATURITY.search(name)
    return f"20{m.group(1)}-{m.group(2)}" if m else None


def parse_etf(item: dict[str, Any]) -> ListedInstrument | None:
    f = FIELDS["ETF"]
    code, name = str(item.get(f["code"]) or "").strip(), str(item.get(f["name"]) or "").strip()
    if not code or not name:
        return None
    return ListedInstrument(
        code=code,
        name=name,
        type="ETF",
        isin=str(item.get(f["isin"]) or "") or None,
        underlying_index=str(item.get(f["index"]) or "").strip() or None,
        close_price=_int(item.get(f["close"])),
        price_date=_date(item.get(f["date"])),
        change_rate=_dec(item.get(f["change_rate"])),
        net_assets=_int(item.get(f["net_assets"])),
    )


def parse_bond(item: dict[str, Any]) -> ListedInstrument | None:
    """국채 (이름이 '국고' 로 시작) 만. 종가는 액면 10,000원당 (원 단위로 반올림)."""
    f = FIELDS["BOND"]
    isin, name = str(item.get(f["isin"]) or "").strip(), str(item.get(f["name"]) or "").strip()
    if not isin or not is_gov_bond_name(name):
        return None
    return ListedInstrument(
        code=isin,
        name=name,
        type="BOND",
        isin=isin,
        close_price=_int(item.get(f["close"])),
        price_date=_date(item.get(f["date"])),
        yield_rate=_dec(item.get(f["yield_rate"])),
        maturity=maturity_from_name(name),
    )


def _items(body: dict[str, Any]) -> list[dict[str, Any]]:
    items = body.get("items")
    if not items:
        return []
    item = items.get("item") if isinstance(items, dict) else None
    if item is None:
        return []
    return item if isinstance(item, list) else [item]


class DataGoKrClient:
    """P3 InstrumentSourcePort 구현."""

    def __init__(
        self,
        service_key: str,
        *,
        today: Callable[[], date],
        timer: Timer | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._key = _HiddenKey(service_key)
        self._today = today
        self._timer = timer or SystemTimer()
        self._transport = transport

    async def fetch_listed(self, progress: ProgressFn) -> list[ListedInstrument]:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_S, transport=self._transport) as client:
            base_day = await self._find_base_date(client)
            etf_rows = await self._all_pages(client, ETF_URL, base_day, "ETF", progress)
            bond_rows = await self._all_pages(client, BOND_URL, base_day, "채권", progress)
        etfs = [x for x in (parse_etf(r) for r in etf_rows) if x]
        bonds = [x for x in (parse_bond(r) for r in bond_rows) if x]
        if not etfs or not bonds:
            raise SourceUnavailableError(
                "API", f"{base_day.isoformat()} 기준 ETF · 국채 시세 자료가 비어 있습니다"
            )
        return etfs + bonds

    async def _find_base_date(self, client: httpx.AsyncClient) -> date:
        """RNFR-REL-09: 자료가 있는 가장 최근 날짜 (ETF 기준)."""
        today = self._today()
        for back in range(LOOKBACK_DAYS):
            day = today - timedelta(days=back)
            body = await self._get(client, ETF_URL, day, page=1, rows=1)
            if int(body.get("totalCount") or 0) > 0:
                return day
        raise SourceUnavailableError("API", f"최근 {LOOKBACK_DAYS}일 안에 시세 자료가 없습니다")

    async def _all_pages(
        self, client: httpx.AsyncClient, url: str, day: date, label: str, progress: ProgressFn
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        page, pages = 1, 1
        while page <= pages:
            body = await self._get(client, url, day, page=page, rows=PAGE_SIZE)
            total = int(body.get("totalCount") or 0)
            pages = max(1, math.ceil(total / PAGE_SIZE))
            rows += _items(body)
            progress(f"{label} {page}/{pages} 페이지 받는 중 (기준일 {day.isoformat()})")
            page += 1
        return rows

    async def _get(self, client: httpx.AsyncClient, url: str, day: date, *, page: int, rows: int) -> dict:
        params = {
            "serviceKey": self._key,
            "resultType": "json",
            "numOfRows": rows,
            "pageNo": page,
            "basDt": day.strftime("%Y%m%d"),
        }
        for attempt in range(len(RETRY_WAITS_S) + 1):
            try:
                return await self._get_once(client, url, params)
            except _Transient as exc:
                if attempt == len(RETRY_WAITS_S):
                    raise SourceUnavailableError(exc.reason, str(exc)) from None
                await self._timer.sleep(RETRY_WAITS_S[attempt])
        raise AssertionError("unreachable")

    async def _get_once(self, client: httpx.AsyncClient, url: str, params: dict) -> dict:
        try:
            response = await client.get(url, params=params)
        except httpx.TimeoutException:
            raise _Transient("NETWORK", "공공데이터포털 응답 시간 초과") from None
        except httpx.TransportError:
            raise _Transient("NETWORK", "공공데이터포털에 연결할 수 없습니다") from None
        text = response.text
        if KEY_NOT_REGISTERED in text:
            raise SourceUnavailableError("API", KEY_MESSAGE)
        if response.status_code >= 500:
            raise _Transient("API", f"공공데이터포털 서버 오류 (HTTP {response.status_code})")
        if response.status_code != 200:
            raise SourceUnavailableError("API", f"공공데이터포털 요청 거부 (HTTP {response.status_code})")
        try:
            data = response.json()
            header = data["response"]["header"]
            body = data["response"]["body"]
        except (ValueError, KeyError, TypeError):
            raise SourceUnavailableError("FORMAT", "공공데이터포털 응답 형식 오류") from None
        if str(header.get("resultCode")) != "00":
            raise SourceUnavailableError("API", f"공공데이터포털 오류 (코드 {header.get('resultCode')})")
        return body
