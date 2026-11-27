-- U3 recommendation 스키마 버전 1 (NP-23). 테이블 소유: recommendation (unit-of-work-dependency.md)
-- 금지 열: 로그인 정보 · API 키 · 인증키 · 계좌번호 (CNFR-SEC-03, BR-PRIV-03)

-- 종목 목록 (BR-CAT-01 ~ 07). 갱신 때 통째로 바꿈
CREATE TABLE instrument (
    code TEXT PRIMARY KEY,
    isin TEXT,
    name TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('ETF', 'GOV_BOND')),
    underlying_index TEXT,
    tradable INTEGER NOT NULL,
    exclusion_reason TEXT CHECK (exclusion_reason IN ('LEVERAGE', 'INVERSE')),
    close_price INTEGER,
    price_date TEXT,
    change_rate TEXT,
    net_assets INTEGER,
    yield_rate TEXT,
    maturity TEXT
);

-- 목록 갱신 정보 (1줄)
CREATE TABLE catalog_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    listed_refreshed_at TEXT,
    tradable_refreshed_at TEXT,
    tradable_source TEXT NOT NULL CHECK (tradable_source IN ('RULE', 'BROKER')),
    price_date TEXT
);

-- 추천 기록 (최근 20건). payload = 조건 · 시도 · 실패 · 사용량 (JSON)
CREATE TABLE recommendation_record (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('PASSED', 'VIOLATIONS', 'FAILED', 'CANCELLED')),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    price_date TEXT,
    payload TEXT NOT NULL
);
CREATE INDEX ix_record_job ON recommendation_record (job_id);

-- 확정 포트폴리오 (이력 전부 보관, 고치기 · 지우기 없음). recommendation_id 는 기록이 지워지면 끊김 (외래 키 없음)
CREATE TABLE target_portfolio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    confirmed_at TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('RECOMMEND', 'MANUAL')),
    recommendation_id INTEGER,
    cash_weight_pct TEXT NOT NULL,
    strategy_summary TEXT NOT NULL DEFAULT '',
    sources TEXT NOT NULL DEFAULT '[]',
    price_date TEXT,
    target_risk_pct TEXT
);
CREATE INDEX ix_target_confirmed ON target_portfolio (confirmed_at, id);

CREATE TABLE target_line (
    portfolio_id INTEGER NOT NULL REFERENCES target_portfolio (id),
    seq INTEGER NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('ETF', 'BOND')),
    weight_pct TEXT NOT NULL,
    risk TEXT NOT NULL CHECK (risk IN ('RISK', 'SAFE')),
    asset_class TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (portfolio_id, seq)
);

-- 날짜 (한국 시간) · 제공자별 LLM 요청 수 (RNP-16, 30일 보관)
CREATE TABLE llm_request_count (
    day TEXT NOT NULL,
    provider TEXT NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (day, provider)
);
