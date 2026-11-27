"""U3 화면 테스트 — US-09 ~ US-14 화면 AC (TestClient, 가짜 LLM · 포털)."""

from __future__ import annotations

from decimal import Decimal

from pension_manager.app import create_app
from pension_manager.core.domain.models import Kind, Risk, SourceLink, TargetPortfolio, WeightLine
from pension_manager.core.ports.external import LlmUnavailableError, RawLine, RawRecommendation
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0
from tests.fakes.instruments import FakeInstrumentSource
from tests.fakes.llm import FakeLlm, auth_error, good_raw, leverage_raw
from tests.recommendation.web.conftest import (
    BASE,
    FORM,
    make_settings,
    start_recommendation,
    u3,
    wait_job,
    wire,
)

SRC = [SourceLink("시장 동향", "https://news.example/a")]


def test_nav_and_no_key_us_09_ac1_ac3(client, app):
    wire(app, key_set=False)
    html = client.get("/recommend").text
    assert 'data-testid="nav-recommend-link" href' not in html  # 링크 순서와 무관하게 아래로 확인
    assert 'href="/recommend" data-testid="nav-recommend-link"' in html
    assert 'href="/portfolio" data-testid="nav-portfolio-link"' in html
    assert 'href="/settings" data-testid="nav-settings-link"' in html
    assert "Gemini API 키가 설정되지 않았습니다" in html and "GEMINI_API_KEY" in html
    assert 'data-testid="recommend-submit-button" disabled' in html
    assert 'data-testid="recommend-manual-entry-button"' in html  # 직접 입력은 항상 (US-14-AC3)


def test_key_set_status_and_gemini_notice_us_10_ac4(client, app):
    wire(app)
    html = client.get("/recommend").text
    assert "LLM 사용 가능 (키 설정됨) — Gemini · gemini-4-hydrogen" in html
    assert "Google 이 제품 개선에 사용할 수 있습니다" in html
    assert (
        'data-testid="recommend-submit-button" >' in html or 'data-testid="recommend-submit-button">' in html
    )
    assert "삼성증권 매수 가능 목록 미확인 (규칙 추정)" in html  # BR-MSG-03


def test_claude_notice_and_cost_range(client, app):
    wire(app, FakeLlm(provider="claude", model="claude-opus-5-5", web=True))
    html = client.get("/recommend").text
    assert "입력 내용은 외부 LLM (Claude) 으로 전송됩니다" in html and "1회 예상 비용 약 $0." in html


def test_empty_catalog_blocks_br_cat_05(client, app):
    wire(app, catalog=False)
    html = client.get("/recommend").text
    assert "먼저 종목 목록을 갱신하세요" in html and 'data-testid="recommend-submit-button" disabled' in html


def test_condition_violation_400_us_10_ac2(client, app):
    llm = wire(app)
    r = client.post("/recommend", data=FORM | {"target_risk_pct": "75"})
    assert r.status_code == 400 and "0 ~ 70% 사이로 입력하세요" in r.text and llm.sessions == []


def test_account_like_blocked(client, app):
    llm = wire(app)
    r = client.post("/recommend", data=FORM | {"free_text": "계좌 12345678"})
    assert r.status_code == 400 and "계좌번호로 보이는 내용" in r.text and llm.sessions == []


def test_recommend_flow_and_result_page_us_10_ac1_us_11(client, app):
    """US-10-AC1 · US-11, RNFR-USA-03 · 04 (NFR-8 참고용 · 근거 표시): 추천 요청 → 결과 화면."""
    wire(app, FakeLlm([leverage_raw(), good_raw()]))
    record_id = start_recommendation(client, app)
    r = client.get(f"/recommend/job/{u3(app).rec.record(record_id).job_id}", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/recommend/{record_id}"
    html = client.get(f"/recommend/{record_id}").text
    assert (
        'data-testid="recommend-disclaimer"' in html and "AI 추천은 참고용이며 투자 권유가 아닙니다" in html
    )
    assert (
        'data-testid="recommend-row-069500"' in html
        and 'data-testid="recommend-weight-069500">40.00%' in html
    )
    assert "규칙 통과 (시도 2/3)" in html
    assert "근거 데이터: 공공데이터포털 (기준일 2026-11-26)" in html
    assert "오늘 요청 2회" in html and "예상 비용" not in html
    assert 'data-testid="recommend-sources"' not in html  # Gemini 는 웹 출처 영역 없음
    assert "잔고가 없어 현재 보유와 비교할 수 없습니다" in html
    assert 'data-testid="recommend-edit-button"' in html
    page = client.get("/recommend").text
    assert f'data-testid="recommend-history-row-{record_id}"' in page and 'value="60.00"' in page  # BR-REQ-07


def test_claude_sources_new_tab_and_cost(client, app):
    wire(app, FakeLlm([good_raw(SRC)], provider="claude", model="claude-opus-5-5", web=True))
    record_id = start_recommendation(client, app)
    html = client.get(f"/recommend/{record_id}").text
    assert 'href="https://news.example/a" target="_blank" rel="noopener noreferrer"' in html
    assert 'data-testid="recommend-source-link-1"' in html and 'data-testid="recommend-cost">$' in html


def test_violations_shown_us_12_ac5(client, app):
    wire(app, FakeLlm([leverage_raw(), leverage_raw(), leverage_raw()]))
    record_id = start_recommendation(client, app)
    html = client.get(f"/recommend/{record_id}").text
    assert "3번 시도 후에도 위반이 남음" in html and 'data-testid="recommend-violation-list"' in html
    assert "레버리지 ETF KODEX 레버리지 (122630) 는 DC 매수 불가" in html and "row-error" in html


def test_failure_fallback_manual_us_14_ac1_ac3(client, app):
    wire(app, FakeLlm([auth_error()]))
    record_id = start_recommendation(client, app)
    html = client.get(f"/recommend/{record_id}").text
    assert (
        "Gemini API 키가 올바르지 않습니다" in html and 'data-testid="recommend-manual-entry-button"' in html
    )
    assert 'data-testid="recommend-edit-button"' not in html
    assert client.get(f"/portfolio/edit?from={record_id}", follow_redirects=False).status_code == 303


def test_failure_with_confirmed_target_fallback(client, app):
    wire(app, FakeLlm([auth_error()]))
    tp = TargetPortfolio(
        (WeightLine("069500", "KODEX 200", Decimal(95), Risk.RISK, Kind.ETF, "국내주식 ETF"),),
        Decimal(5),
        confirmed_at=T0,
    )
    u3(app).tp.repo.confirm(tp, [])
    html = client.get(f"/recommend/{start_recommendation(client, app)}").text
    assert "2026-11-26 확정 포트폴리오를 계속 사용합니다" in html


def test_script_escaped_rnfr_sec_09(client, app):
    raw = good_raw()
    evil = RawRecommendation(
        lines=(RawLine("069500", "x", "40", "RISKY", "<script>alert(1)</script>"), *raw.lines[1:]),
        cash_weight="5",
        strategy_summary="<b>요약</b>",
        usage=raw.usage,
    )
    wire(app, FakeLlm([evil]))
    html = client.get(f"/recommend/{start_recommendation(client, app)}").text
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html and "<b>요약</b>" not in html


def _confirm_form(record_id="", origin="MANUAL", cash="5", weights=("40", "20", "35")):
    return {
        "origin": origin,
        "record_id": str(record_id),
        "code": ["069500", "360750", "KR1035010A12"],
        "weight": list(weights),
        "asset_class_id": ["1", "2", "5"],
        "risk": ["RISK", "RISK", "SAFE"],
        "cash": cash,
    }


def test_edit_recheck_confirm_us_13(client, app):
    wire(app, FakeLlm([good_raw()]))
    record_id = start_recommendation(client, app)
    html = client.get(f"/portfolio/edit?from={record_id}").text
    for testid in (
        "draft-row-069500",
        "draft-weight-069500-input",
        "draft-class-069500-select",
        "draft-risk-069500-select",
        "draft-remove-069500-button",
        "draft-cash-input",
        "instrument-search-input",
        "draft-total-value",
        "portfolio-confirm-button",
    ):
        assert f'data-testid="{testid}"' in html
    check = client.post("/portfolio/draft/recheck", data=_confirm_form(record_id, "RECOMMEND", cash="4")).text
    assert (
        "비중 합계 99.00% ≠ 100%" in check
        and 'data-testid="portfolio-confirm-button"\n          disabled' in check
    )
    bad = client.post("/portfolio/confirm", data=_confirm_form(record_id, "RECOMMEND", cash="4"))
    assert bad.status_code == 400 and "비중 합계 99.00% ≠ 100%" in bad.text  # US-13-AC3
    risky = client.post("/portfolio/confirm", data=_confirm_form(weights=("51", "20", "29"), cash="0"))
    assert risky.status_code == 400 and "위험자산 71.00% &gt; 70%" in risky.text  # US-13-AC4
    ok = client.post("/portfolio/confirm", data=_confirm_form(record_id, "RECOMMEND"), follow_redirects=False)
    assert ok.status_code == 303 and ok.headers["location"] == "/portfolio"  # US-13-AC2
    page = client.get("/portfolio").text
    assert (
        'data-testid="portfolio-row-069500"' in page and 'data-testid="portfolio-origin-badge">추천' in page
    )
    assert 'data-testid="portfolio-confirmed-at"' in page and "국내 대표 지수" in page


def test_manual_cash_only_and_history_us_13_ac6(client, app):
    wire(app, key_set=False)
    assert 'data-testid="portfolio-empty-text"' in client.get("/portfolio").text
    assert 'data-testid="draft-cash-input"' in client.get("/portfolio/edit?manual=1").text
    for cash in ("100", "100"):
        form = {"origin": "MANUAL", "record_id": "", "cash": cash}
        assert client.post("/portfolio/confirm", data=form, follow_redirects=False).status_code == 303
    page = client.get("/portfolio").text
    assert 'data-testid="portfolio-history-row-1"' in page and 'data-testid="portfolio-history-row-2"' in page
    assert "이력 (읽기 전용)" in client.get("/portfolio/1").text
    assert client.get("/portfolio/99").status_code == 404


def test_search_and_add_row_us_13_ac5(client, app):
    wire(app)
    html = client.get("/instruments/search", params={"q": "KODEX"}).text
    assert 'data-testid="instrument-search-result-069500"' in html and "122630" not in html
    row = client.get("/portfolio/draft/row", params={"code": "360750"})
    assert row.status_code == 200 and 'data-testid="draft-row-360750"' in row.text
    assert client.get("/portfolio/draft/row", params={"code": "122630"}).status_code == 404


def test_settings_check_and_refresh(client, app):
    wire(app, FakeLlm(check_error=LlmUnavailableError("AUTH")), source=FakeInstrumentSource(), catalog=False)
    html = client.get("/settings").text
    assert (
        'data-testid="settings-llm-status"' in html
        and 'data-testid="settings-catalog-key-status">인증키: 설정됨' in html
    )
    result = client.post("/settings/llm-check").text
    assert (
        "Gemini API 키가 올바르지 않습니다" in result and 'data-testid="settings-llm-check-result"' in result
    )
    job_html = client.post("/instruments/refresh").text
    job_id = job_html.split('data-testid="job-status-')[1].split('"')[0]
    wait_job(client, job_id)
    page = client.get("/settings").text
    assert "ETF 6개 · 국채 1개 · 매수 가능 5개" in page and "규칙 추정" in page


def test_settings_no_catalog_key_br_fb_04(client, app):
    wire(app, source=None)
    html = client.get("/settings").text
    assert "공공데이터포털 인증키가 설정되지 않았습니다" in html and "PM_DATA_GO_KR_KEY" in html
    assert 'data-testid="settings-catalog-refresh-button" disabled' in html
    assert client.post("/instruments/refresh").status_code == 400


def test_job_cancel_route(client, app):
    wire(app, FakeLlm(["BLOCK"]))
    client.post("/recommend", data=FORM, follow_redirects=False)
    with u3(app).rec.jobs.repo.db.connection() as conn:
        job_id = conn.execute("SELECT id FROM job ORDER BY rowid DESC").fetchone()[0]
    assert 'data-testid="job-cancel-button"' in client.get("/recommend").text
    html = client.post(f"/jobs/{job_id}/cancel").text
    assert "취소됨" in html


def test_keys_never_in_pages_and_no_calls_at_start_us_09_ac2(tmp_path, monkeypatch):
    """BR-PRIV-03 · BR-FB-03: 화면에 키 값 없음, 시작 · 화면 조회 때 외부 호출 없음."""
    monkeypatch.chdir(tmp_path)
    calls = []

    async def no_call(*a, **k):
        calls.append(1)
        raise AssertionError("외부 호출")

    monkeypatch.setattr("pension_manager.recommendation.adapters.llm.gemini.GeminiRecommender.check", no_call)
    monkeypatch.setattr(
        "pension_manager.recommendation.adapters.data_go_kr.DataGoKrClient.fetch_listed", no_call
    )
    settings = make_settings(
        tmp_path, gemini_api_key="SECRET-GEM-KEY-1", data_go_kr_key="SECRET-PORTAL-KEY-2"
    )
    from fastapi.testclient import TestClient

    with TestClient(create_app(settings, FixedClock()), base_url=BASE, headers={"Origin": BASE}) as c:
        pages = [
            c.get(p).text for p in ("/", "/recommend", "/settings", "/portfolio", "/portfolio/edit?manual=1")
        ]
    assert calls == []
    for html in pages:
        assert "SECRET-GEM-KEY-1" not in html and "SECRET-PORTAL-KEY-2" not in html
    assert "LLM 사용 가능 (키 설정됨)" in pages[1] and "인증키: 설정됨" in pages[2]
