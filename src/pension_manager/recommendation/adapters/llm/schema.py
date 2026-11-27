"""응답 스키마 (RLC-02, RNP-05) — 두 어댑터가 함께 씀.

JSON → RawRecommendation 변환 (실패하면 LlmFormatError).

스키마는 모양만 보장. 길이 · 합계 · 종목 존재 · 70% 한도는 도메인 검증 (BR-REC-02 ~ 09) 이 다시 봄.
"""

from __future__ import annotations

import json
from typing import Any

from pension_manager.core.domain.models import SourceLink
from pension_manager.core.ports.external import LlmFormatError, LlmUsage, RawLine, RawRecommendation

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "strategy_summary": {"type": "string"},
        "cash_weight_pct": {"type": "number"},
        "lines": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"},
                    "name": {"type": "string"},
                    "weight_pct": {"type": "number"},
                    "risk": {"type": "string", "enum": ["RISKY", "SAFE"]},
                    "reason": {"type": "string"},
                },
                "required": ["code", "name", "weight_pct", "risk", "reason"],
                "additionalProperties": False,
            },
        },
        "sources": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "url": {"type": "string"}},
                "required": ["title", "url"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["strategy_summary", "cash_weight_pct", "lines", "sources"],
    "additionalProperties": False,
}


def extract_json_object(text: str) -> Any:
    """응답 글에서 JSON 객체를 꺼냄 (코드 블록 표시 · 앞뒤 설명이 붙어도). 실패하면 LlmFormatError."""
    t = (text or "").strip()
    if not t:
        raise LlmFormatError("응답이 비어 있습니다")
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end <= start:
        raise LlmFormatError("응답에 JSON 이 없습니다")
    try:
        return json.loads(t[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LlmFormatError(f"JSON 을 읽을 수 없습니다 ({exc.msg})") from None


def to_raw(data: Any, usage: LlmUsage) -> RawRecommendation:
    """JSON → RawRecommendation. 값의 형식 (숫자 여부 등) 은 도메인 normalize 가 검사 (BR-REC-03)."""
    if not isinstance(data, dict) or not isinstance(data.get("lines"), list):
        raise LlmFormatError("응답에 종목 목록 (lines) 이 없습니다", usage)
    lines = []
    for item in data["lines"]:
        if not isinstance(item, dict):
            raise LlmFormatError("종목 줄의 형식이 올바르지 않습니다", usage)
        lines.append(
            RawLine(
                code=str(item.get("code") or ""),
                name=str(item.get("name") or ""),
                weight=item.get("weight_pct"),
                risk=str(item.get("risk") or ""),
                reason=str(item.get("reason") or ""),
            )
        )
    sources = []
    for s in data.get("sources") or []:
        if isinstance(s, dict) and s.get("url"):
            sources.append(SourceLink(str(s.get("title") or s["url"]), str(s["url"])))
    return RawRecommendation(
        lines=tuple(lines),
        cash_weight=data.get("cash_weight_pct"),
        strategy_summary=str(data.get("strategy_summary") or ""),
        sources=tuple(sources),
        usage=usage,
    )
