"""로그 (LC-08) — 콘솔 + 날짜별 파일 14개, 비밀 값 · 계좌번호 가림 (CNFR-LOG-01 ~ 04, NP-13 · NP-21)."""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import Iterable
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

LOGGER_NAME = "pension_manager"
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
KEEP_DAYS = 14
# 계좌번호 형태: 숫자 8자리 이상 + "-" + 숫자 2자리 (예: 1234567890-28)
ACCOUNT_PATTERN = re.compile(r"\b(\d{8,})-(\d{2})\b")


def mask_text(text: str, secrets: Iterable[str] = ()) -> str:
    """비밀 값 원문은 *****, 계좌번호는 끝 2자리 외 * 처리 (CNFR-LOG-03)."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, "*****")
    return ACCOUNT_PATTERN.sub(lambda m: "*" * len(m.group(1)) + "-" + m.group(2), text)


class MaskingFilter(logging.Filter):
    def __init__(self, secrets: Iterable[str] = ()) -> None:
        super().__init__()
        self._secrets = [s for s in secrets if s]

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        masked = mask_text(message, self._secrets)
        if record.exc_info and record.exc_info[1] is not None:
            record.exc_text = mask_text(logging.Formatter().formatException(record.exc_info), self._secrets)
            record.exc_info = None
        if masked != message or record.args:
            record.msg, record.args = masked, ()
        return True


def setup_logging(
    log_dir: Path | None, secrets: Iterable[str] = (), level: int = logging.INFO
) -> logging.Logger:
    """앱 로거 설정. 다시 불러도 핸들러가 쌓이지 않음. 파일 폴더를 만들 수 없으면 콘솔만."""
    quiet_library_loggers()
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    logger.setLevel(level)
    logger.propagate = False
    masking = MaskingFilter(secrets)
    formatter = logging.Formatter(LOG_FORMAT)

    console = logging.StreamHandler(sys.stderr)
    console.setLevel(logging.INFO)
    console.setFormatter(formatter)
    console.addFilter(masking)
    logger.addHandler(console)

    if log_dir is not None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = TimedRotatingFileHandler(
                log_dir / "pension-manager.log", when="midnight", backupCount=KEEP_DAYS, encoding="utf-8"
            )
        except OSError:
            logger.warning("로그 폴더를 만들 수 없어 콘솔에만 기록합니다")
        else:
            file_handler.setFormatter(formatter)
            file_handler.addFilter(masking)
            logger.addHandler(file_handler)
    return logger


# 외부 라이브러리 로거는 WARNING 이상만 (요청 주소 · 응답 본문이 로그에 남지 않게, RNP-12 · 13)
QUIET_LOGGERS = ("httpx", "httpx2", "httpcore", "google_genai", "google.genai", "anthropic")


def quiet_library_loggers() -> None:
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


def get_logger(name: str = "") -> logging.Logger:
    return logging.getLogger(f"{LOGGER_NAME}.{name}" if name else LOGGER_NAME)
