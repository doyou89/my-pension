-- U1 core 스키마 버전 1 (NP-23). 테이블 소유: core (unit-of-work-dependency.md)
-- 금지 열: 로그인 정보 · API 키 · 계좌번호 (CNFR-SEC-03)

CREATE TABLE snapshot (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('AUTO', 'MANUAL', 'CSV')),
    cash INTEGER NOT NULL CHECK (cash >= 0)
);
CREATE INDEX ix_snapshot_taken ON snapshot (taken_at, id);

CREATE TABLE snapshot_holding (
    snapshot_id INTEGER NOT NULL REFERENCES snapshot (id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('ETF', 'STOCK', 'BOND', 'DEPOSIT')),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    price INTEGER,
    avg_price INTEGER,
    eval_amount_override INTEGER,
    cost_override INTEGER,
    reported_eval_amount INTEGER,
    reported_pnl INTEGER,
    reported_return TEXT,
    PRIMARY KEY (snapshot_id, code)
);
CREATE INDEX ix_holding_code ON snapshot_holding (code);

CREATE TABLE asset_class (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    builtin INTEGER NOT NULL,
    default_risk TEXT NOT NULL CHECK (default_risk IN ('RISK', 'SAFE')),
    sort_order INTEGER NOT NULL
);

CREATE TABLE classification (
    code TEXT PRIMARY KEY,
    asset_class_id INTEGER NOT NULL REFERENCES asset_class (id),
    risk TEXT NOT NULL CHECK (risk IN ('RISK', 'SAFE')),
    updated_at TEXT NOT NULL
);

CREATE TABLE job (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    stage_message TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    timeout_s INTEGER NOT NULL,
    result TEXT,
    error_code TEXT,
    error_message TEXT
);
CREATE INDEX ix_job_kind ON job (kind, started_at);

-- 기본 자산군 8개 (BR-CL-10, classification.py BUILTIN_ASSET_CLASSES 와 같은 순서)
INSERT INTO asset_class (name, builtin, default_risk, sort_order) VALUES
    ('국내주식 ETF', 1, 'RISK', 1),
    ('해외주식 ETF', 1, 'RISK', 2),
    ('채권 ETF', 1, 'SAFE', 3),
    ('원자재 ETF', 1, 'RISK', 4),
    ('국채', 1, 'SAFE', 5),
    ('예금', 1, 'SAFE', 6),
    ('기타', 1, 'RISK', 7),
    ('현금', 1, 'SAFE', 8);
