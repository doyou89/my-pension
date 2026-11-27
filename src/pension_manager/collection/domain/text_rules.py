"""글자 규칙 (순수 함수) — 금지 글자 판정, 계좌유형만 남기기, 로그용 열 이름 가림.

근거: BR-NAV-03 (KNP-07), BR-CLOG-02 (KNP-08), nfr-design KNP-12.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

HEADER_MAX_LEN = 60
HEADER_MAX_COUNT = 30
_DIGIT_RUN = re.compile(r"\d{4,}")
_BRACKET = re.compile(r"\[([^\[\]]+)\]")
_ACCOUNT_CHARS = re.compile(r"[\d\-*…·]+")
_SPACES = re.compile(r"\s+")


def clean(text: str | None) -> str:
    return _SPACES.sub(" ", text or "").strip()


def forbidden_word_in(text: str, words: Iterable[str]) -> str | None:
    """글자에 금지 글자가 있으면 그 글자를 돌려줌 (없으면 None). 공백은 무시."""
    squeezed = _SPACES.sub("", text or "")
    for word in words:
        if word and word in squeezed:
            return word
    return None


def account_type_of(label: str) -> str:
    """계좌 선택 칸의 글자에서 계좌유형만 남김 (예: "…-28 [퇴직연금(DC)] 홍길동" → "퇴직연금(DC)").

    대괄호가 없으면 숫자 · `-` · `*` 덩어리를 지운 첫 낱말만 (이름이 뒤에 붙는 모양이라 첫 낱말만 씀).
    """
    found = _BRACKET.search(label or "")
    if found:
        return clean(_ACCOUNT_CHARS.sub("", found.group(1)))
    words = clean(_ACCOUNT_CHARS.sub(" ", label or "")).split(" ")
    return words[0] if words else ""


def mask_headers(headers: Iterable[str]) -> tuple[str, ...]:
    """실패 로그에 남길 표 머리 글자 (KNP-12): 60자까지, 숫자 4자리 이상은 가림, 최대 30개."""
    out: list[str] = []
    for header in headers:
        text = _DIGIT_RUN.sub("****", clean(header))[:HEADER_MAX_LEN]
        if text:
            out.append(text)
        if len(out) >= HEADER_MAX_COUNT:
            break
    return tuple(out)
