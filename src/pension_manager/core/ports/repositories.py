"""P4 저장소 포트 — 서비스는 이 인터페이스만 안다 (NFR-9). 구현: core/adapters/repositories.py."""

from __future__ import annotations

from typing import Protocol

from pension_manager.core.domain.models import (
    AssetClass,
    Classification,
    Holding,
    Job,
    JobKind,
    Risk,
    Snapshot,
)


class SnapshotRepository(Protocol):
    def save(self, snapshot: Snapshot) -> Snapshot: ...

    def latest(self) -> Snapshot | None: ...

    def history(self, limit: int = 20) -> list[Snapshot]: ...

    def latest_holding(self, code: str) -> Holding | None: ...


class ClassificationRepository(Protocol):
    def get_all(self) -> dict[str, Classification]: ...

    def upsert(self, classification: Classification) -> None: ...

    def delete(self, code: str) -> None: ...

    def count_using(self, asset_class_id: int) -> int: ...


class AssetClassRepository(Protocol):
    def list(self) -> list[AssetClass]: ...

    def get(self, asset_class_id: int) -> AssetClass | None: ...

    def add(self, name: str, default_risk: Risk) -> AssetClass: ...

    def delete(self, asset_class_id: int) -> None: ...


class JobRepository(Protocol):
    def save(self, job: Job) -> None: ...

    def get(self, job_id: str) -> Job | None: ...

    def running(self, kinds: frozenset[JobKind]) -> list[Job]: ...

    def fail_running(self, error_code: str, message: str) -> int: ...

    def prune(self, kind: JobKind, keep: int) -> None: ...
