"""화면 문구 표 (BR-FB-01 ~ 04, BR-MSG-01 ~ 05, BR-PRIV-05, RNP-22) — 제공자 이름 · 키 이름을 채워 넣음.

화면 문구에는 키 · 요청 원문 · 내부 오류 내용을 넣지 않는다 (BR-FB-01).
"""

from __future__ import annotations

from datetime import date

PROVIDER_LABELS = {"gemini": "Gemini", "claude": "Claude"}
PROVIDER_FULL_LABELS = {"gemini": "Google Gemini", "claude": "Claude"}
KEY_ENV_NAMES = {"gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}
CATALOG_KEY_ENV = "PM_DATA_GO_KR_KEY"

DISCLAIMER = "AI 추천은 참고용이며 투자 권유가 아닙니다"  # BR-MSG-01
TRADABLE_ESTIMATE = (  # BR-MSG-03
    "삼성증권 매수 가능 목록 미확인 (규칙 추정) — 실제 주문 전에 삼성증권에서 확인하세요"
)
CATALOG_EMPTY = "먼저 종목 목록을 갱신하세요"  # BR-CAT-05
NO_SOURCES = "웹 검색 출처가 없습니다"
TIME_SHORT = "시간 부족으로 재요청 못 함"

# 원인 코드 → 문구 (BR-FB-01). {provider} 는 고른 제공자 이름
_FAILURE_TEXTS = {
    "NETWORK": "LLM 에 연결할 수 없습니다 (네트워크)",
    "NO_KEY": "{provider} API 키가 설정되지 않았습니다",
    "AUTH": "{provider} API 키가 올바르지 않습니다",
    "API": "{provider} API 오류가 발생했습니다 (잠시 후 다시 시도하세요)",
    "TIMEOUT": "응답 시간 초과",
    "FORMAT": "LLM 응답 형식 오류",
    "CANCELLED": "추천을 취소했습니다",
    "APP_RESTART": "앱 재시작으로 중단됨",
}
_QUOTA_TEXTS = {
    "gemini": "무료 사용 한도를 넘었습니다. 잠시 후 또는 한국 시간 오후 5시 이후 다시 시도하세요",
    "claude": "사용 한도를 넘었습니다. 잠시 후 다시 시도하세요",
}
FAILURE_REASONS = (*_FAILURE_TEXTS, "QUOTA")


def provider_label(provider: str) -> str:
    return PROVIDER_LABELS.get(provider, provider)


def failure_message(reason: str, provider: str, *, time_short: bool = False) -> str:
    """BR-FB-01. TIMEOUT 중 재요청할 시간이 모자라 끝냈으면 '시간 부족으로 재요청 못 함'."""
    if reason == "QUOTA":
        return _QUOTA_TEXTS.get(provider, _QUOTA_TEXTS["claude"])
    if reason == "TIMEOUT" and time_short:
        return TIME_SHORT
    text = _FAILURE_TEXTS.get(reason, "{provider} API 오류가 발생했습니다 (잠시 후 다시 시도하세요)")
    return text.format(provider=provider_label(provider))


def external_notice(provider: str) -> str:
    """BR-PRIV-05 · BR-MSG-02: 요청문 칸 옆 외부 전송 안내."""
    if provider == "gemini":
        return (
            "입력 내용은 외부 LLM (Google Gemini) 으로 전송되며, 무료 등급에서는 Google 이 "
            "제품 개선에 사용할 수 있습니다. 개인 정보를 적지 마세요"
        )
    return f"입력 내용은 외부 LLM ({provider_label(provider)}) 으로 전송됩니다. 개인 정보를 적지 마세요"


def llm_status_text(provider: str, key_set: bool) -> str:
    """BR-FB-03."""
    if key_set:
        return "LLM 사용 가능 (키 설정됨)"
    return f"{provider_label(provider)} API 키가 설정되지 않았습니다"


def key_setup_hint(provider: str) -> str:
    return f"`.env` 파일에 {KEY_ENV_NAMES.get(provider, '')}=<키> 를 적고 앱을 다시 시작하세요 (README 참고)"


def catalog_key_missing() -> str:
    """BR-FB-04."""
    return "공공데이터포털 인증키가 설정되지 않았습니다"


def catalog_key_hint() -> str:
    return f"`.env` 파일에 {CATALOG_KEY_ENV}=<인증키> 를 적고 앱을 다시 시작하세요 (README 참고)"


def evidence_text(price_date: date | None) -> str:
    """BR-MSG-05: 근거 데이터 (두 제공자 공통)."""
    day = price_date.isoformat() if price_date else "-"
    return f"근거 데이터: 공공데이터포털 (기준일 {day})"


def fallback_text(confirmed_on: date | None) -> str | None:
    """BR-FB-02: 확정 포트폴리오가 있으면 계속 사용 안내."""
    if confirmed_on is None:
        return None
    return f"{confirmed_on.isoformat()} 확정 포트폴리오를 계속 사용합니다"


# ---------- LLM 선택 (CR-1, BR-LLM-02 · 04 · 06) ----------

LLM_BAD_PROVIDER = "제공자를 다시 고르세요"
LLM_BAD_MODEL = "모델 이름 형식이 올바르지 않습니다 (영문 · 숫자 · - . _ 1 ~ 80자)"
LLM_KEY_NOTE = "API 키는 `.env` 에 둡니다 (화면에서 입력 · 저장하지 않음)"
WEB_SEARCH_LABELS = {True: "웹 검색 지원", False: "웹 검색 미지원"}


def llm_saved(provider: str, model: str) -> str:
    return f"저장했습니다 — 다음 추천부터 {provider_label(provider)} · {model} 을 씁니다"


def provider_notice(provider: str) -> str:
    """설정 화면의 제공자 안내 (무료 등급 데이터 사용 · 요금)."""
    if provider == "gemini":
        return (
            "무료 등급. 입력 내용을 Google 이 제품 개선에 사용할 수 있습니다. "
            "웹 검색 없이 종목 목록의 시세로 추천합니다"
        )
    return "유료 (사용량 요금). 추천할 때 웹 검색을 함께 쓰고 출처를 표시합니다"
