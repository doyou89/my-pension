-- U3 스키마 버전 2 (CR-1, RNP-23): 앱 설정 표. 기존 표 · 데이터는 건드리지 않음.
-- 지금 쓰는 이름: llm_provider · llm_model (추천에 쓸 제공자 · 모델, BR-LLM-01).
-- API 키 같은 비밀 값은 여기에 넣지 않는다 (NFR-12 — 계속 .env).
CREATE TABLE app_setting (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
