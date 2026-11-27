"""글자 규칙 — 금지 글자 (BR-NAV-03), 계좌유형만 남기기 (KNP-08), 로그용 열 이름 가림 (KNP-12)."""

from __future__ import annotations

import pytest

from pension_manager.collection.adapters.selectors import SELECTORS
from pension_manager.collection.domain.text_rules import account_type_of, forbidden_word_in, mask_headers

WORDS = SELECTORS.forbidden_words


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("매수", "매수"),
        ("상품 매 매", "매매"),
        ("계좌 이체하기", "이체"),
        ("로그아웃", "로그아웃"),
        ("비밀번호 변경", "변경"),
        ("조회", None),
        ("퇴직연금", None),
        ("", None),
    ],
)
def test_forbidden_words(text, word):
    assert forbidden_word_in(text, WORDS) == word


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("…-28 [퇴직연금(DC)] 홍길동", "퇴직연금(DC)"),
        ("1234567890-28 [퇴직연금(DC)] 홍길동", "퇴직연금(DC)"),
        ("[종합(비대면)] 홍길동", "종합(비대면)"),
        ("1234567890-01 종합 홍길동", "종합"),
        ("", ""),
    ],
)
def test_account_type_only(label, expected):
    result = account_type_of(label)
    assert result == expected
    assert "1234567890" not in result and "홍길동" not in result


def test_mask_headers():
    headers = ["상품명", " 수량 ", "", "계좌 1234567890-28", "가" * 80, *[f"열{i}" for i in range(40)]]
    masked = mask_headers(headers)
    assert masked[:2] == ("상품명", "수량")
    assert masked[2] == "계좌 ****-28"
    assert len(masked[3]) == 60 and len(masked) == 30
