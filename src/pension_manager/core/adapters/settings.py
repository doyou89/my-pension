"""설정 (LC-01, C18 · P5) — 환경 변수 · .env 에서 읽음. API 키는 SecretStr (CNFR-SEC-05, NP-13)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal
from urllib.parse import quote

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

HOST = "127.0.0.1"  # 바인딩 주소는 설정으로 바꿀 수 없음 (CNFR-SEC-01)

# 제공자별 기본 모델 (PM_LLM_MODEL 을 비워 두면 사용, RNFR-MNT-01). U3 llm_models.DEFAULT_MODELS 와 같게 둠
DEFAULT_LLM_MODELS = {"gemini": "gemini-4-hydrogen", "claude": "claude-opus-5-5"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PM_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    data_dir: Path = Path("data")
    port: int = Field(default=8765, ge=1, le=65535)
    open_browser: bool = True
    recommend_timeout_s: int = Field(default=180, ge=1)
    collect_timeout_s: int = Field(default=420, ge=1)
    catalog_timeout_s: int = Field(default=600, ge=1)
    login_timeout_s: int = Field(default=300, ge=1)
    # 잔고 수집용 브라우저 (U2, KNP-01): 원격 디버깅 포트는 127.0.0.1 에만 열림
    browser_debug_port: int = Field(default=9334, ge=1024, le=65535)
    browser_path: str = ""
    llm_provider: Literal["gemini", "claude"] = "gemini"
    llm_model: str = ""
    gemini_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "PM_GEMINI_API_KEY")
    )
    anthropic_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("ANTHROPIC_API_KEY", "PM_ANTHROPIC_API_KEY")
    )
    # 공공데이터포털 인증키 (U3 종목 목록, BR-CAT-06). 요청 주소에 들어가므로 주소 인코딩 모양도 가림 (RNP-12)
    data_go_kr_key: SecretStr | None = None

    @property
    def db_path(self) -> Path:
        return self.data_dir / "pension.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backup"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def browser_profile_dir(self) -> Path:
        """수집용 브라우저 전용 프로필 (KNP-09) — 브라우저만 읽고 씀, 백업 대상 아님."""
        return self.data_dir / "browser-profile"

    def secret_values(self) -> list[str]:
        """로그 가림 필터에 넘길 비밀 값 원문 (NP-13)."""
        keys = (self.gemini_api_key, self.anthropic_api_key, self.data_go_kr_key)
        values = [k.get_secret_value() for k in keys if k and k.get_secret_value()]
        encoded = [quote(v, safe="") for v in values]
        return list(dict.fromkeys(values + [e for e in encoded if e not in values]))

    def catalog_key(self) -> str | None:
        key = self.data_go_kr_key
        return key.get_secret_value() if key and key.get_secret_value() else None

    def api_key_for(self, provider: str) -> SecretStr | None:
        """그 제공자 (gemini · claude) 의 API 키. 없거나 빈 값이면 None."""
        key = self.gemini_api_key if provider == "gemini" else self.anthropic_api_key
        return key if key and key.get_secret_value() else None

    def llm_api_key(self) -> SecretStr | None:
        """`.env` 처음 값 (PM_LLM_PROVIDER) 제공자의 API 키.

        CR-1 뒤로 추천에 쓰는 제공자 · 모델은 설정 화면에서 고른 값이고 (U3 RecommenderSelector),
        PM_LLM_PROVIDER · PM_LLM_MODEL 은 화면에서 저장하기 전의 처음 값이다.
        """
        return self.api_key_for(self.llm_provider)

    def resolved_llm_model(self) -> str:
        return self.llm_model.strip() or DEFAULT_LLM_MODELS[self.llm_provider]

    def has_api_key(self) -> bool:
        return self.llm_api_key() is not None
