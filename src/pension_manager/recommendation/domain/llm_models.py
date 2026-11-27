"""LLM 제공자 · 모델 목록 (RLC-14, RNP-24) — 설정 화면에서 고르는 값의 한 곳 (CR-1, BR-LLM-01 ~ 03).

- 제공자는 gemini · claude 둘. 웹 검색을 쓰는지는 제공자로 정해진다 (BR-LLM-03):
  Claude 는 웹 검색 도구를 쓰고, Gemini 는 Google 검색 연동을 쓰지 않는다 (무료 등급에서 쓸 수 없음).
- 목록에 없는 모델도 이름을 직접 적어 쓸 수 있다 (형식만 검사, BR-LLM-02).
- 모델 이름 확인 (2026-11-27, Anthropic 공식 문서): `claude-opus-5-5` · `claude-sonnet-5-5` ·
  `claude-haiku-5-5` 모두 웹 검색 도구 지원 목록에 있음. Gemini 는 지금까지 써 온 기본 모델만 목록에 둔다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

PROVIDERS: tuple[str, ...] = ("gemini", "claude")
# 제공자별 기본 모델. U1 Settings 의 DEFAULT_LLM_MODELS 와 같아야 함 (테스트가 확인)
DEFAULT_MODELS: dict[str, str] = {"gemini": "gemini-4-hydrogen", "claude": "claude-opus-5-5"}
WEB_SEARCH: dict[str, bool] = {"gemini": False, "claude": True}

MODEL_NAME_MAX = 80
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")


@dataclass(frozen=True)
class ModelOption:
    """모델 목록의 1줄 (프로그램에 정해 둠, 저장하지 않음)."""

    provider: str
    model: str
    label: str
    note: str


MODEL_OPTIONS: tuple[ModelOption, ...] = (
    ModelOption("gemini", "gemini-4-hydrogen", "Gemini 4 Hydrogen", "무료 등급 · Gemini 기본 모델"),
    ModelOption("claude", "claude-opus-5-5", "Claude Opus 5.5", "유료 · Claude 기본 모델 (가장 정확)"),
    ModelOption("claude", "claude-sonnet-5-5", "Claude Sonnet 5.5", "유료 · Opus 의 약 절반 요금"),
    ModelOption("claude", "claude-haiku-5-5", "Claude Haiku 5.5", "유료 · 가장 싸고 빠름"),
)


@dataclass(frozen=True)
class LlmSelection:
    """추천에 쓸 제공자 · 모델 (BR-LLM-01). updated_at 이 없으면 화면에서 아직 저장하지 않은 처음 값."""

    provider: str
    model: str
    updated_at: datetime | None = None


def is_provider(value: str) -> bool:
    return value in PROVIDERS


def supports_web_search(provider: str) -> bool:
    return WEB_SEARCH.get(provider, False)


def options_for(provider: str) -> tuple[ModelOption, ...]:
    return tuple(option for option in MODEL_OPTIONS if option.provider == provider)


def is_listed(provider: str, model: str) -> bool:
    return any(option.model == model for option in options_for(provider))


def clean_model_name(text: str) -> str | None:
    """모델 이름 형식 검사 (BR-LLM-02): 영문 · 숫자 · `-` · `.` · `_` 1 ~ 80자. 맞지 않으면 None."""
    name = (text or "").strip()
    return name if _MODEL_NAME.fullmatch(name) else None


def valid_selection(provider: str, model: str) -> bool:
    return is_provider(provider) and clean_model_name(model) == model
