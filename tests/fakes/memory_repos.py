"""메모리 저장소 (P4 포트 가짜 구현) — 서비스 단위 테스트용 (NP-22)."""

from __future__ import annotations

from dataclasses import replace

from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    Holding,
    Job,
    JobKind,
    JobStatus,
    Risk,
    Snapshot,
)
from tests.fakes.data import builtin_classes


class MemorySnapshotRepository:
    def __init__(self) -> None:
        self.items: list[Snapshot] = []

    def save(self, snapshot: Snapshot) -> Snapshot:
        saved = replace(snapshot, id=len(self.items) + 1)
        self.items.append(saved)
        return saved

    def _ordered(self) -> list[Snapshot]:
        return sorted(self.items, key=lambda s: (s.taken_at, s.id), reverse=True)

    def latest(self) -> Snapshot | None:
        ordered = self._ordered()
        return ordered[0] if ordered else None

    def history(self, limit: int = 20) -> list[Snapshot]:
        return self._ordered()[:limit]

    def latest_holding(self, code: str) -> Holding | None:
        for snap in self._ordered():
            for h in snap.holdings:
                if h.code == code:
                    return h
        return None


class MemoryClassificationRepository:
    def __init__(self) -> None:
        self.items: dict[str, Classification] = {}

    def get_all(self) -> dict[str, Classification]:
        return dict(self.items)

    def upsert(self, classification: Classification) -> None:
        self.items[classification.code] = classification

    def delete(self, code: str) -> None:
        self.items.pop(code, None)

    def count_using(self, asset_class_id: int) -> int:
        return sum(1 for c in self.items.values() if c.asset_class_id == asset_class_id)


class MemoryAssetClassRepository:
    def __init__(self) -> None:
        self.items: list[AssetClass] = builtin_classes()

    def list(self) -> list[AssetClass]:
        return sorted(self.items, key=lambda a: (a.sort_order, a.id))

    def get(self, asset_class_id: int) -> AssetClass | None:
        return next((a for a in self.items if a.id == asset_class_id), None)

    def add(self, name: str, default_risk: Risk) -> AssetClass:
        ac = AssetClass(
            id=max(a.id for a in self.items) + 1,
            name=name,
            builtin=False,
            default_risk=default_risk,
            sort_order=max(a.sort_order for a in self.items) + 1,
        )
        self.items.append(ac)
        return ac

    def delete(self, asset_class_id: int) -> None:
        self.items = [a for a in self.items if not (a.id == asset_class_id and not a.builtin)]


class MemoryJobRepository:
    def __init__(self) -> None:
        self.items: dict[str, Job] = {}

    def save(self, job: Job) -> None:
        self.items[job.id] = job

    def get(self, job_id: str) -> Job | None:
        return self.items.get(job_id)

    def running(self, kinds: frozenset[JobKind]) -> list[Job]:
        return [j for j in self.items.values() if j.status is JobStatus.RUNNING and j.kind in kinds]

    def fail_running(self, error_code: str, message: str) -> int:
        n = 0
        for j in list(self.items.values()):
            if j.status is JobStatus.RUNNING:
                self.items[j.id] = replace(
                    j, status=JobStatus.FAILED, error_code=error_code, error_message=message
                )
                n += 1
        return n

    def prune(self, kind: JobKind, keep: int) -> None:
        done = sorted(
            (j for j in self.items.values() if j.kind is kind and j.status is not JobStatus.RUNNING),
            key=lambda j: j.started_at,
            reverse=True,
        )
        for j in done[keep:]:
            del self.items[j.id]
