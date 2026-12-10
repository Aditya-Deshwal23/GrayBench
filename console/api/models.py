"""Response models of the read-only console API (ui-context.md §7, Amendment 2026-12-06-UI-A1).

Conventions (D-045 (4)): every response carries ``generated_at`` (API host wall clock, labelled) and
``sources[]`` (repo-relative path, SHA-256 or commit, evidence level, observed_at); units are in
field names (``_us``, ``_ms``, ``_s``, ``_frac``, ``_pct``); an unknown value is ``null`` with a
reason, never 0. Timestamps always name their clock; values from different clocks are never
subtracted (D-038).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

Evidence = Literal["SRC", "UNIT", "SIM", "SEP", "PROXY", "K8S", "K8S-dev", "RFAULT", "CUST", "PROD"]
WallClock = Literal["api_host_wall", "runner_wall", "git_committer", "file_mtime", "record_date"]
MonoClock = Literal["runner_mono", "loadgen_mono_us", "pod_mono_us"]
Availability = Literal["available", "partial", "unavailable", "planned", "not_measured", "sealed"]
ExperimentStatus = Literal["draft", "frozen", "running", "complete", "incomplete", "unknown"]
HypothesisFamily = Literal["effects", "regret_separation", "safety", "component_retention"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TimeStamp(Model):
    """An ISO 8601 / date value with the clock that produced it."""

    value: str
    clock: WallClock


class MonoReading(Model):
    """A monotonic-clock reading; comparable only with readings of the same clock and process."""

    value: float
    clock: MonoClock


class LineRef(Model):
    path: str
    line: int | None = None
    line_end: int | None = None


class Source(Model):
    kind: Literal["file", "git", "kubectl", "derived"]
    path: str
    sha256: str | None = None
    commit: str | None = None
    evidence: Evidence | None = None
    observed_at: TimeStamp
    note: str | None = None


class EvidenceInfo(Model):
    level: Evidence
    label: str
    tooltip: str


class Envelope(Model):
    generated_at: TimeStamp
    sources: list[Source]


# ----------------------------------------------------------------------------------- shared parts


class ChainItem(Model):
    id: str
    title: str | None
    status: str | None
    evidence: str | None
    depends_on: list[str]
    source: LineRef | None
    note: str | None = None


class Planned(Model):
    """The `planned` state (D-045 (2)): what will appear, who builds it, and what it waits for."""

    availability: Literal["planned"] = "planned"
    will_show: str
    building_milestone: ChainItem
    prerequisite_chain: list[ChainItem]
    record: LineRef


class MilestoneChain(Envelope):
    """A tracker §2 task with its transitive prerequisites and their current statuses (newest
    Status-log row per task, D-029). Used by sections whose screens are not built yet."""

    building_milestone: ChainItem
    prerequisite_chain: list[ChainItem]
    record: LineRef


class RecordQuote(Model):
    record: str
    quote: str
    source: LineRef


class VerbatimRow(Model):
    header: list[str]
    cells: list[str]
    source: LineRef


# ------------------------------------------------------------------------------------------ runs


class RunAttempt(Model):
    experiment_id: str
    run_id: str
    scenario: str
    arm: str
    seed: int
    status: str
    failure_reason: str | None
    start: TimeStamp | None
    end: TimeStamp | None
    host_label: str | None
    git_commit: str | None = None
    dirty: bool | None = None
    evidence: EvidenceInfo
    state_line: LineRef | None
    run_json: str | None
    run_json_reason: str | None = None


# -------------------------------------------------------------------------------------- overview


class RepoHead(Model):
    sha: str
    sha_short: str
    subject: str
    committed_at: TimeStamp | None


class OriginMain(Model):
    sha: str
    sha_short: str
    as_of: str
    fetched_at: TimeStamp | None
    ahead: int | None
    behind: int | None


class RepoState(Model):
    branch: str | None
    head: RepoHead | None
    dirty: bool | None
    dirty_paths: int | None
    origin_main: OriginMain | None
    reason: str | None


class Milestone(Model):
    id: str
    label: str
    title: str | None
    status: str
    evidence: str
    evidence_levels: list[Evidence]
    date: str | None
    commit: str | None
    origin: Literal["status_log", "tracker_section_2"]
    source: LineRef


class GateMilestone(Model):
    id: str
    status: str | None
    source: LineRef | None


class GateQuote(Model):
    """A verbatim quote from the record that defines a gate's timing, rule or consequence.
    ``quote`` is null (with ``note``) when the record no longer contains the text."""

    role: Literal["timing", "pass", "fails_when", "consequence"]
    record: str
    authority: str
    quote: str | None
    source: LineRef
    note: str | None


class GateTest(Model):
    """A prerequisite acceptance test (tracker Appendix AT row, verbatim status and evidence)."""

    id: str
    status: str | None
    evidence: str | None
    source: LineRef | None


class Gate(Model):
    """One of the seven gates of brief §G1. ``reason`` is the short text shown next to the status;
    ``status_reason`` states the derivation rule. ``fails_when``/``then`` are the tracker §4 cells
    (null for Enforce and PREREG-R, which have no §4 row)."""

    id: str
    fails_when: str | None
    then: str | None
    source: LineRef
    status: Literal["pending", "in_progress", "blocked", "decided"]
    status_reason: str
    reason: str
    timing: list[GateQuote]
    pass_rule: list[GateQuote]
    consequence: list[GateQuote]
    tests: list[GateTest]
    milestones: list[GateMilestone]
    mapping: str
    blocked_by: list[RecordQuote]


class GateA(Model):
    notes_dir: str
    note_files: int
    complete_in_persona: int
    required: int
    pass_threshold: int
    passes: int
    verdict: str
    errors: dict[str, str]
    evidence: EvidenceInfo
    source: LineRef


class HostObserved(Model):
    run_id: str
    label: str | None
    os: str | None
    cpu_count: int | None
    docker_cpus: int | None
    docker_memory_bytes: int | None


class Host(Model):
    role: Literal["development", "measurement"]
    declared: bool
    label: str | None
    record: RecordQuote | None
    observed: HostObserved | None
    reason: str | None
    related_records: list[str]


class EvidenceCount(Model):
    level: Evidence
    label: str
    milestones: int
    experiments: int


class Overview(Envelope):
    repo: RepoState
    milestones: list[Milestone]
    gates: list[Gate]
    gate_a: GateA
    hosts: list[Host]
    latest_runs: list[RunAttempt]
    latest_runs_reason: str | None
    evidence_counts: list[EvidenceCount]


class IndexLink(Model):
    rel: str
    href: str
    title: str


class RootIndex(Envelope):
    """GET /: what this server is and where to go (no data beyond the HEAD commit)."""

    name: str
    description: str
    api_version: str
    head: RepoHead | None
    head_reason: str | None
    links: list[IndexLink]
    web_console: list[IndexLink]


# ----------------------------------------------------------------------------------- experiments


class SeedSet(Model):
    label: str
    ranges: list[str]
    count: int
    source: LineRef


class RunCounts(Model):
    planned: int | None
    done: int | None
    attempts: int | None
    failed_attempts: int | None
    reason: str | None


class FreezeRef(Model):
    path: str
    sha256: str
    kind: str


class ExperimentSummary(Model):
    id: str
    format: Literal["runner", "sim_evidence"]
    title: str | None
    title_reason: str | None
    description: str | None
    description_source: LineRef | None
    kind: str | None
    kind_source: str
    status: ExperimentStatus
    status_reason: str
    evidence: EvidenceInfo
    seeds: list[SeedSet]
    arms: list[str] | None
    scenarios: list[str] | None
    arms_scenarios_reason: str | None
    runs: RunCounts
    freeze: FreezeRef | None
    freeze_reason: str | None
    sealed: bool
    sealed_reason: str
    blocked_by: list[RecordQuote]


class PlannedExperiment(Model):
    key: str
    title: str
    planned: Planned


class ExperimentList(Envelope):
    experiments: list[ExperimentSummary]
    planned: list[PlannedExperiment]


class PreregDoc(Model):
    path: str
    sha256: str
    title: str | None
    markdown: str


class FreezeEntry(Model):
    artefact: str
    path: str | None
    sha256_recorded: str
    sha256_now: str | None
    matches: bool | None
    reason: str | None


class FreezeTable(Model):
    path: str
    sha256: str
    kind: str
    written: str | None
    note: str | None
    entries: list[FreezeEntry]
    matched: int
    total: int


class PlanCell(Model):
    scenario: str
    arm: str
    planned: int | None
    done: int
    failed_attempts: int
    latest_status: str | None


class PlanGrid(Model):
    availability: Availability
    reason: str | None
    scenarios: list[str]
    arms: list[str]
    cells: list[PlanCell]
    source: LineRef | None
    planned: Planned | None


class Deviation(Model):
    id: str | None
    text: str
    effect: str | None
    source: LineRef


class ExperimentDetail(Envelope):
    experiment: ExperimentSummary
    prereg: list[PreregDoc]
    prereg_reason: str | None
    freeze: FreezeTable | None
    freeze_reason: str | None
    plan: PlanGrid
    runs: list[RunAttempt]
    runs_reason: str | None
    deviations: list[Deviation]
    deviations_reason: str | None


# --------------------------------------------------------------------------------------- results


class StoredCount(Model):
    """A count stored in the result file under ``key``, verbatim (e.g. H8 ``sh_better``)."""

    key: str
    value: int


class Hypothesis(Model):
    """A pre-registered hypothesis: ``id`` is its label and ``name`` its kind, both verbatim
    from the prereg line ``source`` ('H8 (reported): …'). ``reason`` says why stored values are
    absent."""

    id: str
    name: str
    statement: str
    source: LineRef
    family: HypothesisFamily
    passed: bool | None
    n_pass: int | None
    needed: int | None
    wins: int | None
    losses: int | None
    counts: list[StoredCount]
    reason: str | None


class Effect(Model):
    hypothesis: str
    hypothesis_kind: str | None
    hypothesis_source: LineRef | None
    scenario: str
    arm: str
    comparator: str
    metric: str
    pct: float
    lo: float
    hi: float
    wins: int
    n: int
    p: float | None
    p_holm: float | None
    p_noninf: float | None
    p_noninf_holm: float | None
    mean_log: float | None
    sd_log: float | None
    dz: float | None
    verdict: str


class RegretSeparation(Model):
    hypothesis: str
    arm: str
    comparator: str
    arm_value: float
    arm_lo: float
    arm_hi: float
    comparator_value: float
    comparator_lo: float
    comparator_hi: float
    separated: bool


class ScenarioValue(Model):
    scenario: str
    value: float


class SafetyResult(Model):
    hypothesis: str
    false_excl_per_run_controls: list[ScenarioValue]
    max_excluded_frac: float
    max_probe_load_frac: float
    a_passed: bool
    b_passed: bool
    c_passed: bool
    passed: bool


class Retention(Model):
    """H9 component retention for one ablation arm, exactly as stored (``gate5_eval.json`` H9);
    its paired rows (ablation vs the full arm) are in ``effects`` with hypothesis H9."""

    hypothesis: str
    ablation: str
    comparator: str
    sig_worse_without: list[str]
    sig_better_without: list[str]
    retained_with_evidence: bool
    worst_case_regret: float | None
    rows: int


class RegretRow(Model):
    arm: str
    metric: str
    value: float
    lo: float | None
    hi: float | None
    worst_scenario: str | None


class Flag(Model):
    id: str
    value: bool
    text: str | None
    source: LineRef | None


class ArmFlag(Model):
    arm: str
    passed: bool


class StoredDecision(Model):
    key: str
    value: str
    source: LineRef


class MetricValue(Model):
    name: str
    value: float | None


class SecondaryRow(Model):
    scenario: str
    arm: str
    values: list[MetricValue]


class ClassSummary(Model):
    class_name: str
    records: int
    non_2xx: int
    dropped: int
    p50_latency_us_2xx: int | None
    p99_latency_us_2xx: int | None


class RawCheck(Model):
    path: str
    manifest_path: str
    sha256_recorded: str | None
    sha256_now: str | None
    bytes_recorded: int | None
    bytes_now: int | None
    matches: bool
    reason: str | None


class RunSummary(Model):
    run_id: str
    scenario: str
    arm: str
    seed: int
    status: str
    availability: Availability
    reason: str | None
    scope: str
    complete: bool | None
    records: int | None
    non_2xx: int | None
    dropped_client_overload: int | None
    per_class: list[ClassSummary]
    raw: RawCheck | None


class Results(Envelope):
    experiment_id: str
    evidence: EvidenceInfo
    availability: Availability
    reason: str | None
    sealed: bool
    runs_total: int | None
    runs_remaining: int | None
    sealed_reason: str
    seeds: list[SeedSet]
    verdict_rule: str
    hypotheses: list[Hypothesis]
    effects: list[Effect]
    regret_separation: list[RegretSeparation]
    safety: list[SafetyResult]
    retention: list[Retention]
    regret: list[RegretRow]
    r2: list[ArmFlag]
    r2_rule: Flag | None
    decision_flags: list[Flag]
    stored_decisions: list[StoredDecision]
    secondary: list[SecondaryRow]
    secondary_source: str | None
    run_summaries: list[RunSummary]
    planned: Planned | None


# ------------------------------------------------------------------------- acceptance, seeds, audit


class AcceptanceRow(Model):
    id: str
    requirement: str
    pass_criterion: str
    gate: str
    status: str
    evidence: str
    source: LineRef


class Acceptance(Envelope):
    rows: list[AcceptanceRow]
    total: int


class SeedBlockModel(Model):
    start: int
    end: int


class SeedRow(Model):
    range: str
    use: str
    source_text: str
    registered: str
    blocks: list[SeedBlockModel]
    context: str | None
    source: LineRef


class UsageNote(Model):
    text: str
    source: LineRef


class Seeds(Envelope):
    rows: list[SeedRow]
    usage_notes: list[UsageNote]
    next_free_block: SeedBlockModel | None
    next_free_rule: str


class AuditEvent(Model):
    time: TimeStamp | None
    type: str
    subject: str
    details: str
    actor: str | None
    evidence: EvidenceInfo
    source_ref: LineRef


class PlannedType(Model):
    type: str
    planned: Planned


class AuditFilters(Model):
    type: list[str]
    since: str | None
    run: str | None


class Audit(Envelope):
    events: list[AuditEvent]
    total: int
    filters: AuditFilters
    types_available: list[str]
    planned_types: list[PlannedType]
    coverage_notes: list[str]


# ------------------------------------------------------------------------------- picker and noise


class CatalogMetric(Model):
    metric: str
    unit_type: str
    window: str
    source: str
    freshness: str
    line: int


class PickerState(Envelope):
    availability: Literal["planned"]
    what: str
    planned: Planned
    catalog: list[CatalogMetric]
    catalog_source: LineRef
    amendment_additions: list[str]
    amendment_source: LineRef


class StatusRowModel(Model):
    task: str
    status: str
    evidence: str
    date: str | None
    commit: str | None
    source: LineRef


class TestbedNoise(Envelope):
    availability: Literal["not_measured"]
    reason: str
    reason_records: list[RecordQuote]
    evidence_note: str
    acceptance_rows: list[AcceptanceRow]
    status_rows: list[StatusRowModel]
    planned: Planned


# ---------------------------------------------------------------------------- series, share, runs


class Phase(Model):
    start_s: float
    end_s: float
    target_rate_per_s: float | None
    scheduled: int | None
    sent: int | None
    achieved_rate_per_s: float | None


class SeriesPoint(Model):
    t_start_s: float
    t_end_s: float
    value_us: int | None
    value_ms: float | None
    n_2xx: int
    n_non2xx: int
    p99_equals_max: bool | None
    reason: str | None


class ClassSeries(Model):
    class_name: str
    slo_ms: int | None
    points: list[SeriesPoint]


class ClassQuantiles(Model):
    class_name: str
    scope: Literal["run", "measured_window"]
    n_2xx: int
    n_non2xx: int
    p50_latency_us_2xx: int | None
    p99_latency_us_2xx: int | None


class ScheduledFault(Model):
    fault: str
    label: Literal["scheduled"]
    pod_index: int | None
    pod_index_seed: int | None
    start_s: float
    duration_s: float
    lead_s: float
    lag_s: float
    window_start_s: float
    window_end_s: float
    ramp_ms: int
    params_ref: str
    note: str


class FaultAlignment(Model):
    fault: str | None
    scheduled_start: MonoReading | None
    ack_start: MonoReading | None
    scheduled_stop: MonoReading | None
    ack_stop: MonoReading | None
    start_alignment_error_ms: float | None
    stop_alignment_error_ms: float | None
    actual_start_wall: TimeStamp | None
    actual_stop_wall: TimeStamp | None
    lead_s: float | None
    lag_s: float | None


class FaultdEvent(Model):
    pod_uid: str
    fault: str | None
    phase: str | None
    params: JsonValue
    effective: JsonValue
    t_pod_us_opaque: int | None
    wall_opaque: str | None
    source: LineRef


class FaultsInfo(Model):
    scheduled: list[ScheduledFault]
    scheduled_source: LineRef | None
    spec_at_run_commit: Literal["equal", "different", "unknown"]
    spec_at_run_commit_reason: str | None
    alignment: list[FaultAlignment]
    faultd_events: list[FaultdEvent]
    clock_note: str


class RunMeta(Model):
    experiment_id: str
    run_id: str
    scenario: str | None
    arm: str | None
    seed: int | None
    status: str | None
    evidence: EvidenceInfo
    start: TimeStamp | None
    end: TimeStamp | None
    git_commit: str | None
    dirty: bool | None
    host_label: str | None


class Series(Envelope):
    run: RunMeta
    availability: Availability
    reason: str | None
    metric: Literal["p99", "p50"]
    bin_s: int
    method: str
    clock: str
    t0_us: int | None
    phases: list[Phase]
    measured_window: Phase | None
    classes: list[ClassSeries]
    totals: list[ClassQuantiles]
    faults: FaultsInfo | None
    raw: RawCheck | None


class ShareCell(Model):
    pod: str
    count: int
    frac: float | None
    deviates_gt_50pct: bool | None


class ShareClass(Model):
    class_name: str
    total: int
    cells: list[ShareCell]


class ShareWindow(Model):
    t_start_s: float
    t_end_s: float
    classes: list[ShareClass]


class Share(Envelope):
    run: RunMeta
    availability: Availability
    reason: str | None
    window_s: int
    method: str
    pods: list[str]
    n_pods: int
    fair_share_frac: float | None
    windows: list[ShareWindow]
    whole_run: list[ShareClass]
    raw: RawCheck | None


class CurrentRun(Envelope):
    state: Literal["running", "idle"]
    run: RunMeta | None
    last_run: RunMeta | None
    t_elapsed_s: float | None
    t_elapsed_note: str
    t_elapsed_reason: str | None
    t_planned_s: float | None
    faults: list[ScheduledFault]
    reason: str | None


# ----------------------------------------------------------------------------------------- testbed


class Condition(Model):
    type: str
    status: str
    reason: str | None
    observed_generation: int | None
    last_transition_time: str | None


class ContainerInfo(Model):
    name: str
    image: str | None
    image_id: str | None
    ready: bool | None
    restart_count: int | None
    state: str | None


class PodInfo(Model):
    namespace: str
    name: str
    uid: str | None
    phase: str | None
    ready: str
    restarts: int
    node: str | None
    containers: list[ContainerInfo]
    app_labels: dict[str, str]


class NodeInfo(Model):
    name: str
    ready: bool | None
    kubelet_version: str | None
    roles: list[str]


class DeploymentInfo(Model):
    namespace: str
    name: str
    replicas: int | None
    ready_replicas: int | None
    updated_replicas: int | None
    available_replicas: int | None
    generation: int | None
    observed_generation: int | None
    app_labels: dict[str, str]


class ServicePort(Model):
    name: str | None
    port: int | None
    target_port: str | None
    protocol: str | None


class ServiceInfo(Model):
    namespace: str
    name: str
    type: str | None
    ports: list[ServicePort]
    app_labels: dict[str, str]


class EndpointSliceInfo(Model):
    namespace: str
    name: str
    service: str | None
    endpoints: int
    ready_endpoints: int


class GatewayClassInfo(Model):
    name: str
    controller: str | None
    generation: int | None
    conditions: list[Condition]


class ListenerInfo(Model):
    name: str | None
    port: int | None
    protocol: str | None


class GatewayInfo(Model):
    namespace: str
    name: str
    class_name: str | None
    generation: int | None
    addresses: list[str]
    listeners: list[ListenerInfo]
    conditions: list[Condition]


class RouteParent(Model):
    parent: str
    controller: str | None
    conditions: list[Condition]


class RouteRule(Model):
    matches: list[str]
    backends: list[str]
    timeout_request: str | None


class HTTPRouteInfo(Model):
    namespace: str
    name: str
    generation: int | None
    class_name: str | None
    parents: list[RouteParent]
    rules: list[RouteRule]


class LiveTopology(Model):
    availability: Availability
    reason: str | None
    context: str
    namespaces: list[str]
    evidence: EvidenceInfo
    observed_at: TimeStamp | None
    nodes: list[NodeInfo]
    gateway_classes: list[GatewayClassInfo]
    gateways: list[GatewayInfo]
    httproutes: list[HTTPRouteInfo]
    pods: list[PodInfo]
    deployments: list[DeploymentInfo]
    services: list[ServiceInfo]
    endpointslices: list[EndpointSliceInfo]


class RouteClass(Model):
    name: str
    method: str
    path: str
    slo_ms: int
    route_timeout_ms: int


class VersionTable(Model):
    heading: str | None
    header: list[str]
    rows: list[VerbatimRow]
    source: LineRef


class RecordSection(Model):
    title: str
    level: int
    markdown: str
    source: LineRef


class EGVersion(Model):
    pinned: str | None
    pinned_source: LineRef | None
    live_controller_image: str | None
    live_reason: str | None


class Testbed(Envelope):
    live: LiveTopology
    eg_version: EGVersion
    classes: list[RouteClass]
    classes_hash: str | None
    versions: list[VersionTable]
    records: list[RecordSection]
    hosts: list[Host]
    arms: Planned


# ------------------------------------------------------------------------------- stream payloads


class RunStateEvent(Model):
    experiment_id: str
    run_id: str
    status: str
    scenario: str | None
    arm: str | None
    seed: int | None
    start: TimeStamp | None
    end: TimeStamp | None
    evidence: EvidenceInfo
    source: LineRef
    resumed: bool | None = None
    note: str | None = None


class FaultEvent(Model):
    run_id: str
    pod_uid: str
    fault: str | None
    phase: str | None
    params: JsonValue
    effective: JsonValue
    t_pod_us_opaque: int | None
    wall_opaque: str | None
    clock_note: str
    source: LineRef


class HeartbeatEvent(Model):
    generated_at: TimeStamp
    buffer_oldest_id: int | None
    buffer_newest_id: int | None
    planned_events: list[str]


# ------------------------------------------------------------- console testbed run (D-067, UI-A3)

DemoStatus = Literal["running", "passed", "failed", "stopped", "interrupted"]
DemoStepState = Literal["pending", "active", "done", "failed", "skipped"]
DemoCleanupState = Literal["pending", "confirmed", "leftovers", "not_checked"]
DemoFixtureName = Literal["manifest", "recorded-run", "routing-proof", "simulation"]


class DemoRecovery(Model):
    """What fixes a refused preflight check: plain words and, where one exists, a terminal command
    for the user to run (the console never runs it)."""

    text: str
    command: str | None


class DemoCheck(Model):
    """One preflight check; ``passed`` is None when the check could not be made (reason given)."""

    id: str
    title: str
    passed: bool | None
    detail: str
    recovery: DemoRecovery | None


class DemoProfile(Model):
    """The one allow-listed run profile (D-067 (4)); every value is fixed by the server."""

    id: Literal["healthy-functional-check"]
    title: str
    description: str
    target_context: str
    namespace: str
    machine: str
    script: str
    mode: str
    seed: int
    rate_per_s: float
    duration_s: float
    warmup_s: float
    fault: str
    routing: str
    output_dir: str
    creates: list[str]
    hard_limit_s: float
    label: str
    evidence: EvidenceInfo
    decision: LineRef


class DemoPreflight(Envelope):
    profile: DemoProfile
    ready: bool
    refusal: str | None
    checks: list[DemoCheck]
    active_run: str | None


class DemoStartRequest(Model):
    """The whole body of POST /v1/demo/runs: nothing else is accepted (extra keys are refused)."""

    profile: Literal["healthy-functional-check"]
    confirm: Literal[True]


class DemoStep(Model):
    id: Literal["preflight", "pods", "load", "checks", "cleanup"]
    title: str
    state: DemoStepState
    started_at: TimeStamp | None
    detail: str | None


class DemoScriptCheck(Model):
    """One check line printed by the script (``check <name>: PASS|FAIL <detail>``), verbatim."""

    name: str
    passed: bool
    detail: str


class DemoClassResult(Model):
    name: str
    requests: int
    non2xx: int
    p50_ms: float | None
    p99_ms: float | None
    mean_ms: float | None
    max_ms: float | None
    target_ms: int | None
    p99_within_target: bool | None


class DemoResults(Model):
    """The run's own report (svc_report.json and loadgen_summary.json), measured window only."""

    window_s: list[float]
    window_clock: Literal["loadgen_mono_us"]
    rate_per_s: float | None
    achieved_rate_per_s: float | None
    scheduled: int | None
    sent: int | None
    requests: int | None
    statuses: dict[str, int]
    classes: list[DemoClassResult]


class DemoCleanup(Model):
    state: DemoCleanupState
    detail: str
    leftovers: list[str]
    commands: list[str]


class DemoRun(Model):
    run_id: str
    profile_id: str
    status: DemoStatus
    label: str
    evidence: EvidenceInfo
    machine: str
    seed: int
    rate_per_s: float
    planned_load_s: float
    started_at: TimeStamp
    ended_at: TimeStamp | None
    elapsed_s: float | None
    elapsed_note: str
    load_started_at: TimeStamp | None
    script_run_id: str | None
    exit_code: int | None
    summary: str | None
    failure: str | None
    steps: list[DemoStep]
    checks: list[DemoScriptCheck]
    results: DemoResults | None
    cleanup: DemoCleanup
    output_dir: str
    log_tail: list[str]


class DemoRunView(Envelope):
    run: DemoRun


class DemoRunList(Envelope):
    runs: list[DemoRun]
    active_run: str | None


class DemoFixture(Envelope):
    """A committed demo-data fixture (console/demo-data/v1), served verbatim."""

    name: DemoFixtureName
    contract: str
    label: str | None
    sha256: str
    manifest_sha256: str | None
    matches_manifest: bool | None
    fixture: JsonValue
