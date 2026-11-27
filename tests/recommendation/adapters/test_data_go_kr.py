"""공공데이터포털 클라이언트 — httpx.MockTransport 로 가짜 응답 (외부 호출 없음, RNP-19 · 20)."""

from __future__ import annotations

import json
import logging
from datetime import date

import httpx
import pytest

from pension_manager.core.adapters.logging_setup import setup_logging
from pension_manager.core.ports.external import SourceUnavailableError
from pension_manager.recommendation.adapters.data_go_kr import (
    BOND_URL,
    ETF_URL,
    DataGoKrClient,
    maturity_from_name,
)
from tests.fakes.llm import FakeTimer

KEY = "abcdef0123456789secretkeyvalue"
TODAY = date(2026, 11, 27)

ETF_ITEMS = [
    {
        "basDt": "20261126",
        "srtnCd": "069500",
        "isinCd": "KR7069500007",
        "itmsNm": "KODEX 200",
        "clpr": "50000",
        "fltRt": "0.52",
        "nPptTotAmt": "6000000000000",
        "bssIdxIdxNm": "코스피 200",
    },
    {
        "basDt": "20261126",
        "srtnCd": "122630",
        "isinCd": "KR7122630007",
        "itmsNm": "KODEX 레버리지",
        "clpr": "20000",
        "fltRt": "1.1",
        "nPptTotAmt": "2000000000000",
        "bssIdxIdxNm": "코스피 200",
    },
]
BOND_ITEMS = [
    {
        "basDt": "20261126",
        "isinCd": "KR1035010A12",
        "itmsNm": "국고02750-2706(22-4)",
        "clprPrc": "9950.5",
        "clprBnfRt": "2.85",
    },
    {
        "basDt": "20261126",
        "isinCd": "KR6012341234",
        "itmsNm": "국민주택1종25-11",
        "clprPrc": "9000",
        "clprBnfRt": "3.0",
    },
]


def ok(items, total=None):
    body = {
        "numOfRows": 1000,
        "pageNo": 1,
        "totalCount": len(items) if total is None else total,
        "items": {"item": items} if items else "",
    }
    return httpx.Response(
        200, json={"response": {"header": {"resultCode": "00", "resultMsg": "NORMAL"}, "body": body}}
    )


def client(handler, timer=None):
    return DataGoKrClient(
        KEY, today=lambda: TODAY, timer=timer or FakeTimer(), transport=httpx.MockTransport(handler)
    )


def portal(etf_by_day=None, bonds=BOND_ITEMS, calls=None):
    etf_by_day = etf_by_day or {"20261126": ETF_ITEMS}

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        day = request.url.params["basDt"]
        if str(request.url).startswith(ETF_URL):
            return ok(etf_by_day.get(day, []))
        if str(request.url).startswith(BOND_URL):
            return ok(bonds)
        return httpx.Response(404)

    return handler


async def test_fetch_listed_base_date_and_fields_rnfr_rel_09():
    calls: list[httpx.Request] = []
    stages: list[str] = []
    listed = await client(portal(calls=calls)).fetch_listed(stages.append)
    days = [r.url.params["basDt"] for r in calls]
    assert days[:2] == ["20261127", "20261126"]  # 오늘 자료 없음 → 하루 전
    by_code = {x.code: x for x in listed}
    assert set(by_code) == {"069500", "122630", "KR1035010A12"}  # 국민주택채권은 뺌
    etf = by_code["069500"]
    assert (etf.close_price, str(etf.change_rate), etf.net_assets, etf.underlying_index) == (
        50000,
        "0.52",
        6_000_000_000_000,
        "코스피 200",
    )
    assert etf.price_date == date(2026, 11, 26) and etf.type == "ETF"
    bond = by_code["KR1035010A12"]
    assert (bond.close_price, str(bond.yield_rate), bond.maturity, bond.type) == (
        9951,
        "2.85",
        "2027-06",
        "BOND",
    )
    assert calls[0].url.params["resultType"] == "json" and calls[1].url.params["numOfRows"] == "1"
    assert any("ETF 1/1 페이지" in s for s in stages) and any("채권 1/1 페이지" in s for s in stages)


async def test_paging_1000_rows():
    many = [dict(ETF_ITEMS[0], srtnCd=f"{100000 + i}", itmsNm=f"ETF {i}") for i in range(1500)]

    def handler(request):
        page = int(request.url.params["pageNo"])
        rows = int(request.url.params["numOfRows"])
        if str(request.url).startswith(ETF_URL):
            chunk = many[(page - 1) * rows : page * rows]
            return ok(chunk, total=len(many))
        return ok(BOND_ITEMS)

    listed = await client(handler).fetch_listed(lambda s: None)
    assert sum(1 for x in listed if x.type == "ETF") == 1500


async def test_no_data_10_days():
    with pytest.raises(SourceUnavailableError) as e:
        await client(portal(etf_by_day={"20261101": ETF_ITEMS})).fetch_listed(lambda s: None)
    assert e.value.reason == "API" and "10일" in str(e.value)


async def test_key_not_registered_403_message_without_key():
    def handler(request):
        return httpx.Response(
            403,
            text=json.dumps(
                {
                    "OpenAPI_ServiceResponse": {
                        "cmmMsgHeader": {
                            "errMsg": "SERVICE_KEY_IS_NOT_REGISTERED_ERROR",
                            "returnReasonCode": "30",
                        }
                    }
                }
            ),
        )

    with pytest.raises(SourceUnavailableError) as e:
        await client(handler).fetch_listed(lambda s: None)
    assert e.value.reason == "API" and "활용 신청" in str(e.value) and KEY not in str(e.value)


async def test_server_error_retried_twice_then_api():
    timer = FakeTimer()
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(SourceUnavailableError) as e:
        await client(handler, timer).fetch_listed(lambda s: None)
    assert e.value.reason == "API" and len(calls) == 3 and timer.sleeps == [2.0, 6.0]


async def test_network_error_then_success():
    state = {"n": 0}
    inner = portal()

    def handler(request):
        state["n"] += 1
        if state["n"] == 1:
            raise httpx.ConnectError("boom", request=request)
        return inner(request)

    listed = await client(handler).fetch_listed(lambda s: None)
    assert listed


async def test_network_error_exhausted():
    def handler(request):
        raise httpx.ConnectTimeout("slow", request=request)

    with pytest.raises(SourceUnavailableError) as e:
        await client(handler).fetch_listed(lambda s: None)
    assert e.value.reason == "NETWORK" and KEY not in str(e.value)


async def test_broken_json_format():
    with pytest.raises(SourceUnavailableError) as e:
        await client(lambda r: httpx.Response(200, text="<xml>")).fetch_listed(lambda s: None)
    assert e.value.reason == "FORMAT"


async def test_result_code_error():
    def handler(request):
        return httpx.Response(
            200, json={"response": {"header": {"resultCode": "22", "resultMsg": "LIMIT"}, "body": {}}}
        )

    with pytest.raises(SourceUnavailableError) as e:
        await client(handler).fetch_listed(lambda s: None)
    assert "코드 22" in str(e.value)


async def test_empty_bonds_is_error_br_cat_02():
    with pytest.raises(SourceUnavailableError):
        await client(portal(bonds=[BOND_ITEMS[1]])).fetch_listed(lambda s: None)


async def test_key_never_logged_rnp_12(tmp_path):
    """RNFR-SEC-03: httpx 로그를 켜 둬도 파일에 인증키가 없음 (요청 주소 로그는 WARNING 으로 끔)."""
    setup_logging(tmp_path / "logs", [KEY])
    assert logging.getLogger("httpx").level == logging.WARNING  # 요청 주소 (키 포함) 로그 끔
    try:
        await client(portal()).fetch_listed(lambda s: None)
    finally:
        setup_logging(None)
    text = "".join(p.read_text("utf-8") for p in (tmp_path / "logs").glob("*.log*"))
    assert KEY not in text


@pytest.mark.parametrize(("name", "maturity"), [("국고02750-2706(22-4)", "2027-06"), ("국고채권", None)])
def test_maturity_from_name(name, maturity):
    assert maturity_from_name(name) == maturity


def test_key_hidden_in_repr_rnp_12():
    """오류 화면 (traceback 의 인자 표시) 에 인증키가 찍히지 않음."""
    c = DataGoKrClient(KEY, today=lambda: TODAY)
    assert KEY not in repr(c._key) and KEY not in repr({"serviceKey": c._key}) and str(c._key) == KEY
