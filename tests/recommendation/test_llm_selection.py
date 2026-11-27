"""CR-1 — LLM 제공자 · 모델을 설정 화면에서 선택 (US-09-AC4 ~ AC6, BR-LLM-01 ~ 06).

모델 목록 (도메인), 선택 저장 (저장소 · 스키마 버전 2), 어댑터 고르기 (RecommenderSelector), 서비스, 화면.
외부 호출 없음: 어댑터를 만드는 함수 (`build`) 를 가짜로 바꿔 끼운다.
"""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from pension_manager.app import create_app
from pension_manager.core.adapters.db import Database
from pension_manager.core.adapters.schema import SchemaMigrator
from pension_manager.core.adapters.settings import DEFAULT_LLM_MODELS, Settings
from pension_manager.core.domain.models import JobStatus
from pension_manager.recommendation.adapters.llm.factory import NoKeyRecommender, RecommenderSelector
from pension_manager.recommendation.adapters.repositories import SqliteLlmSelectionRepository, register_schema
from pension_manager.recommendation.domain import llm_models
from pension_manager.recommendation.domain import messages as msg
from pension_manager.recommendation.domain.llm_models import LlmSelection, clean_model_name
from pension_manager.recommendation.domain.usage import CLAUDE_PRICES
from pension_manager.recommendation.services.recommendation import RecommendationService
from tests.fakes.clock import FixedClock
from tests.fakes.data import T0
from tests.fakes.llm import FakeLlm, FakeTimer, good_raw
from tests.recommendation.conftest import FORM, build_u3
from tests.recommendation.web.conftest import BASE, make_settings, start_recommendation, u3, wire

# ---------- 모델 목록 (RLC-14) ----------


def test_model_catalog_matches_settings_defaults_and_price_table():
    """기본 모델은 U1 Settings 와 같고, 목록의 Claude 모델은 모두 가격표에 있음 (예상 비용 표시)."""
    assert llm_models.DEFAULT_MODELS == DEFAULT_LLM_MODELS
    assert set(llm_models.PROVIDERS) == set(msg.PROVIDER_LABELS) == {"gemini", "claude"}
    for provider in llm_models.PROVIDERS:
        models = [o.model for o in llm_models.options_for(provider)]
        assert llm_models.DEFAULT_MODELS[provider] in models and len(models) == len(set(models))
        for option in llm_models.options_for(provider):
            assert option.label and option.note and clean_model_name(option.model) == option.model
    assert {o.model for o in llm_models.options_for("claude")} <= set(CLAUDE_PRICES)
    assert [o.model for o in llm_models.options_for("claude")] == [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]


def test_web_search_follows_provider():
    """BR-LLM-03: Claude = 웹 검색 지원, Gemini = 미지원 (직접 적은 모델도 제공자를 따름)."""
    assert llm_models.supports_web_search("claude") and not llm_models.supports_web_search("gemini")
    assert not llm_models.supports_web_search("other")
    assert NoKeyRecommender("claude", "anything").supports_web_search
    assert not NoKeyRecommender("gemini", "anything").supports_web_search


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("claude-opus-5-5", "claude-opus-5-5"),
        ("  gemini-4-hydrogen ", "gemini-4-hydrogen"),
        ("models_v1.2-beta", "models_v1.2-beta"),
        ("a" * 80, "a" * 80),
        ("a" * 81, None),
        ("", None),
        ("-leading", None),
        ("has space", None),
        ("모델", None),
        ("<script>alert(1)</script>", None),
        ("a/b", None),
        ("claude:opus", None),
    ],
)
def test_model_name_format(text, expected):
    """BR-LLM-02."""
    assert clean_model_name(text) == expected


# ---------- 선택 저장 (RLC-13, 스키마 버전 2) ----------


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "data" / "pension.db")
    migrator = SchemaMigrator(database)
    migrator.register_core()
    register_schema(migrator)
    assert migrator.apply()[-1] == ("recommendation", 2)
    return database


def test_selection_repository_roundtrip_and_overwrite(db):
    repo = SqliteLlmSelectionRepository(db)
    assert repo.get() is None
    saved = repo.save("claude", "claude-sonnet-5-5", T0)
    assert saved == LlmSelection("claude", "claude-sonnet-5-5", T0) == repo.get()
    repo.save("gemini", "gemini-4-hydrogen", T0)
    assert repo.get().provider == "gemini"
    with db.connection() as conn:
        rows = conn.execute("SELECT name, value FROM app_setting ORDER BY name").fetchall()
    assert [(r["name"], r["value"]) for r in rows] == [
        ("llm_model", "gemini-4-hydrogen"),
        ("llm_provider", "gemini"),
    ]


def test_selection_repository_incomplete_rows_mean_none(db):
    with db.transaction() as conn:
        conn.execute(
            "INSERT INTO app_setting (name, value, updated_at) VALUES ('llm_provider', 'claude', 'x')"
        )
    assert SqliteLlmSelectionRepository(db).get() is None


def test_version_1_database_is_upgraded_and_keeps_data(tmp_path):
    """RNFR-MNT-08: 이미 쓰던 (버전 1) DB 에서 시작해도 설정 표만 더해지고 기존 데이터는 그대로."""
    database = Database(tmp_path / "data" / "pension.db")
    old = SchemaMigrator(database)
    old.register_core()
    v1 = old._scripts  # 버전 1 까지만 등록
    register_schema(old)
    old._scripts["recommendation"] = [x for x in v1["recommendation"] if x[0] == 1]
    assert old.apply()[-1] == ("recommendation", 1)
    with database.transaction() as conn:
        conn.execute(
            "INSERT INTO llm_request_count (day, provider, count) VALUES ('2026-11-27', 'gemini', 7)"
        )
        assert not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'app_setting'").fetchone()

    new = SchemaMigrator(database)
    new.register_core()
    register_schema(new)
    assert new.apply() == [("recommendation", 2)]
    assert new.apply() == []  # 다시 실행해도 한 번만
    with database.connection() as conn:
        assert conn.execute("SELECT count FROM llm_request_count").fetchone()[0] == 7
    assert SqliteLlmSelectionRepository(database).save("claude", "claude-opus-5-5", T0).provider == "claude"


# ---------- 어댑터 고르기 (RLC-03) ----------


def _settings(**kw) -> Settings:
    values = {"gemini_api_key": None, "anthropic_api_key": None, "data_go_kr_key": None} | kw
    return Settings(_env_file=None, open_browser=False, **values)


class Built:
    """`build` 대신 끼우는 가짜: 무엇을 만들었는지 기록."""

    def __init__(self):
        self.calls: list[tuple[str, str, str]] = []

    def __call__(self, provider, model, key):
        self.calls.append((provider, model, key))
        return FakeLlm(provider=provider, model=model, web=provider == "claude", timer=FakeTimer())


def test_selector_uses_env_values_until_something_is_saved(db):
    """BR-LLM-01 · Q4 A: 화면에서 저장하기 전에는 `.env` 처음 값."""
    built = Built()
    settings = _settings(llm_provider="claude", llm_model="claude-haiku-5-5", anthropic_api_key="a-key")
    selector = RecommenderSelector(settings, SqliteLlmSelectionRepository(db), build=built)
    assert selector.selection() == LlmSelection("claude", "claude-haiku-5-5")
    llm, key_set = selector.current()
    assert (llm.provider, llm.model, key_set) == ("claude", "claude-haiku-5-5", True)
    assert RecommenderSelector(_settings(), None, build=built).selection() == LlmSelection(
        "gemini", "gemini-4-hydrogen"
    )


def test_selector_follows_saved_selection_without_restart(db):
    """US-09-AC5: 저장하면 다음 호출부터 새 어댑터.

    같은 선택이면 같은 객체, 고르지 않은 제공자는 만들지 않음.
    """
    built = Built()
    repo = SqliteLlmSelectionRepository(db)
    selector = RecommenderSelector(
        _settings(gemini_api_key="g-key", anthropic_api_key="a-key"), repo, build=built
    )
    first, _ = selector.current()
    assert selector.current()[0] is first and built.calls == [("gemini", "gemini-4-hydrogen", "g-key")]
    repo.save("claude", "claude-sonnet-5-5", T0)
    second, key_set = selector.current()
    assert (second.provider, second.model, key_set) == ("claude", "claude-sonnet-5-5", True)
    assert second.supports_web_search and selector.current()[0] is second
    assert built.calls == [("gemini", "gemini-4-hydrogen", "g-key"), ("claude", "claude-sonnet-5-5", "a-key")]
    repo.save("claude", "my-custom-model", T0)
    assert selector.current()[0].model == "my-custom-model"


def test_selector_without_key_and_with_broken_store(db):
    """US-09-AC6 · RNFR-REL-10: 키 없는 제공자 → 요청하지 않는 어댑터. 저장소가 깨지면 처음 값."""
    built = Built()
    repo = SqliteLlmSelectionRepository(db)
    repo.save("claude", "claude-opus-5-5", T0)
    selector = RecommenderSelector(_settings(gemini_api_key="g-key"), repo, build=built)
    llm, key_set = selector.current()
    assert isinstance(llm, NoKeyRecommender) and not key_set and built.calls == []
    assert selector.key_set("gemini") and not selector.key_set("claude")

    with db.transaction() as conn:
        conn.execute("UPDATE app_setting SET value = 'not a model!' WHERE name = 'llm_model'")
    assert selector.selection() == LlmSelection("gemini", "gemini-4-hydrogen")

    class Broken:
        def get(self):
            raise RuntimeError("DB 오류")

    assert RecommenderSelector(_settings(), Broken(), build=built).selection().provider == "gemini"


# ---------- 서비스 (C9) ----------


class MemorySelections:
    def __init__(self):
        self.value: LlmSelection | None = None

    def get(self):
        return self.value

    def save(self, provider, model, at):
        self.value = LlmSelection(provider, model, at)
        return self.value


def _service(**settings_kw):
    """메모리 저장소 조립 (build_u3) 에 selector 를 끼운 서비스."""
    parts = build_u3()
    built = Built()
    selections = MemorySelections()
    settings = _settings(**({"gemini_api_key": "g-key", "anthropic_api_key": "a-key"} | settings_kw))
    selector = RecommenderSelector(settings, selections, build=built)
    old = parts.rec
    rec = RecommendationService(
        llm=None,
        key_set=None,
        records=old.records,
        counter=old.counter,
        catalog=old.catalog,
        targets=old.targets,
        snapshots=old.snapshots,
        classifications=old.classifications,
        asset_classes=old.asset_classes,
        jobs=old.jobs,
        clock=old.clock,
        timeout_s=180,
        timer=FakeTimer(),
        selector=selector,
        selections=selections,
    )
    return rec, selector, built


def test_service_requires_llm_or_selector():
    old = build_u3().rec
    with pytest.raises(ValueError):
        RecommendationService(
            llm=None,
            key_set=None,
            records=old.records,
            counter=old.counter,
            catalog=old.catalog,
            targets=old.targets,
            snapshots=old.snapshots,
            classifications=old.classifications,
            asset_classes=old.asset_classes,
            jobs=old.jobs,
            clock=old.clock,
            timeout_s=180,
        )


def test_settings_view_shows_keys_web_search_and_current_choice():
    """US-09-AC4."""
    rec, _, _ = _service(anthropic_api_key=None)
    view = rec.llm_settings()
    gemini, claude = view.providers
    assert (gemini.key, gemini.key_set, gemini.web_search, gemini.web_search_text) == (
        "gemini",
        True,
        False,
        "웹 검색 미지원",
    )
    assert (claude.key_set, claude.web_search, claude.web_search_text) == (False, True, "웹 검색 지원")
    assert "ANTHROPIC_API_KEY" in claude.key_hint and gemini.key_hint == ""
    assert gemini.selected_model == "gemini-4-hydrogen" and claude.selected_model is None
    assert view.editable and view.selection.updated_at is None and not view.message and not view.error


async def test_save_applies_to_status_check_and_next_recommendation():
    """US-09-AC5 · BR-LLM-05 · 06: 저장 즉시 상태 · 연결 확인 · 다음 추천이 새 제공자 · 모델로."""
    rec, _, built = _service()
    assert rec.llm_status().provider == "gemini"
    await rec.check_connection()
    assert rec.llm_status().last_check is not None

    view = rec.save_llm_selection("claude", " claude-sonnet-5-5 ")
    assert (
        view.message == "저장했습니다 — 다음 추천부터 Claude · claude-sonnet-5-5 을 씁니다" and not view.error
    )
    assert view.providers[1].selected_model == "claude-sonnet-5-5" and view.selection.updated_at is not None
    status = rec.llm_status()
    assert (status.provider, status.model, status.key_set) == ("claude", "claude-sonnet-5-5", True)
    assert status.cost_range and status.last_check is None  # 이전 확인 결과는 지움
    await rec.check_connection()
    assert rec.llm.checks == 1 and rec.llm.provider == "claude"

    rec.llm.script = [good_raw()]
    rec.llm.supports_web_search = False  # 가짜 응답에는 출처가 없으므로 출처 규칙은 끔
    started = await rec.start_recommendation(FORM)
    job = await rec.jobs.wait(started.job.id)
    assert job.status is JobStatus.DONE
    record = rec.records.recent(1)[0]
    assert (record.provider, record.model) == ("claude", "claude-sonnet-5-5")
    assert rec.counter.count(rec.today(), "claude") == 1 and rec.counter.count(rec.today(), "gemini") == 0
    assert [c[:2] for c in built.calls] == [("gemini", "gemini-4-hydrogen"), ("claude", "claude-sonnet-5-5")]


async def test_running_recommendation_keeps_its_adapter_when_selection_changes():
    """BR-LLM-05: 진행 중인 추천은 시작할 때의 제공자 · 모델로 끝남."""
    rec, _, _ = _service()
    gemini = rec.llm
    gate = asyncio.Event()

    class SlowSession:
        async def attempt(self, feedback, timeout_s, progress):
            await gate.wait()
            return good_raw()

    gemini.open_session = lambda prompt: SlowSession()
    started = await rec.start_recommendation(FORM)
    await asyncio.sleep(0.01)
    rec.save_llm_selection("claude", "claude-opus-5-5")
    assert rec.llm_status().provider == "claude"  # 화면 상태는 이미 새 선택
    gate.set()
    await rec.jobs.wait(started.job.id)
    record = rec.records.recent(1)[0]
    assert (record.provider, record.model) == ("gemini", "gemini-4-hydrogen")
    assert rec.counter.count(rec.today(), "gemini") == 1 and rec.counter.count(rec.today(), "claude") == 0


@pytest.mark.parametrize(
    ("provider", "model", "error"),
    [
        ("openai", "gpt", msg.LLM_BAD_PROVIDER),
        ("", "claude-opus-5-5", msg.LLM_BAD_PROVIDER),
        ("claude", "", msg.LLM_BAD_MODEL),
        ("claude", "bad name", msg.LLM_BAD_MODEL),
        ("gemini", "<b>x</b>", msg.LLM_BAD_MODEL),
    ],
)
def test_invalid_selection_is_not_saved(provider, model, error):
    """US-09-AC6."""
    rec, selector, _ = _service()
    view = rec.save_llm_selection(provider, model)
    assert view.error == error and view.message is None
    assert rec.selections.value is None and selector.selection().provider == "gemini"


async def test_key_missing_provider_can_be_chosen_but_blocks_requests():
    """US-09-AC6 · BR-LLM-04."""
    rec, _, built = _service(anthropic_api_key=None)
    assert rec.save_llm_selection("claude", "claude-opus-5-5").message
    status = rec.llm_status()
    assert not status.key_set and status.text == "Claude API 키가 설정되지 않았습니다"
    assert "ANTHROPIC_API_KEY" in status.hint
    started = await rec.start_recommendation(FORM)
    assert started.job is None and any(v.target == "llm" for v in started.violations)
    assert (await rec.check_connection()).message == "Claude API 키가 설정되지 않았습니다"
    assert built.calls == []  # 키가 없으면 어댑터 (SDK 클라이언트) 를 만들지 않음


def test_custom_model_and_fixed_llm_fallback():
    rec, _, _ = _service()
    view = rec.save_llm_selection("gemini", "gemini-next-preview")
    gemini = view.providers[0]
    assert (
        gemini.custom_selected and gemini.custom_model == "gemini-next-preview" and not gemini.selected_model
    )
    # selector 없이 어댑터를 직접 준 서비스 (기존 테스트 방식) 도 화면 값은 만들 수 있고, 저장은 막힘
    fixed = build_u3(FakeLlm(provider="claude", model="claude-opus-5-5", web=True)).rec
    view = fixed.llm_settings()
    assert not view.editable and view.providers[1].selected_model == "claude-opus-5-5"
    assert view.providers[1].key_set and not view.providers[0].key_set
    assert fixed.save_llm_selection("gemini", "gemini-4-hydrogen").error


# ---------- 화면 (설정) ----------


def _client(settings, clock=None):
    app = create_app(settings, clock or FixedClock())
    client = TestClient(app, base_url=BASE, headers={"Origin": BASE}, raise_server_exceptions=False)
    return app, client


def _fake_build(app) -> Built:
    built = Built()
    u3(app).rec.selector.build = built
    return built


def test_settings_page_shows_providers_models_and_web_search(tmp_path, monkeypatch):
    """US-09-AC4."""
    monkeypatch.chdir(tmp_path)
    app, client = _client(make_settings(tmp_path, gemini_api_key="GEMINI-SECRET-123"))
    with client:
        _fake_build(app)
        html = client.get("/settings").text
    for expected in (
        'data-testid="settings-llm-form"',
        'data-testid="settings-llm-key-gemini" class="">API 키 설정됨',
        'data-testid="settings-llm-key-claude" class="warn">API 키 없음',
        'data-testid="settings-llm-websearch-gemini">웹 검색 미지원',
        'data-testid="settings-llm-websearch-claude">웹 검색 지원',
        'value="gemini:gemini-4-hydrogen" checked',
        'data-testid="settings-llm-model-claude-opus-5-5"',
        'data-testid="settings-llm-model-claude-sonnet-5-5"',
        'data-testid="settings-llm-model-claude-haiku-5-5"',
        'data-testid="settings-llm-model-custom-claude-input"',
        'data-testid="settings-llm-save-button"',
        'data-testid="settings-llm-check-button"',
        "API 키는 `.env` 에 둡니다",
        "ANTHROPIC_API_KEY",
    ):
        assert expected in html, expected
    assert "PM_LLM_PROVIDER" not in html and "앱을 다시 시작합니다" not in html
    assert "GEMINI-SECRET-123" not in html  # 키 값은 화면에 없음 (NFR-12)


def test_save_changes_recommend_page_and_survives_restart(tmp_path, monkeypatch):
    """US-09-AC5: 저장 → 추천 화면 상태가 바뀜 → 앱을 다시 만들어도 유지 → 다음 추천이 그 모델로 기록됨."""
    monkeypatch.chdir(tmp_path)
    settings = make_settings(tmp_path, gemini_api_key="g-key", anthropic_api_key="a-key")
    app, client = _client(settings)
    with client:
        _fake_build(app)
        assert "Gemini · gemini-4-hydrogen" in client.get("/recommend").text
        response = client.post(
            "/settings/llm", data={"choice": "claude:claude-sonnet-5-5"}, headers={"HX-Request": "true"}
        )
        assert response.status_code == 200 and 'id="llm-settings"' in response.text
        assert "<html" not in response.text  # 조각만
        assert 'data-testid="settings-llm-save-message"' in response.text
        assert "다음 추천부터 Claude · claude-sonnet-5-5 을 씁니다" in response.text
        assert 'value="claude:claude-sonnet-5-5" checked' in response.text
        assert "Claude · claude-sonnet-5-5" in client.get("/recommend").text

    app2, client2 = _client(settings)  # 앱 재시작
    with client2:
        built = _fake_build(app2)
        page = client2.get("/settings").text
        assert 'value="claude:claude-sonnet-5-5" checked' in page
        assert "Claude · claude-sonnet-5-5" in client2.get("/recommend").text
        wire_catalog_only(app2)
        llm = u3(app2).rec.llm
        llm.script, llm.supports_web_search = [good_raw()], False
        record_id = start_recommendation(client2, app2)
        record = u3(app2).rec.record(record_id)
        assert (record.provider, record.model) == ("claude", "claude-sonnet-5-5")
        assert built.calls == [("claude", "claude-sonnet-5-5", "a-key")]  # Gemini 클라이언트는 만들지 않음


def wire_catalog_only(app) -> None:
    """종목 목록만 채움 (LLM 은 selector 가 주는 가짜를 그대로 씀)."""
    rec = u3(app).rec
    keep_llm, keep_key = rec._llm, rec._key_set
    wire(app)
    rec._llm, rec._key_set = keep_llm, keep_key
    rec.timer = FakeTimer()
    rec.llm.timer = rec.timer


def test_custom_model_bad_values_and_key_missing_provider(tmp_path, monkeypatch):
    """US-09-AC5 (직접 입력) · AC6 (잘못된 값 400 · 저장 안 됨, 키 없는 제공자 안내 · 버튼 비활성)."""
    monkeypatch.chdir(tmp_path)
    app, client = _client(make_settings(tmp_path, gemini_api_key="g-key"))
    with client:
        _fake_build(app)
        ok = client.post(
            "/settings/llm", data={"choice": "gemini:__custom__", "custom_gemini": "gemini-next"}
        )
        assert ok.status_code == 200 and "<html" in ok.text  # htmx 가 아니면 전체 화면
        assert 'value="gemini-next"' in ok.text and "Gemini · gemini-next" in ok.text

        for data in (
            {"choice": "gemini:__custom__", "custom_gemini": "bad name"},
            {"choice": "gemini:__custom__", "custom_gemini": '"><script>alert(1)</script>'},
            {"choice": "openai:gpt"},
            {"choice": ""},
            {},
        ):
            bad = client.post("/settings/llm", data=data, headers={"HX-Request": "true"})
            assert bad.status_code == 400 and 'data-testid="settings-llm-error"' in bad.text
            assert "<script>alert(1)</script>" not in bad.text
        assert u3(app).rec.llm_selection().model == "gemini-next"  # 잘못된 값은 저장되지 않음

        saved = client.post("/settings/llm", data={"choice": "claude:claude-opus-5-5"})
        assert saved.status_code == 200 and "Claude API 키가 설정되지 않았습니다" in saved.text
        page = client.get("/recommend").text
        assert "Claude API 키가 설정되지 않았습니다" in page and "ANTHROPIC_API_KEY" in page
        assert 'data-testid="recommend-submit-button" disabled' in page


def test_save_needs_same_origin(tmp_path, monkeypatch):
    """RNFR-SEC-10: 다른 출처의 POST 는 선택을 바꾸지 못함."""
    monkeypatch.chdir(tmp_path)
    app, client = _client(make_settings(tmp_path, gemini_api_key="g-key"))
    with client:
        response = client.post(
            "/settings/llm",
            data={"choice": "claude:claude-opus-5-5"},
            headers={"Origin": "https://evil.example"},
        )
        assert response.status_code == 403
        assert u3(app).rec.llm_selection().provider == "gemini"
