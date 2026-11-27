"""U4 상수 (PNP-13) — 값을 바꿀 때 고칠 곳은 이 파일 하나."""

from __future__ import annotations

from decimal import Decimal

from pension_manager.core.domain.models import BOND_PRICE_UNIT, RISK_LIMIT_RATIO

SHARE_LOT = 1  # ETF · 주식 거래 단위 1주 (FR-5.3)
BOND_LOT_FACE = 1_000  # 국채 거래 단위 액면 1,000원 (FD Q3 A)
BOND_PRICE_BASE = BOND_PRICE_UNIT  # 채권 가격은 액면 10,000원당 (U1)
RISK_LIMIT = RISK_LIMIT_RATIO  # 위험자산 한도 70% — 계좌 전체 기준 판정 (FD Q2 A)
SETTLEMENT_DAYS = 2  # 매도 대금 결제 T+2 영업일 (FR-5.6)
PRICE_MIN, PRICE_MAX = 1, 100_000_000  # 고친 가격 입력 범위 (원, BR-PRC-04)
HUNDRED = Decimal(100)

# 반복 상한 (PNP-05 · 06): 계산이 끝나는 것을 코드로도 보장
ALLOCATE_ROUNDS_PER_ITEM = 2
LIMIT_ADJUST_MAX_STEPS = 100_000
