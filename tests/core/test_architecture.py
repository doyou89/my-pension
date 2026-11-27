"""계층 · unit 의존 규칙 검사 (NP-17, CNFR-MAINT-01).

- core/domain 은 웹 · DB · 설정 · 외부 라이브러리를 import 하지 않음 (표준 라이브러리 + 자기 패키지만)
- core 는 다른 unit (recommendation · rebalance · collection) 을 import 하지 않음
- services 는 adapters 의 Repository 구현 (SQLite) 을 import 하지 않음 (포트만)
"""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "pension_manager"
CORE = SRC / "core"
OTHER_UNITS = ("pension_manager.recommendation", "pension_manager.rebalance", "pension_manager.collection")
DOMAIN_FORBIDDEN = (
    "fastapi",
    "starlette",
    "sqlite3",
    "jinja2",
    "pydantic",
    "pydantic_settings",
    "uvicorn",
    "pension_manager.core.adapters",
    "pension_manager.core.web",
    "pension_manager.core.services",
)


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text("utf-8"))
    names: set[str] = set()
    package = ".".join(path.relative_to(SRC.parent).with_suffix("").parts[:-1])
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.rsplit(".", node.level - 1)[0] if node.level > 1 else package
                names.add(f"{base}.{node.module}" if node.module else base)
            elif node.module:
                names.add(node.module)
    return names


def _violations(folder: Path, forbidden: tuple[str, ...]) -> list[str]:
    found = []
    for py in folder.rglob("*.py"):
        for name in imports_of(py):
            if any(name == f or name.startswith(f + ".") for f in forbidden):
                found.append(f"{py.relative_to(SRC)} → {name}")
    return found


def test_domain_has_no_framework_or_io_imports():
    assert _violations(CORE / "domain", DOMAIN_FORBIDDEN) == []


def test_core_does_not_import_other_units():
    assert _violations(CORE, OTHER_UNITS) == []


def test_services_use_ports_not_sqlite_repositories():
    assert _violations(CORE / "services", ("pension_manager.core.adapters.repositories", "sqlite3")) == []


def test_import_parser_resolves_relative_imports():
    names = imports_of(CORE / "domain" / "analyzer.py")
    assert "pension_manager.core.domain.models" in names


# ---------- U3 recommendation (RNP-21) ----------

REC = SRC / "recommendation"
SDKS = ("google", "anthropic", "httpx", "httpx2")


def test_u3_domain_is_pure():
    forbidden = (
        *DOMAIN_FORBIDDEN,
        *SDKS,
        "pension_manager.recommendation.services",
        "pension_manager.recommendation.adapters",
        "pension_manager.recommendation.web",
    )
    assert _violations(REC / "domain", forbidden) == []


def test_u3_services_use_ports_not_sdks_or_sqlite():
    forbidden = (
        *SDKS,
        "sqlite3",
        "fastapi",
        "starlette",
        "pension_manager.recommendation.adapters",
        "pension_manager.core.adapters.repositories",
        "pension_manager.recommendation.web",
    )
    assert _violations(REC / "services", forbidden) == []


def test_u3_web_has_no_sdk_or_adapter_imports():
    forbidden = (*SDKS, "sqlite3", "pension_manager.recommendation.adapters")
    assert _violations(REC / "web", forbidden) == []


def test_llm_sdks_only_in_llm_adapters():
    """RNFR-MNT-02: LLM SDK import 는 어댑터 2개 (gemini.py · claude.py) 에만."""
    users = {
        py.relative_to(SRC).as_posix()
        for py in SRC.rglob("*.py")
        for name in imports_of(py)
        if name.split(".")[0] in ("google", "anthropic")
    }
    assert users == {"recommendation/adapters/llm/gemini.py", "recommendation/adapters/llm/claude.py"}


# ---------- U4 rebalance (PNP-01 · 14) ----------

REB = SRC / "rebalance"


def test_u4_domain_is_pure():
    forbidden = (
        *DOMAIN_FORBIDDEN,
        *SDKS,
        "pension_manager.rebalance.services",
        "pension_manager.rebalance.web",
        "pension_manager.recommendation.services",
        "pension_manager.recommendation.adapters",
        "pension_manager.recommendation.web",
    )
    assert _violations(REB / "domain", forbidden) == []


def test_u4_services_use_u3_services_only():
    forbidden = (
        *SDKS,
        "sqlite3",
        "fastapi",
        "pension_manager.recommendation.adapters",
        "pension_manager.core.adapters.repositories",
        "pension_manager.rebalance.web",
    )
    assert _violations(REB / "services", forbidden) == []


def test_u3_does_not_import_u4():
    assert _violations(REC, ("pension_manager.rebalance",)) == []


# ---------- U2 collection (KNP-07 · 09 · 10 · 11) ----------

COL = SRC / "collection"
PLAYWRIGHT_FILES = {"collection/adapters/samsung.py"}
SAFE_ACTIONS = "collection/adapters/safe_actions.py"
SELECTORS_FILE = "collection/adapters/selectors.py"


def _attribute_calls(path: Path) -> set[str]:
    """파일 안에서 `무엇.이름(...)` 으로 부른 이름들 (주석 · 문자열은 세지 않음)."""
    tree = ast.parse(path.read_text("utf-8"))
    return {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }


def _attribute_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text("utf-8"))
    return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}


def test_u2_domain_is_pure():
    """KNP-10: 도메인은 Playwright · 웹 · DB · 선택자 모듈을 모름."""
    forbidden = (
        *DOMAIN_FORBIDDEN,
        *SDKS,
        "playwright",
        "pension_manager.collection.services",
        "pension_manager.collection.adapters",
        "pension_manager.collection.web",
    )
    assert _violations(COL / "domain", forbidden) == []


def test_u2_services_use_ports_only():
    forbidden = (
        "playwright",
        "sqlite3",
        "fastapi",
        "starlette",
        "pension_manager.collection.adapters",
        "pension_manager.collection.web",
        "pension_manager.core.adapters.repositories",
    )
    assert _violations(COL / "services", forbidden) == []
    assert _violations(COL / "web", ("playwright", "sqlite3", "pension_manager.collection.adapters")) == []


def test_u2_does_not_import_other_units_and_others_do_not_import_u2():
    assert _violations(COL, ("pension_manager.recommendation", "pension_manager.rebalance")) == []
    for unit in (REC, REB):
        assert _violations(unit, ("pension_manager.collection",)) == []


def test_playwright_only_in_samsung_adapter():
    """KNFR-MNT-04: Playwright import 는 samsung.py 한 곳.

    safe_actions 는 넘겨받은 객체만 쓰고, browser 는 표준 라이브러리만 씀.
    """
    users = {
        py.relative_to(SRC).as_posix()
        for py in SRC.rglob("*.py")
        for name in imports_of(py)
        if name.split(".")[0] == "playwright"
    }
    assert users == PLAYWRIGHT_FILES


def test_u2_never_types_or_reads_cookies_and_changes_screen_only_in_safe_actions():
    """KNFR-SEC-01 · 02 (US-01-AC2 · AC6): 입력 · 쿠키 · 저장소 함수 없음.

    누르기 · 이동 · 고르기는 검사 함수 (safe_actions) 에만.
    """
    never = {
        "fill",
        "type",
        "press",
        "press_sequentially",
        "set_input_files",
        "check",
        "uncheck",
        "dblclick",
        "tap",
        "drag_to",
        "dispatch_event",
        "cookies",
        "add_cookies",
        "storage_state",
        "set_content",
        "add_init_script",
        "accept",
    }
    never_names = {"keyboard", "mouse", "localStorage", "sessionStorage"}
    guarded = {"click", "goto", "select_option"}
    for py in COL.rglob("*.py"):
        rel = py.relative_to(SRC).as_posix()
        calls = _attribute_calls(py)
        assert not calls & never, f"{rel}: {calls & never}"
        assert not _attribute_names(py) & never_names, rel
        text = py.read_text("utf-8")
        assert "document.cookie" not in text and "localStorage" not in text, rel
        if rel != SAFE_ACTIONS:
            assert not calls & guarded, f"{rel}: {calls & guarded}"
    assert _attribute_calls(SRC / SAFE_ACTIONS) & guarded == guarded


def test_samsung_addresses_and_selectors_live_in_one_file():
    """KNFR-MNT-01 (US-03-AC1): 삼성증권 주소 · 선택자 문자열은 selectors.py 한 곳에만."""
    from pension_manager.collection.adapters.selectors import SELECTORS

    needles = {"samsungpop", *(item.selector for item in SELECTORS.items())}
    for py in SRC.rglob("*.py"):
        rel = py.relative_to(SRC).as_posix()
        if rel == SELECTORS_FILE:
            continue
        strings = {
            node.value
            for node in ast.walk(ast.parse(py.read_text("utf-8")))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        docstring_free = {s for s in strings if "\n" not in s}  # 설명 (여러 줄 docstring) 은 제외
        hits = {n for n in needles for s in docstring_free if n in s}
        assert not hits, f"{rel}: {hits}"


def test_browser_profile_is_outside_git_and_backup():
    """KNFR-SEC-05: 프로필은 data/ 안 (버전 관리 제외) 이고 백업은 DB 파일만 다룸."""
    from pension_manager.core.adapters.settings import Settings

    settings = Settings(_env_file=None)
    assert settings.browser_profile_dir.parent == settings.data_dir
    assert settings.browser_debug_port == 9334
    gitignore = (SRC.parents[1] / ".gitignore").read_text("utf-8").splitlines()
    assert "data/" in gitignore
    backup_source = (CORE / "adapters" / "backup.py").read_text("utf-8")
    assert "browser" not in backup_source and "profile" not in backup_source
