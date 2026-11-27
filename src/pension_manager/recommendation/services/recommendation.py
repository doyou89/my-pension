"""LLM 추천 서비스 (C9 · RLC-07) — F1 · F2 · F3 · F4 · F8 · F10.

흐름 (F3): 전송 전 검사 → 대화 열기 → 시도 (요청 → 정규화 · 검증 → 재요청, 최대 3회) → 기록 저장.
재시도 · 시간 배분은 retry.py (RNP-01 · 02), 보내는 글은 prompt.py (RNP-11).
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from pension_manager.core.adapters.logging_setup import get_logger
from pension_manager.core.domain.formatting import KST
from pension_manager.core.domain.models import (
    DcRules,
    Job,
    JobKind,
    RecommendationRequest,
    Severity,
    SourceLink,
    TargetPortfolio,
    Violation,
)
from pension_manager.core.ports.clock import Clock
from pension_manager.core.ports.external import (
    LlmFormatError,
    LlmRecommenderPort,
    LlmUnavailableError,
    LlmUsage,
)
from pension_manager.core.ports.repositories import (
    AssetClassRepository,
    ClassificationRepository,
    SnapshotRepository,
)
from pension_manager.core.services.jobs import JobContext, JobFailed, JobRunner
from pension_manager.recommendation.domain import messages as msg
from pension_manager.recommendation.domain.comparison import OperatingComparison, operating_compare
from pension_manager.recommendation.domain.draft import (
    Attempt,
    DraftLine,
    Failure,
    RecommendationRecord,
    RecStatus,
    check_recommendation,
    decide,
    fix_small_sum,
    format_error_violation,
    normalize,
    parse_request,
)
from pension_manager.recommendation.domain.llm_models import (
    PROVIDERS,
    LlmSelection,
    ModelOption,
    clean_model_name,
    is_listed,
    is_provider,
    options_for,
    supports_web_search,
)
from pension_manager.recommendation.domain.usage import Usage, estimate_cost, format_usd, per_request_range

from .catalog import CatalogService
from .prompt import build_prompt, build_retry
from .repositories import (
    LlmSelectionRepository,
    RecommendationRecordRepository,
    RequestCounterRepository,
    TargetPortfolioRepository,
)
from .retry import MIN_REMAINING_S, Deadline, SystemTimer, Timer, call_with_retry

log = get_logger("recommendation")

JOB_GRACE_S = 5  # JobRunner 의 전체 제한 = 추천 제한 + 5초 (기록 저장 여유, 바깥 안전장치)
CHECK_TIMEOUT_S = 15.0  # 연결 확인 (RNP-18)


@dataclass(frozen=True)
class LlmCheckResult:
    ok: bool
    at: datetime
    message: str


@dataclass(frozen=True)
class LlmStatus:
    provider: str
    provider_label: str
    model: str
    key_set: bool
    text: str
    hint: str
    external_notice: str
    cost_range: str | None  # Claude 만 (요청 버튼 아래)
    last_check: LlmCheckResult | None


class LlmSelectorPort(Protocol):
    """저장된 LLM 선택으로 어댑터를 주는 것 (구현: adapters/llm/factory.RecommenderSelector, CR-1)."""

    def current(self) -> tuple[LlmRecommenderPort, bool]:
        """(어댑터, API 키 설정 여부)."""
        ...

    def selection(self) -> LlmSelection: ...

    def key_set(self, provider: str) -> bool: ...


@dataclass(frozen=True)
class ProviderChoice:
    """설정 화면의 제공자 1개 (BR-LLM-03 · 04)."""

    key: str
    label: str
    key_set: bool
    web_search: bool
    web_search_text: str
    notice: str
    key_hint: str
    models: tuple[ModelOption, ...]
    selected_model: str | None  # 이 제공자가 골라져 있고 목록의 모델이면 그 이름
    custom_selected: bool  # 이 제공자가 골라져 있고 직접 적은 모델이면 참
    custom_model: str


@dataclass(frozen=True)
class LlmSettingsView:
    providers: tuple[ProviderChoice, ...]
    selection: LlmSelection
    editable: bool
    key_note: str
    message: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class StartResult:
    job: Job | None
    request: RecommendationRequest | None
    violations: list[Violation] = field(default_factory=list)


@dataclass(frozen=True)
class ResultRow:
    line: DraftLine
    current_ratio: Decimal | None
    diff_ratio: Decimal | None
    violations: tuple[Violation, ...]

    @property
    def severity(self) -> str | None:
        if any(v.severity is Severity.BLOCK for v in self.violations):
            return "BLOCK"
        return "CONDITION" if self.violations else None


@dataclass(frozen=True)
class OutcomeView:
    record: RecommendationRecord
    attempt: Attempt | None
    rows: tuple[ResultRow, ...]
    general_violations: tuple[Violation, ...]
    comparison: OperatingComparison | None
    sources: tuple[SourceLink, ...]
    show_web_sources: bool
    evidence: str
    usage: Usage
    cost_text: str | None
    today_requests: int
    failure_text: str | None
    fallback_text: str | None
    current_target: TargetPortfolio | None
    provider_label: str

    @property
    def can_edit(self) -> bool:
        return self.attempt is not None and self.record.status in (RecStatus.PASSED, RecStatus.VIOLATIONS)

    @property
    def has_block(self) -> bool:
        return self.attempt is not None and self.attempt.has_block


class RecommendationService:
    def __init__(
        self,
        *,
        llm: LlmRecommenderPort | None,
        key_set: bool | None,
        records: RecommendationRecordRepository,
        counter: RequestCounterRepository,
        catalog: CatalogService,
        targets: TargetPortfolioRepository,
        snapshots: SnapshotRepository,
        classifications: ClassificationRepository,
        asset_classes: AssetClassRepository,
        jobs: JobRunner,
        clock: Clock,
        timeout_s: int,
        timer: Timer | None = None,
        rules: DcRules | None = None,
        selector: LlmSelectorPort | None = None,
        selections: LlmSelectionRepository | None = None,
    ) -> None:
        # CR-1: 어댑터는 selector 가 저장된 선택으로 그때그때 줌.
        # llm · key_set 을 직접 주면 (테스트) 그것을 씀
        if llm is None and selector is None:
            raise ValueError("llm 또는 selector 가 필요합니다")
        self._llm = llm
        self._key_set = key_set
        self.selector = selector
        self.selections = selections
        self.records = records
        self.counter = counter
        self.catalog = catalog
        self.targets = targets
        self.snapshots = snapshots
        self.classifications = classifications
        self.asset_classes = asset_classes
        self.jobs = jobs
        self.clock = clock
        self.timeout_s = timeout_s
        self.timer = timer or SystemTimer()
        self.rules = rules or DcRules()
        self._last_check: LlmCheckResult | None = None

    # ---------- 지금 쓰는 어댑터 (CR-1, RNP-15) ----------

    @property
    def llm(self) -> LlmRecommenderPort:
        """지금 선택의 어댑터. 추천 1회는 시작할 때 받은 것을 끝까지 씀 (BR-LLM-05)."""
        if self._llm is not None:
            return self._llm
        assert self.selector is not None
        return self.selector.current()[0]

    @llm.setter
    def llm(self, value: LlmRecommenderPort | None) -> None:
        self._llm = value

    @property
    def key_set(self) -> bool:
        if self._key_set is not None:
            return self._key_set
        if self.selector is None:
            return True
        return self.selector.current()[1]

    @key_set.setter
    def key_set(self, value: bool | None) -> None:
        self._key_set = value

    # ---------- 상태 (F1, BR-FB-03) ----------

    @property
    def provider(self) -> str:
        return self.llm.provider

    def llm_status(self) -> LlmStatus:
        llm, key_set = self.llm, self.key_set
        provider = llm.provider
        cost = per_request_range(llm.model) if provider == "claude" else None
        return LlmStatus(
            provider=provider,
            provider_label=msg.provider_label(provider),
            model=llm.model,
            key_set=key_set,
            text=msg.llm_status_text(provider, key_set),
            hint="" if key_set else msg.key_setup_hint(provider),
            external_notice=msg.external_notice(provider),
            cost_range=f"1회 예상 비용 약 {format_usd(cost[0])} ~ {format_usd(cost[1])}" if cost else None,
            last_check=self._last_check,
        )

    def today(self) -> date:
        return self.clock.now().astimezone(KST).date()

    def today_requests(self) -> int:
        return self.counter.count(self.today(), self.provider)

    def list_records(self, limit: int = 20) -> list[RecommendationRecord]:
        return self.records.recent(limit)

    def last_request(self) -> RecommendationRequest | None:
        """BR-REQ-07: 마지막 추천 기록의 조건으로 미리 채움."""
        recent = self.records.recent(1)
        return recent[0].request if recent else None

    def running_job(self) -> Job | None:
        running = self.jobs.repo.running(frozenset({JobKind.RECOMMEND}))
        return running[0] if running else None

    def record(self, record_id: int) -> RecommendationRecord | None:
        return self.records.get(record_id)

    def record_by_job(self, job_id: str) -> RecommendationRecord | None:
        return self.records.by_job(job_id)

    # ---------- 요청 (F2) ----------

    async def start_recommendation(self, form: Mapping[str, str]) -> StartResult:
        """BR-REQ-01 ~ 08, BR-PRIV-04. 위반이 있으면 작업을 시작하지 않음.

        이미 실행 중이면 그 작업 (BR-JOB-01).
        """
        request, violations = parse_request(form)
        if not self.key_set:
            violations.append(Violation("BR-REQ-05", "llm", msg.failure_message("NO_KEY", self.provider)))
        if self.catalog.snapshot().is_empty:
            violations.append(Violation("BR-REQ-05", "catalog", msg.CATALOG_EMPTY))
        if violations or request is None:
            return StartResult(None, request, violations)

        async def work(ctx: JobContext) -> dict:
            return await self.run_recommendation(ctx, request)

        job = await self.jobs.start(
            JobKind.RECOMMEND, work, self.timeout_s + JOB_GRACE_S, "추천 생성 중 (시도 1/3)"
        )
        return StartResult(job, request)

    # ---------- 작업 본문 (F3) ----------

    async def run_recommendation(self, ctx: JobContext, request: RecommendationRequest) -> dict:
        llm = self.llm  # 시작할 때의 어댑터를 끝까지 씀 — 진행 중에 선택이 바뀌어도 영향 없음 (BR-LLM-05)
        provider = llm.provider
        requested_at = self.clock.now()
        catalog = self.catalog.snapshot()
        saved = self.classifications.get_all()
        classes = self.asset_classes.list()
        web = llm.supports_web_search
        prompt = build_prompt(request, self.rules, catalog.tradable, catalog.price_date, web_search=web)
        deadline = Deadline(self.timer, self.timeout_s)
        attempts: list[Attempt] = []
        usage = LlmUsage()
        requests = 0
        failure: Failure | None = None
        feedback: str | None = None
        max_attempts = self.rules.max_attempts

        def count_request() -> None:
            nonlocal requests
            requests += 1
            self.counter.increment(self.today(), provider)

        try:
            session = llm.open_session(prompt)
            for n in range(1, max_attempts + 1):
                if n >= 2 and deadline.remaining() < MIN_REMAINING_S:  # BR-REC-12
                    failure = Failure("TIMEOUT", msg.failure_message("TIMEOUT", provider, time_short=True))
                    break
                first = f"웹 검색 · 추천 생성 중 (시도 {n}/{max_attempts})" if web and n == 1 else None
                ctx.report(first or f"추천 생성 중 (시도 {n}/{max_attempts})")
                retry_no = 0

                async def one(remaining: float, n: int = n, fb: str | None = feedback) -> object:
                    nonlocal retry_no
                    start = self.timer.monotonic()
                    try:
                        raw = await session.attempt(fb, remaining, ctx.report)
                    except (LlmUnavailableError, LlmFormatError) as exc:
                        outcome = getattr(exc, "reason", "FORMAT")
                        self._log_request(llm, n, retry_no, start, outcome, getattr(exc, "usage", None))
                        retry_no += 1
                        raise
                    self._log_request(llm, n, retry_no, start, "OK", raw.usage)
                    return raw

                try:
                    raw = await call_with_retry(
                        one,
                        deadline=deadline,
                        timer=self.timer,
                        progress=ctx.report,
                        on_request=count_request,
                    )
                except LlmFormatError as exc:
                    usage = usage + exc.usage
                    attempt = Attempt(n, None, (format_error_violation(exc.detail),), exc.detail)
                    feedback = build_retry(attempt)
                    attempts.append(Attempt(n, None, attempt.violations, exc.detail, feedback))
                    continue
                except LlmUnavailableError as exc:
                    failure = Failure(exc.reason, msg.failure_message(exc.reason, provider))
                    break
                usage = usage + raw.usage
                ctx.report("검증 중")
                draft, violations = normalize(raw, catalog, saved, classes)
                draft = fix_small_sum(draft, self.rules.sum_tolerance_pct)
                violations += check_recommendation(draft, request, catalog, self.rules, require_sources=web)
                attempt = Attempt(n, draft, tuple(violations))
                if not violations:
                    attempts.append(attempt)
                    break
                feedback = build_retry(attempt)
                attempts.append(Attempt(n, draft, tuple(violations), None, feedback))
                log.info("시도 %d 위반: %s", n, ", ".join(sorted({v.rule for v in violations})))
                if n < max_attempts:
                    ctx.report(f"규칙 위반 {len(violations)}건 — 다시 요청 중")
        except asyncio.CancelledError:
            reason = "TIMEOUT" if deadline.remaining() <= 1 else "CANCELLED"
            failure = Failure(reason, msg.failure_message(reason, provider))
            self._save(
                llm, request, requested_at, attempts, failure, usage, requests, catalog.price_date, ctx.job_id
            )
            raise
        record = self._save(
            llm, request, requested_at, attempts, failure, usage, requests, catalog.price_date, ctx.job_id
        )
        result = {"record_id": record.id, "status": record.status.value}
        if record.status is RecStatus.FAILED:
            assert record.failure is not None
            raise JobFailed(record.failure.reason, record.failure.message, result)
        return result

    def _log_request(
        self,
        llm: LlmRecommenderPort,
        n: int,
        retry_no: int,
        start: float,
        outcome: str,
        usage: LlmUsage | None,
    ) -> None:
        """RNP-13: 요청 1번 = 요약 1줄. 요청 글 · 응답 본문은 쓰지 않음 (BR-PRIV-06)."""
        u = usage or LlmUsage()
        log.info(
            "LLM 요청: %s %s 시도 %d 재시도 %d 입력 %d 출력 %d 검색 %d %.1f초 %s",
            llm.provider,
            llm.model,
            n,
            retry_no,
            u.input_tokens,
            u.output_tokens,
            u.web_searches,
            self.timer.monotonic() - start,
            outcome,
        )

    def _save(
        self,
        llm: LlmRecommenderPort,
        request: RecommendationRequest,
        requested_at: datetime,
        attempts: list[Attempt],
        failure: Failure | None,
        llm_usage: LlmUsage,
        requests: int,
        price_date: date | None,
        job_id: str,
    ) -> RecommendationRecord:
        status, final, failure = decide(attempts, failure)
        total = Usage(llm_usage.input_tokens, llm_usage.output_tokens, requests, llm_usage.web_searches)
        if llm.provider == "claude":
            total = total.with_cost(
                estimate_cost(llm.model, total.input_tokens, total.output_tokens, total.web_searches)
            )
        record = RecommendationRecord(
            request=request,
            provider=llm.provider,
            model=llm.model,
            requested_at=requested_at,
            status=status,
            attempts=tuple(attempts),
            final_attempt=final,
            failure=failure,
            price_date=price_date,
            usage=total,
            finished_at=self.clock.now(),
            job_id=job_id,
        )
        saved = self.records.save(record)
        log.info(
            "추천 기록: %s 시도 %d 요청 %d 목표 %.2f%% 성향 %s 요청문 %d자",
            status.value,
            len(attempts),
            requests,
            request.target_risk_pct,
            request.profile.value,
            len(request.free_text),
        )
        return saved

    # ---------- 결과 보기 (F4 · F8) ----------

    def outcome_view(self, record_id: int) -> OutcomeView | None:
        record = self.records.get(record_id)
        if record is None:
            return None
        attempt = record.display_attempt
        draft = attempt.draft if attempt else None
        comparison = None
        rows: list[ResultRow] = []
        general: list[Violation] = []
        if draft is not None:
            comparison = operating_compare(
                self.snapshots.latest(),
                [(ln.code, ln.name, ln.weight_pct) for ln in draft.lines],
                draft.cash_weight_pct,
            )
            codes = {ln.code for ln in draft.lines}
            for ln in draft.lines:
                cmp_row = comparison.row(ln.code) if comparison else None
                rows.append(
                    ResultRow(
                        ln,
                        cmp_row.current_ratio if cmp_row else None,
                        cmp_row.diff_ratio if cmp_row else None,
                        tuple(v for v in attempt.violations if v.target == ln.code),
                    )
                )
            general = [v for v in attempt.violations if v.target not in codes]
        current = self.targets.current()
        failure_text = record.failure.message if record.failure else None
        fallback = None
        if record.status in (RecStatus.FAILED, RecStatus.CANCELLED) and current and current.confirmed_at:
            fallback = msg.fallback_text(current.confirmed_at.astimezone(KST).date())
        return OutcomeView(
            record=record,
            attempt=attempt,
            rows=tuple(rows),
            general_violations=tuple(general),
            comparison=comparison,
            sources=draft.sources if draft else (),
            show_web_sources=record.provider == "claude",
            evidence=msg.evidence_text(record.price_date),
            usage=record.usage,
            cost_text=format_usd(record.usage.cost_usd) if record.provider == "claude" else None,
            today_requests=self.counter.count(self.today(), record.provider),
            failure_text=failure_text,
            fallback_text=fallback,
            current_target=current,
            provider_label=msg.provider_label(record.provider),
        )

    # ---------- 연결 확인 (F10, RNP-18) ----------

    async def check_connection(self) -> LlmCheckResult:
        now = self.clock.now()
        llm, key_set = self.llm, self.key_set  # 지금 저장된 선택 (BR-LLM-05)
        if not key_set:
            result = LlmCheckResult(False, now, msg.failure_message("NO_KEY", llm.provider))
        else:
            try:
                await llm.check(CHECK_TIMEOUT_S)
            except LlmUnavailableError as exc:
                text = msg.failure_message(exc.reason, llm.provider)
                if exc.reason == "API" and "모델" in str(exc):
                    text = f"{text} — 모델 이름을 확인하세요: {llm.model}"
                result = LlmCheckResult(False, now, text)
            else:
                result = LlmCheckResult(True, now, f"연결 확인됨 ({now.astimezone(KST):%H:%M})")
        self._last_check = result
        return result

    # ---------- LLM 선택 (F11, CR-1 — BR-LLM-01 ~ 06) ----------

    def llm_selection(self) -> LlmSelection:
        if self.selector is not None:
            return self.selector.selection()
        llm = self.llm
        return LlmSelection(llm.provider, llm.model)

    def _provider_key_set(self, provider: str) -> bool:
        if self.selector is not None:
            return self.selector.key_set(provider)
        return provider == self.provider and self.key_set

    def llm_settings(self, *, message: str | None = None, error: str | None = None) -> LlmSettingsView:
        """설정 화면: 제공자마다 키 설정 여부 · 웹 검색 지원, 모델 목록, 지금 선택 (US-09-AC4)."""
        chosen = self.llm_selection()
        providers = []
        for key in PROVIDERS:
            mine = chosen.provider == key
            listed = mine and is_listed(key, chosen.model)
            web = supports_web_search(key)
            key_set = self._provider_key_set(key)
            providers.append(
                ProviderChoice(
                    key=key,
                    label=msg.provider_label(key),
                    key_set=key_set,
                    web_search=web,
                    web_search_text=msg.WEB_SEARCH_LABELS[web],
                    notice=msg.provider_notice(key),
                    key_hint="" if key_set else msg.key_setup_hint(key),
                    models=options_for(key),
                    selected_model=chosen.model if listed else None,
                    custom_selected=mine and not listed,
                    custom_model=chosen.model if mine and not listed else "",
                )
            )
        return LlmSettingsView(
            providers=tuple(providers),
            selection=chosen,
            editable=self.selections is not None,
            key_note=msg.LLM_KEY_NOTE,
            message=message,
            error=error,
        )

    def save_llm_selection(self, provider: str, model: str) -> LlmSettingsView:
        """검사 → 저장 → 이전 연결 확인 결과 지움. 잘못된 값은 저장하지 않음 (US-09-AC5 · AC6)."""
        if self.selections is None:
            return self.llm_settings(error="이 실행에서는 LLM 선택을 저장할 수 없습니다")
        if not is_provider(provider):
            return self.llm_settings(error=msg.LLM_BAD_PROVIDER)
        name = clean_model_name(model)
        if name is None:
            return self.llm_settings(error=msg.LLM_BAD_MODEL)
        self.selections.save(provider, name, self.clock.now())
        self._last_check = None  # 다른 모델의 확인 결과이므로 지움 (BR-LLM-06)
        log.info("LLM 선택 저장: %s %s", provider, name)
        return self.llm_settings(message=msg.llm_saved(provider, name))
