"""Experiments: runner-format folders (``experiments/<id>/``) and the frozen simulator evidence.

Runner-format experiments are read with the runner's own parsers (``graybench_runner.spec`` with the
seed registry, ``orchestrate.plan``). Raw run data is git-ignored, so every raw file is checked
against the tracked ``raw/manifest.json`` (bytes and SHA-256) before use; a missing or different
file makes the value "unavailable" with the reason. Simulator evidence (``sim-gb5``, ``sim-gate4``,
``sim-gate3``) is read from the frozen result files and is always labelled SIM.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from graybench_runner import orchestrate
from graybench_runner import spec as runner_spec
from graybench_runner.seeds import SeedRegistryError

from console.api.core import OutsideRootError, evidence_info, redact
from console.api.mdparse import tables
from console.api.milestones import blocking_quote
from console.api.models import (
    ArmFlag,
    Availability,
    ClassSummary,
    Deviation,
    Effect,
    Evidence,
    ExperimentDetail,
    ExperimentList,
    ExperimentStatus,
    ExperimentSummary,
    Flag,
    FreezeEntry,
    FreezeRef,
    FreezeTable,
    Hypothesis,
    HypothesisFamily,
    LineRef,
    MetricValue,
    PlanCell,
    PlanGrid,
    Planned,
    PlannedExperiment,
    PreregDoc,
    RawCheck,
    RecordQuote,
    RegretRow,
    RegretSeparation,
    Results,
    Retention,
    RunAttempt,
    RunCounts,
    RunSummary,
    SafetyResult,
    ScenarioValue,
    SecondaryRow,
    SeedSet,
    StoredCount,
    StoredDecision,
    TimeStamp,
)
from console.api.planned import planned
from console.api.records import SEED_REGISTRY, TRACKER, first_heading, section_by_title
from console.api.repo import Repo, SourceLog

INDEX = "PROJECT_FILE_INDEX.md"
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$")
EXPERIMENT_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
# Gate A is an interview kit, not an experiment; it appears in /v1/overview (task C1).
NOT_EXPERIMENTS = frozenset({"gate-a"})
SEALING_KINDS = frozenset({"confirmatory", "realism"})
SEALING_RULE = (
    "Sealed while a pre-registered (prereg.md) or confirmatory/realism run set is incomplete "
    "(ui-context §2.6 and §5.4; code-standards §9): the API returns no effects until every planned "
    "run has finished."
)
DEV_HOST_RULE = (
    "Testbed runs are labelled K8S-dev until a measurement host is declared by a D-row (D-042: the "
    "development host establishes functional correctness, never measured claims)."
)
VERDICT_RULE = (
    "Verdict text from the stored 95 % interval of the % change, arm vs comparator (lower is "
    "better): hi < 0 → 'better (interval below 0)'; lo > 0 → 'worse (interval above 0)'; otherwise "
    "'no detectable difference' (ui-context §5.4). Hypothesis pass/fail is the stored flag."
)
SUMMARY_SCOPE = (
    "every record of requests.jsonl.gz (warm-up included), exactly as collect.py writes "
    "summary.json; 2xx latency = t_done_us − t_send_us on the loadgen clock; nearest rank"
)
RAW_IGNORED = "raw run data is git-ignored; the tracked manifest lists it"


def ranges(seeds: list[int]) -> list[str]:
    """Contiguous ranges of sorted unique seeds, e.g. [1, 2, 3, 7] → ['1–3', '7']."""
    out: list[str] = []
    values = sorted(set(seeds))
    if not values:
        return out
    start = prev = values[0]
    for value in values[1:]:
        if value == prev + 1:
            prev = value
            continue
        out.append(f"{start}–{prev}" if start != prev else str(start))
        start = prev = value
    out.append(f"{start}–{prev}" if start != prev else str(start))
    return out


def line_of(text: str, needle: str) -> int | None:
    for number, line in enumerate(text.splitlines(), start=1):
        if needle in line:
            return number
    return None


def verdict(lo: float, hi: float) -> str:
    if hi < 0:
        return "better (interval below 0)"
    if lo > 0:
        return "worse (interval above 0)"
    return "no detectable difference"


def as_int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def as_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def as_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def as_dict(value: object) -> dict[str, object]:
    return {str(k): v for k, v in value.items()} if isinstance(value, dict) else {}


def as_list(value: object) -> list[object]:
    return list(value) if isinstance(value, list) else []


def pair(value: object) -> tuple[float, float] | None:
    items = as_list(value)
    if len(items) != 2:
        return None
    lo, hi = as_float(items[0]), as_float(items[1])
    return (lo, hi) if lo is not None and hi is not None else None


def index_description(repo: Repo, log: SourceLog, prefix: str) -> tuple[str, LineRef] | None:
    """Purpose column of the first PROJECT_FILE_INDEX row whose path cell starts with ``prefix``."""
    loaded = repo.text(INDEX)
    if loaded is None:
        return None
    text, snap = loaded
    for table in tables(text):
        if not table.header or table.header[0] != "Path":
            continue
        for row in table.rows:
            if row.cells and row.cells[0].startswith(prefix) and len(row.cells) > 2:
                log.file(snap, "SRC")
                return row.cells[2], LineRef(path=INDEX, line=row.line)
    return None


def d042_block(repo: Repo) -> list[RecordQuote]:
    loaded = repo.tracker()
    if loaded is None:
        return []
    row = loaded[0].decision("D-042")
    quote = blocking_quote(row)
    if row is None or quote is None:
        return []
    return [RecordQuote(record="D-042", quote=quote, source=LineRef(path=TRACKER, line=row.line))]


# --------------------------------------------------------------------------- runner-format folders


@dataclass(frozen=True)
class StateRow:
    line: int
    scenario: str
    arm: str
    seed: int
    run_id: str
    status: str
    failure_reason: str | None


def parse_state(text: str) -> tuple[list[StateRow], list[str]]:
    """Rows of raw/state.jsonl (one per attempt, append-only) and the lines that did not parse."""
    rows: list[StateRow] = []
    problems: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = as_dict(json.loads(line))
        except json.JSONDecodeError:
            problems.append(f"line {number}: not JSON")
            continue
        scenario, arm = as_str(item.get("scenario")), as_str(item.get("arm"))
        run_id, status = as_str(item.get("run_id")), as_str(item.get("status"))
        seed = as_int(item.get("seed"))
        if scenario is None or arm is None or run_id is None or status is None or seed is None:
            problems.append(f"line {number}: missing scenario, arm, seed, run_id or status")
            continue
        reason = as_str(item.get("failure_reason"))
        rows.append(StateRow(number, scenario, arm, seed, run_id, status, reason))
    return rows, problems


@dataclass
class Runner:
    id: str
    folder: str
    spec: dict[str, object] | None = None
    spec_rel: str | None = None
    spec_error: str | None = None
    plan: list[tuple[str, str, int]] | None = None
    plan_error: str | None = None
    prereg_rel: str | None = None
    freeze_rel: str | None = None
    draft_freeze_rel: str | None = None
    config_rel: str | None = None
    config: dict[str, object] = field(default_factory=dict)
    state: list[StateRow] | None = None
    state_rel: str | None = None
    state_problems: list[str] = field(default_factory=list)
    manifest: dict[str, object] | None = None
    manifest_rel: str | None = None
    runs: dict[str, dict[str, object]] = field(default_factory=dict)


def runner_ids(repo: Repo) -> list[str]:
    base = repo.settings.root / "experiments"
    if not base.is_dir():
        return []
    out = []
    for child in sorted(base.iterdir()):
        if not child.is_dir() or child.name in NOT_EXPERIMENTS:
            continue
        if not EXPERIMENT_ID.match(child.name):
            continue
        if (child / "experiment.yaml").is_file() or (child / "prereg.md").is_file():
            out.append(child.name)
    return out


def load_runner(repo: Repo, log: SourceLog, exp_id: str) -> Runner:
    folder = f"experiments/{exp_id}"
    r = Runner(exp_id, folder)
    spec_rel = f"{folder}/experiment.yaml"
    spec_snap = repo.files.snapshot(spec_rel)
    if spec_snap is not None:
        r.spec_rel = spec_rel
        log.file(spec_snap, "SRC")
        try:
            r.spec = runner_spec.parse(spec_snap.data, repo.files.path(SEED_REGISTRY))
        except (runner_spec.ExperimentSpecError, SeedRegistryError, OSError) as error:
            r.spec_error = redact(str(error), repo.settings.root)
        if r.spec is not None:
            try:
                r.plan = [(k.scenario, k.arm, k.seed) for k in orchestrate.plan(r.spec)]
            except orchestrate.OrchestrationError as error:
                r.plan_error = str(error)
    for name in ("prereg.md", "FREEZE.json"):
        rel = f"{folder}/{name}"
        snap = repo.files.snapshot(rel)
        if snap is None:
            continue
        log.file(snap, "SRC")
        if name == "prereg.md":
            r.prereg_rel = rel
        else:
            r.freeze_rel = rel
    drafts = repo.files.glob(f"{folder}/FREEZE-*DRAFT*.json")
    r.draft_freeze_rel = drafts[0] if drafts else None
    configs = repo.files.glob(f"{folder}/*-CONFIG.json")
    if configs:
        loaded = repo.json(configs[0])
        if loaded is not None:
            r.config_rel, r.config = configs[0], as_dict(loaded[0])
            log.file(loaded[1], "SRC")
    state_rel = f"{folder}/raw/state.jsonl"
    state = repo.text(state_rel)
    if state is not None:
        r.state_rel = state_rel
        r.state, r.state_problems = parse_state(state[0])
        log.file(state[1], "K8S-dev", "runner attempt log (append-only)")
    manifest_rel = f"{folder}/raw/manifest.json"
    manifest = repo.json(manifest_rel)
    if manifest is not None:
        r.manifest_rel, r.manifest = manifest_rel, as_dict(manifest[0])
        log.file(manifest[1], "SRC", "tracked manifest of raw files (bytes, SHA-256)")
    for row in r.state or []:
        if RUN_ID.match(row.run_id):
            run_json = repo.json(f"{folder}/raw/{row.run_id}/run.json")
            if run_json is not None:
                r.runs[row.run_id] = as_dict(run_json[0])
                log.file(run_json[1], "K8S-dev")
    return r


def raw_check(repo: Repo, r: Runner, run_id: str, name: str) -> RawCheck:
    """Compare a raw file with its raw/manifest.json entry (bytes and SHA-256)."""
    key = f"raw/{run_id}/{name}"
    path = f"{r.folder}/{key}"
    manifest_path = r.manifest_rel or f"{r.folder}/raw/manifest.json"
    entry = as_dict((r.manifest or {}).get(key))
    recorded_sha, recorded_bytes = as_str(entry.get("sha256")), as_int(entry.get("bytes"))
    snap = repo.files.snapshot(path) if RUN_ID.match(run_id) else None
    reason: str | None = None
    if r.manifest is None:
        reason = f"{manifest_path} is not present"
    elif recorded_sha is None:
        reason = f"{key} is not listed in {manifest_path}"
    elif snap is None:
        reason = f"{path} is not present on this machine ({RAW_IGNORED})"
    elif snap.sha256 != recorded_sha or snap.size != recorded_bytes:
        reason = f"{path} differs from {manifest_path} (bytes or SHA-256)"
    return RawCheck(
        path=path,
        manifest_path=manifest_path,
        sha256_recorded=recorded_sha,
        sha256_now=snap.sha256 if snap else None,
        bytes_recorded=recorded_bytes,
        bytes_now=snap.size if snap else None,
        matches=reason is None,
        reason=reason,
    )


def runner_wall(value: object) -> TimeStamp | None:
    item = as_dict(value)
    text = as_str(item.get("value"))
    return (
        TimeStamp(value=text, clock="runner_wall")
        if text and item.get("clock") == "runner_wall"
        else None
    )


def host_label(run: dict[str, object]) -> str | None:
    host = as_dict(run.get("host"))
    if host.get("os") == "Darwin":
        return "development host (D-042) — not a measured result"
    return as_str(host.get("label"))


def attempts(repo: Repo, r: Runner) -> list[RunAttempt]:
    out: list[RunAttempt] = []
    for row in r.state or []:
        run = r.runs.get(row.run_id)
        run_rel = f"{r.folder}/raw/{row.run_id}/run.json"
        reason = redact(row.failure_reason, repo.settings.root) if row.failure_reason else None
        out.append(
            RunAttempt(
                experiment_id=r.id,
                run_id=row.run_id,
                scenario=row.scenario,
                arm=row.arm,
                seed=row.seed,
                status=row.status,
                failure_reason=reason,
                start=runner_wall(run.get("start")) if run else None,
                end=runner_wall(run.get("end")) if run else None,
                host_label=host_label(run) if run else None,
                git_commit=as_str(run.get("git_commit")) if run else None,
                dirty=dirty if run and isinstance(dirty := run.get("dirty"), bool) else None,
                evidence=evidence_info("K8S-dev"),
                state_line=LineRef(path=r.state_rel or "", line=row.line),
                run_json=run_rel if run else None,
                run_json_reason=None
                if run
                else f"{run_rel} is not present on this machine ({RAW_IGNORED})",
            )
        )
    return out


def latest_rows(state: list[StateRow]) -> dict[tuple[str, str, int], StateRow]:
    latest: dict[tuple[str, str, int], StateRow] = {}
    for row in state:
        latest[(row.scenario, row.arm, row.seed)] = row
    return latest


def _spec_seeds(repo: Repo, r: Runner) -> list[SeedSet]:
    if r.spec is None or r.spec_rel is None:
        return []
    seeds = [s for s in as_list(as_dict(r.spec.get("seeds")).get("list")) if isinstance(s, int)]
    loaded = repo.text(r.spec_rel)
    line = line_of(loaded[0], "seeds:") if loaded else None
    source = LineRef(path=r.spec_rel, line=line)
    return [
        SeedSet(
            label="experiment.yaml seeds", ranges=ranges(seeds), count=len(seeds), source=source
        )
    ]


def _config_seeds(repo: Repo, r: Runner) -> list[SeedSet]:
    if not r.config or r.config_rel is None:
        return []
    loaded = repo.text(r.config_rel)
    text = loaded[0] if loaded else ""
    sets: list[tuple[str, str, object]] = [
        ("pair seeds", '"pair_seeds"', r.config.get("pair_seeds")),
        ("A/A seeds", '"aa_seeds"', r.config.get("aa_seeds")),
        ("calibration arm", '"calibration"', as_dict(r.config.get("calibration")).get("seeds")),
        ("pilot (R_B0 only)", '"pilot"', as_dict(r.config.get("pilot")).get("seeds")),
    ]
    out: list[SeedSet] = []
    for label, needle, value in sets:
        seeds = [s for s in as_list(value) if isinstance(s, int)]
        if seeds:
            source = LineRef(path=r.config_rel, line=line_of(text, needle))
            out.append(SeedSet(label=label, ranges=ranges(seeds), count=len(seeds), source=source))
    return out


@dataclass(frozen=True)
class Counts:
    planned: int | None
    done: int | None
    attempts: int | None
    failed: int | None
    reason: str | None
    complete: bool


def runner_counts(r: Runner) -> Counts:
    planned_n = len(r.plan) if r.plan is not None else None
    reasons: list[str] = []
    done: int | None
    total: int | None
    failed: int | None
    if r.state is not None:
        latest = latest_rows(r.state)
        done = sum(
            1
            for key, row in latest.items()
            if row.status == "ok" and (r.plan is None or key in r.plan)
        )
        total = len(r.state)
        failed = sum(1 for row in r.state if row.status != "ok")
        reasons += r.state_problems
    elif r.manifest is not None:
        done = total = failed = None
        reasons.append(f"{r.folder}/raw/state.jsonl is not present on this machine ({RAW_IGNORED})")
    else:
        done = total = failed = 0
        reasons.append("no runs recorded (no raw/state.jsonl and no raw/manifest.json)")
    if planned_n is None:
        reasons.append(
            r.plan_error or r.spec_error or "planned runs unknown: no experiment.yaml yet"
        )
    complete = planned_n is not None and done is not None and done == planned_n
    return Counts(planned_n, done, total, failed, "; ".join(reasons) or None, complete)


def runner_summary(repo: Repo, log: SourceLog, r: Runner) -> ExperimentSummary:
    kind = as_str((r.spec or {}).get("kind"))
    if kind is not None:
        kind_source = f"{r.spec_rel}: kind"
    elif r.prereg_rel and "realism" in r.id:
        kind = "realism"
        kind_source = "no experiment.yaml yet; 'realism' from the folder name and the prereg title"
    else:
        kind_source = "no experiment.yaml"
    title: str | None = None
    if r.prereg_rel:
        loaded = repo.text(r.prereg_rel)
        heading = first_heading(loaded[0]) if loaded else None
        title = heading[0] if heading else None
    description = index_description(repo, log, f"`{r.folder}/")
    arms = list(as_dict((r.spec or {}).get("arms")).keys()) or None
    scenarios = list(as_dict((r.spec or {}).get("scenarios")).keys()) or None
    counts = runner_counts(r)
    running = any(run.get("status") == "running" for run in r.runs.values())
    status: ExperimentStatus
    if running:
        status, status_reason = "running", "a run.json has status running"
    elif counts.complete:
        status, status_reason = "complete", f"{counts.done} of {counts.planned} planned runs ok"
    elif r.freeze_rel:
        status, status_reason = "frozen", f"{r.freeze_rel} exists; runs incomplete"
    elif r.draft_freeze_rel or r.prereg_rel:
        status = "draft"
        status_reason = f"pre-registration DRAFT ({r.draft_freeze_rel or r.prereg_rel})"
    elif r.state is None and r.manifest is not None:
        status, status_reason = "unknown", counts.reason or ""
    else:
        status, status_reason = "incomplete", "runs incomplete or not started"
    freeze: FreezeRef | None = None
    for rel, label in (
        (r.freeze_rel, "FREEZE.json"),
        (r.draft_freeze_rel, "draft stamp (not FREEZE.json)"),
    ):
        snap = repo.files.snapshot(rel) if rel else None
        if snap is not None and freeze is None:
            log.file(snap, "SRC")
            freeze = FreezeRef(path=snap.rel, sha256=snap.sha256, kind=label)
    freeze_reason = None
    if freeze is None:
        freeze_reason = (
            "kind smoke: graybench run verifies a freeze only for other kinds (orchestrate.run)"
            if kind == "smoke"
            else "no FREEZE.json yet"
        )
    pre_registered = r.prereg_rel is not None or kind in SEALING_KINDS
    level: Evidence = "K8S-dev" if r.state or r.manifest else "SRC"
    return ExperimentSummary(
        id=r.id,
        format="runner",
        title=title,
        title_reason=None
        if title
        else "no prereg.md (spec.py: kind smoke needs none) and experiment.yaml has no title",
        description=description[0] if description else None,
        description_source=description[1] if description else None,
        kind=kind,
        kind_source=kind_source,
        status=status,
        status_reason=status_reason,
        evidence=evidence_info(level),
        seeds=_spec_seeds(repo, r) or _config_seeds(repo, r),
        arms=arms,
        scenarios=scenarios,
        arms_scenarios_reason=None
        if arms
        else (r.spec_error or "no experiment.yaml yet (written in P-M2.3b for B0)"),
        runs=RunCounts(
            planned=counts.planned,
            done=counts.done,
            attempts=counts.attempts,
            failed_attempts=counts.failed,
            reason=counts.reason,
        ),
        freeze=freeze,
        freeze_reason=freeze_reason,
        sealed=pre_registered and not counts.complete,
        sealed_reason=SEALING_RULE
        if pre_registered
        else "not sealed: no prereg.md and kind is not confirmatory or realism",
        blocked_by=d042_block(repo) if r.prereg_rel and not counts.complete else [],
    )


# ---------------------------------------------------------------------- frozen simulator evidence


@dataclass(frozen=True)
class SimDef:
    id: str
    prereg: tuple[str, ...]
    eval_json: str
    by_seed_csv: str
    secondary_csv: str
    freeze: str
    freeze_kind: str
    freeze_base: Callable[[str], str]
    index_prefix: str
    kind_source: str


def package_path(key: str) -> str:
    """PREREG5_STAMP / FREEZE5 keys: 'gb5/X' → sim/gb5/X, 'frozen/X' → sim/frozen/X."""
    return f"sim/{key}"


def frozen_path(key: str) -> str:
    """FREEZE3 / PREREG4_STAMP keys are relative to sim/frozen."""
    return f"sim/frozen/{key}"


SIMS: dict[str, SimDef] = {
    "sim-gb5": SimDef(
        "sim-gb5",
        ("sim/gb5/PREREG5.md",),
        "sim/gb5/results/gate5_eval.json",
        "sim/gb5/results/conf.csv",
        "sim/gb5/results/conf_secondary.csv",
        "sim/gb5/FREEZE5_MANIFEST.json",
        "freeze manifest (FREEZE5)",
        package_path,
        "`sim/gb5/`",
        "sim/gb5/PREREG5.md:33 — confirmatory 72000–72029 (30 paired seeds)",
    ),
    "sim-gate4": SimDef(
        "sim-gate4",
        ("sim/frozen/PREREG4.md",),
        "sim/frozen/results4/gate4_eval.json",
        "sim/frozen/results4/test4_by_seed.csv",
        "sim/frozen/results4/secondary_means.csv",
        "sim/frozen/PREREG4_STAMP.json",
        "prereg stamp (PREREG4)",
        frozen_path,
        "`sim/frozen/`",
        "sim/frozen/PREREG4.md:6 — evaluated on fresh seeds 60000-60015; no parameter tuned",
    ),
    "sim-gate3": SimDef(
        "sim-gate3",
        ("sim/frozen/PREREG3.md", "sim/frozen/PREREG3_ADDENDUM.md"),
        "sim/frozen/results3/gate3_eval.json",
        "sim/frozen/results3/test3_by_seed.csv",
        "sim/frozen/results3/secondary_means.csv",
        "sim/frozen/FREEZE3_MANIFEST.json",
        "freeze manifest (FREEZE3)",
        frozen_path,
        "`sim/frozen/`",
        "sim/frozen/PREREG3.md:8 — confirmatory 50000-50015 (16 paired seeds)",
    ),
}


@dataclass(frozen=True)
class CsvCounts:
    rows: int
    arms: tuple[str, ...]
    scenarios: tuple[str, ...]
    seeds: tuple[int, ...]
    cells: dict[tuple[str, str], int]


def csv_counts(data: bytes) -> CsvCounts:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
    arms: dict[str, None] = {}
    scenarios: dict[str, None] = {}
    seeds: set[int] = set()
    cells: dict[tuple[str, str], int] = {}
    rows = 0
    for row in reader:
        rows += 1
        arm, scenario, seed = row.get("arm") or "", row.get("scenario") or "", row.get("seed") or ""
        arms.setdefault(arm)
        scenarios.setdefault(scenario)
        if seed.isdigit():
            seeds.add(int(seed))
        cells[(scenario, arm)] = cells.get((scenario, arm), 0) + 1
    return CsvCounts(rows, tuple(arms), tuple(scenarios), tuple(sorted(seeds)), cells)


def sim_counts(repo: Repo, d: SimDef) -> CsvCounts | None:
    return repo.files.parsed(d.by_seed_csv, "counts", lambda s: csv_counts(s.data))


def sim_summary(repo: Repo, log: SourceLog, d: SimDef) -> ExperimentSummary:
    title: str | None = None
    loaded = repo.text(d.prereg[0])
    if loaded:
        log.file(loaded[1], "SIM")
        heading = first_heading(loaded[0])
        title = heading[0] if heading else None
    evaluation = repo.json(d.eval_json)
    ev = as_dict(evaluation[0]) if evaluation else {}
    if evaluation:
        log.file(evaluation[1], "SIM")
    counts = sim_counts(repo, d)
    csv_snap = repo.files.snapshot(d.by_seed_csv)
    if csv_snap:
        log.file(csv_snap, "SIM")
    arms = [a for a in as_list(ev.get("arms")) if isinstance(a, str)]
    scenarios = [s for s in as_list(ev.get("scenarios")) if isinstance(s, str)]
    if counts is not None:
        arms = arms or list(counts.arms)
        scenarios = scenarios or list(counts.scenarios)
    seeds = list(counts.seeds) if counts else []
    planned_n = len(arms) * len(scenarios) * len(seeds) if counts else None
    done = counts.rows if counts else None
    failed_runs = as_int(ev.get("failed_runs"))
    freeze_snap = repo.files.snapshot(d.freeze)
    if freeze_snap:
        log.file(freeze_snap, "SIM")
    description = index_description(repo, log, d.index_prefix)
    complete = planned_n is not None and done == planned_n and failed_runs in (None, 0)
    status: ExperimentStatus = "complete" if complete else "incomplete"
    return ExperimentSummary(
        id=d.id,
        format="sim_evidence",
        title=title,
        title_reason=None if title else f"{d.prereg[0]} has no level-1 heading",
        description=description[0] if description else None,
        description_source=description[1] if description else None,
        kind="confirmatory",
        kind_source=d.kind_source,
        status=status,
        status_reason=f"{done} rows in {d.by_seed_csv} = arms × scenarios × seeds"
        if complete
        else "stored rows do not equal arms × scenarios × seeds",
        evidence=evidence_info("SIM"),
        seeds=[
            SeedSet(
                label="confirmatory seeds",
                ranges=ranges(seeds),
                count=len(seeds),
                source=LineRef(path=d.by_seed_csv),
            )
        ]
        if seeds
        else [],
        arms=arms or None,
        scenarios=scenarios or None,
        arms_scenarios_reason=None if arms else f"{d.by_seed_csv} unreadable",
        runs=RunCounts(
            planned=planned_n,
            done=done,
            attempts=done,
            failed_attempts=failed_runs,
            reason=None
            if failed_runs is not None
            else f"{d.eval_json} records no failed-run count",
        ),
        freeze=FreezeRef(path=d.freeze, sha256=freeze_snap.sha256, kind=d.freeze_kind)
        if freeze_snap
        else None,
        freeze_reason=None if freeze_snap else f"{d.freeze} not readable",
        sealed=not complete,
        sealed_reason=SEALING_RULE,
        blocked_by=[],
    )


# ------------------------------------------------------------------------------------------ list


PLANNED_EXPERIMENTS: tuple[tuple[str, str, str], ...] = (
    ("gate-c0", "Gate C0 integration spike results (M5.1–M5.3)", "c0_results"),
    ("m8-picker-testbed", "Picker on the testbed (M8.1–M8.6)", "m8_results"),
    ("m10-prereg", "Real-study pre-registration and FREEZE (M10)", "m10_prereg"),
    ("m11-confirmatory", "Confirmatory real study (M11)", "m11_results"),
)


def summaries(repo: Repo, log: SourceLog) -> list[ExperimentSummary]:
    out = [runner_summary(repo, log, load_runner(repo, log, e)) for e in runner_ids(repo)]
    return out + [sim_summary(repo, log, d) for d in SIMS.values()]


def list_experiments(repo: Repo) -> ExperimentList:
    log = SourceLog()
    experiments = summaries(repo, log)
    items = [
        PlannedExperiment(key=key, title=title, planned=planned(repo, log, item))
        for key, title, item in PLANNED_EXPERIMENTS
    ]
    return ExperimentList(
        generated_at=repo.now(), sources=log.list(), experiments=experiments, planned=items
    )


# ---------------------------------------------------------------------------------------- detail


def prereg_docs(
    repo: Repo, log: SourceLog, rels: tuple[str, ...], evidence: Evidence
) -> list[PreregDoc]:
    out: list[PreregDoc] = []
    for rel in rels:
        loaded = repo.text(rel)
        if loaded is None:
            continue
        text, snap = loaded
        log.file(snap, evidence)
        heading = first_heading(text)
        out.append(
            PreregDoc(
                path=rel,
                sha256=snap.sha256,
                title=heading[0] if heading else None,
                markdown=redact(text, repo.settings.root),
            )
        )
    return out


def _freeze_items(
    data: dict[str, object], base: Callable[[str], str]
) -> list[tuple[str, str, str]]:
    """(artefact, recorded SHA-256, repo path) of a stamp ({"sha256": {name: hash}}) or of a runner
    FREEZE.json ({"files": {name: {"path", "sha256"}}}, graybench_runner.freeze)."""
    items: list[tuple[str, str, str]] = []
    for artefact, recorded in as_dict(data.get("sha256")).items():
        if isinstance(recorded, str):
            items.append((artefact, recorded, base(artefact)))
    for artefact, record in as_dict(data.get("files")).items():
        records = as_list(record) if isinstance(record, list) else [record]
        records += list(as_dict(record).values()) if "sha256" not in as_dict(record) else []
        for item in records:
            entry = as_dict(item)
            sha, path = as_str(entry.get("sha256")), as_str(entry.get("path"))
            if sha and path:
                items.append((artefact, sha, path))
    return items


def freeze_table(
    repo: Repo, log: SourceLog, rel: str, kind: str, base: Callable[[str], str], evidence: Evidence
) -> FreezeTable | None:
    """Every recorded hash of a freeze/stamp file, re-checked against the file as it is now."""
    loaded = repo.json(rel)
    if loaded is None:
        return None
    data, snap = as_dict(loaded[0]), loaded[1]
    log.file(snap, evidence)
    entries: list[FreezeEntry] = []
    for artefact, recorded, path in _freeze_items(data, base):
        try:
            now = repo.files.snapshot(path)
        except OutsideRootError:
            now = None
        entries.append(
            FreezeEntry(
                artefact=artefact,
                path=path,
                sha256_recorded=recorded,
                sha256_now=now.sha256 if now else None,
                matches=(now.sha256 == recorded) if now else None,
                reason=None if now else f"{path} not present",
            )
        )
    return FreezeTable(
        path=rel,
        sha256=snap.sha256,
        kind=kind,
        written=as_str(data.get("written")) or as_str(data.get("frozen_at")),
        note=as_str(data.get("note")) or as_str(data.get("status")),
        entries=entries,
        matched=sum(1 for e in entries if e.matches),
        total=len(entries),
    )


def runner_plan(repo: Repo, log: SourceLog, r: Runner) -> PlanGrid:
    if r.plan is None:
        return PlanGrid(
            availability="planned" if r.prereg_rel else "unavailable",
            reason=r.plan_error or r.spec_error or "no experiment.yaml yet",
            scenarios=[],
            arms=[],
            cells=[],
            source=None,
            planned=planned(repo, log, "b0_plan") if r.prereg_rel else None,
        )
    scenarios = list(dict.fromkeys(k[0] for k in r.plan))
    arms = list(dict.fromkeys(k[1] for k in r.plan))
    latest = latest_rows(r.state or [])
    cells: list[PlanCell] = []
    for scenario in scenarios:
        for arm in arms:
            keys = [k for k in r.plan if k[0] == scenario and k[1] == arm]
            rows = [row for row in (r.state or []) if row.scenario == scenario and row.arm == arm]
            newest = [latest[k] for k in keys if k in latest]
            cells.append(
                PlanCell(
                    scenario=scenario,
                    arm=arm,
                    planned=len(keys),
                    done=sum(1 for row in newest if row.status == "ok"),
                    failed_attempts=sum(1 for row in rows if row.status != "ok"),
                    latest_status=newest[-1].status if newest else None,
                )
            )
    available = r.state is not None
    return PlanGrid(
        availability="available" if available else "partial",
        reason=None if available else f"{r.folder}/raw/state.jsonl is not present on this machine",
        scenarios=scenarios,
        arms=arms,
        cells=cells,
        source=LineRef(path=r.state_rel or r.spec_rel or r.folder),
        planned=None,
    )


def sim_plan(repo: Repo, d: SimDef, summary: ExperimentSummary) -> PlanGrid:
    counts = sim_counts(repo, d)
    if counts is None:
        return PlanGrid(
            availability="unavailable",
            reason=f"{d.by_seed_csv} not readable",
            scenarios=[],
            arms=[],
            cells=[],
            source=None,
            planned=None,
        )
    scenarios = summary.scenarios or list(counts.scenarios)
    arms = summary.arms or list(counts.arms)
    n_seeds = len(counts.seeds)
    cells = [
        PlanCell(
            scenario=s,
            arm=a,
            planned=n_seeds,
            done=counts.cells.get((s, a), 0),
            failed_attempts=0,
            latest_status="ok" if counts.cells.get((s, a), 0) == n_seeds else None,
        )
        for s in scenarios
        for a in arms
    ]
    return PlanGrid(
        availability="available",
        reason=None,
        scenarios=scenarios,
        arms=arms,
        cells=cells,
        source=LineRef(path=d.by_seed_csv),
        planned=None,
    )


def _sim_detail(repo: Repo, log: SourceLog, d: SimDef) -> ExperimentDetail:
    summary = sim_summary(repo, log, d)
    docs = prereg_docs(repo, log, d.prereg, "SIM")
    table = freeze_table(repo, log, d.freeze, d.freeze_kind, d.freeze_base, "SIM")
    deviations: list[Deviation] = []
    reason: str | None = None
    if d.id == "sim-gb5":
        doc = repo.doc16()
        if doc is not None:
            log.file(doc[2], "SRC")
            deviations = [
                Deviation(
                    id=x.id, text=x.text, effect=x.effect, source=LineRef(path=x.path, line=x.line)
                )
                for x in doc[1]
            ]
        else:
            reason = "document 16 not readable"
    else:
        reason = "no deviation record in sim/frozen for this study"
        if d.id == "sim-gate3":
            reason += (
                "; PREREG3_ADDENDUM.md (served with the prereg) discloses design iteration on "
                "validation seeds"
            )
    plan = sim_plan(repo, d, summary)
    return ExperimentDetail(
        generated_at=repo.now(),
        sources=log.list(),
        experiment=summary,
        prereg=docs,
        prereg_reason=None if docs else "prereg not readable",
        freeze=table,
        freeze_reason=None if table else f"{d.freeze} not readable",
        plan=plan,
        runs=[],
        runs_reason="simulator study: per-run rows are in the stored CSV (plan grid counts)",
        deviations=deviations,
        deviations_reason=reason,
    )


def experiment_detail(repo: Repo, exp_id: str) -> ExperimentDetail | None:
    log = SourceLog()
    if exp_id in SIMS:
        return _sim_detail(repo, log, SIMS[exp_id])
    if exp_id not in runner_ids(repo):
        return None
    r = load_runner(repo, log, exp_id)
    summary = runner_summary(repo, log, r)
    docs = prereg_docs(repo, log, (r.prereg_rel,) if r.prereg_rel else (), "SRC")
    table: FreezeTable | None = None
    for rel, kind in (
        (r.freeze_rel, "FREEZE.json"),
        (r.draft_freeze_rel, "draft stamp (not FREEZE.json)"),
    ):
        if rel and table is None:
            table = freeze_table(repo, log, rel, kind, lambda key: f"{r.folder}/{key}", "SRC")
    deviations: list[Deviation] = []
    deviations_reason: str | None = None
    if r.prereg_rel:
        loaded = repo.text(r.prereg_rel)
        found = section_by_title(loaded[0], "10. Deviations") if loaded else None
        if found:
            body, line, line_end = found
            source = LineRef(path=r.prereg_rel, line=line, line_end=line_end)
            deviations = [Deviation(id=None, text=body.strip(), effect=None, source=source)]
        else:
            deviations_reason = "the prereg has no '10. Deviations' section"
    else:
        deviations_reason = "no prereg.md (kind smoke); failed attempts are listed under runs"
    plan = runner_plan(repo, log, r)
    runs = attempts(repo, r)
    return ExperimentDetail(
        generated_at=repo.now(),
        sources=log.list(),
        experiment=summary,
        prereg=docs,
        prereg_reason=None if docs else "no prereg.md (spec.py: kind smoke needs none)",
        freeze=table,
        freeze_reason=None if table else summary.freeze_reason,
        plan=plan,
        runs=runs,
        runs_reason=None if r.state is not None else summary.runs.reason,
        deviations=deviations,
        deviations_reason=deviations_reason,
    )


# --------------------------------------------------------------------------------------- results


@dataclass
class Parts:
    hypotheses: list[Hypothesis] = field(default_factory=list)
    effects: list[Effect] = field(default_factory=list)
    regret_separation: list[RegretSeparation] = field(default_factory=list)
    safety: list[SafetyResult] = field(default_factory=list)
    retention: list[Retention] = field(default_factory=list)
    regret: list[RegretRow] = field(default_factory=list)
    r2: list[ArmFlag] = field(default_factory=list)
    r2_rule: Flag | None = None
    decision_flags: list[Flag] = field(default_factory=list)
    stored_decisions: list[StoredDecision] = field(default_factory=list)
    secondary: list[SecondaryRow] = field(default_factory=list)
    secondary_source: str | None = None
    run_summaries: list[RunSummary] = field(default_factory=list)
    planned: Planned | None = None


def build_results(
    repo: Repo,
    log: SourceLog,
    summary: ExperimentSummary,
    parts: Parts,
    availability: Availability,
    sealed_reason: str,
    reason: str | None = None,
) -> Results:
    remaining = None
    if summary.runs.planned is not None and summary.runs.done is not None:
        remaining = summary.runs.planned - summary.runs.done
    return Results(
        generated_at=repo.now(),
        sources=log.list(),
        experiment_id=summary.id,
        evidence=summary.evidence,
        availability=availability,
        reason=reason,
        sealed=summary.sealed,
        runs_total=summary.runs.planned,
        runs_remaining=remaining,
        sealed_reason=sealed_reason,
        seeds=summary.seeds,
        verdict_rule=VERDICT_RULE,
        hypotheses=parts.hypotheses,
        effects=parts.effects,
        regret_separation=parts.regret_separation,
        safety=parts.safety,
        retention=parts.retention,
        regret=parts.regret,
        r2=parts.r2,
        r2_rule=parts.r2_rule,
        decision_flags=parts.decision_flags,
        stored_decisions=parts.stored_decisions,
        secondary=parts.secondary,
        secondary_source=parts.secondary_source,
        run_summaries=parts.run_summaries,
        planned=parts.planned,
    )


def effect(
    hypothesis: str,
    row: dict[str, object],
    kind: str | None = None,
    source: LineRef | None = None,
) -> Effect | None:
    pct, lo, hi = as_float(row.get("pct")), as_float(row.get("lo")), as_float(row.get("hi"))
    wins, n = as_int(row.get("wins")), as_int(row.get("n"))
    a, b, scenario = as_str(row.get("a")), as_str(row.get("b")), as_str(row.get("scenario"))
    if pct is None or lo is None or hi is None or wins is None or n is None:
        return None
    if a is None or b is None or scenario is None:
        return None
    return Effect(
        hypothesis=hypothesis,
        hypothesis_kind=kind,
        hypothesis_source=source,
        scenario=scenario,
        arm=a,
        comparator=b,
        metric=as_str(row.get("metric")) or "np99_aff",
        pct=pct,
        lo=lo,
        hi=hi,
        wins=wins,
        n=n,
        p=as_float(row.get("p")),
        p_holm=as_float(row.get("p_holm")),
        p_noninf=as_float(row.get("p_noninf")),
        p_noninf_holm=as_float(row.get("p_noninf_holm")),
        mean_log=as_float(row.get("mean_log")),
        sd_log=as_float(row.get("sd_log")),
        dz=as_float(row.get("dz")),
        verdict=verdict(lo, hi),
    )


def secondary_rows(repo: Repo, log: SourceLog, rel: str) -> list[SecondaryRow]:
    snap = repo.files.snapshot(rel)
    if snap is None:
        return []
    log.file(snap, "SIM")
    out: list[SecondaryRow] = []
    for row in csv.DictReader(io.StringIO(snap.text())):
        values: list[MetricValue] = []
        for name, raw in row.items():
            if name in ("scenario", "arm") or name is None:
                continue
            try:
                number = float(raw) if raw else None
            except ValueError:
                number = None
            values.append(MetricValue(name=name, value=number))
        out.append(
            SecondaryRow(
                scenario=row.get("scenario") or "", arm=row.get("arm") or "", values=values
            )
        )
    return out


def _family(hid: str) -> HypothesisFamily:
    if hid in ("H3", "H4"):
        return "regret_separation"
    if hid == "H9":
        return "component_retention"
    return "safety" if hid == "H6" else "effects"


def _hid_key(hid: str) -> int:
    return int(hid[1:]) if hid[1:].isdigit() else 999


# Stored integer counts per hypothesis block (gate5_eval.json), served verbatim under their keys.
_COUNT_KEYS = ("n_pass", "needed", "wins", "losses", "sh_better", "sh_worse")


def gb5_parts(repo: Repo, log: SourceLog, ev: dict[str, object], d: SimDef) -> Parts:
    """PREREG5 §6 hypotheses H1…H9 (every 'H<n> (kind):' line of the prereg; none omitted)."""
    parts = Parts()
    pre = repo.prereg5()
    hyps = {h.id: h for h in pre[0]} if pre else {}
    flags = {f.id: f for f in pre[1]} if pre else {}
    if pre:
        log.file(pre[2], "SIM")
    stored_ids = [k for k in ev if re.fullmatch(r"H\d+", k)]
    for hid in sorted(set(hyps) | set(stored_ids), key=_hid_key):
        block = as_dict(ev.get(hid))
        record = hyps.get(hid)
        family = _family(hid)
        source = LineRef(
            path=d.prereg[0],
            line=record.line if record else None,
            line_end=record.line_end if record else None,
        )
        kind = record.name if record else None
        reason = None
        if not block:
            reason = f"no stored result for {hid} in {d.eval_json}"
        elif record is None:
            reason = f"{hid} is stored but has no 'H<n> (kind):' line in {d.prereg[0]}"
        parts.hypotheses.append(
            Hypothesis(
                id=hid,
                name=kind or hid,
                statement=record.statement if record else "",
                source=source,
                family=family,
                passed=as_bool(block.get("passed")),
                n_pass=as_int(block.get("n_pass")),
                needed=as_int(block.get("needed")),
                wins=as_int(block.get("wins")),
                losses=as_int(block.get("losses")),
                counts=[
                    StoredCount(key=key, value=count)
                    for key in _COUNT_KEYS
                    if (count := as_int(block.get(key))) is not None
                ],
                reason=reason,
            )
        )
        if family == "effects":
            for row in as_list(block.get("results")):
                found = effect(hid, as_dict(row), kind, source)
                if found is not None:
                    parts.effects.append(found)
        elif family == "component_retention":
            for ablation, value in block.items():
                item = as_dict(value)
                rows = as_list(item.get("results"))
                comparators = sorted(
                    {str(as_dict(r).get("b")) for r in rows if as_dict(r).get("b")}
                )
                for row in rows:
                    found = effect(hid, as_dict(row), kind, source)
                    if found is not None:
                        parts.effects.append(found)
                parts.retention.append(
                    Retention(
                        hypothesis=hid,
                        ablation=ablation,
                        comparator=", ".join(comparators),
                        sig_worse_without=[str(x) for x in as_list(item.get("sig_worse_without"))],
                        sig_better_without=[
                            str(x) for x in as_list(item.get("sig_better_without"))
                        ],
                        retained_with_evidence=bool(item.get("retained_with_evidence")),
                        worst_case_regret=as_float(item.get("worst_case_regret")),
                        rows=len(rows),
                    )
                )
        elif family == "regret_separation":
            for comparator, value in as_dict(block.get("per")).items():
                v = as_dict(value)
                arm_ci, comp_ci = pair(v.get("v2")), pair(v.get("comp"))
                arm_value, comp_value = as_float(v.get("v2_value")), as_float(v.get("comp_value"))
                if arm_ci is None or comp_ci is None or arm_value is None or comp_value is None:
                    continue
                parts.regret_separation.append(
                    RegretSeparation(
                        hypothesis=hid,
                        arm="c3cg2_pg",
                        comparator=comparator,
                        arm_value=arm_value,
                        arm_lo=arm_ci[0],
                        arm_hi=arm_ci[1],
                        comparator_value=comp_value,
                        comparator_lo=comp_ci[0],
                        comparator_hi=comp_ci[1],
                        separated=bool(v.get("separated")),
                    )
                )
        else:
            excluded = as_float(block.get("max_excluded_frac"))
            probe = as_float(block.get("max_probe_load_frac"))
            if excluded is not None and probe is not None:
                controls = [
                    ScenarioValue(scenario=k, value=f)
                    for k, raw in as_dict(block.get("false_excl_per_run_controls")).items()
                    if (f := as_float(raw)) is not None
                ]
                parts.safety.append(
                    SafetyResult(
                        hypothesis=hid,
                        false_excl_per_run_controls=controls,
                        max_excluded_frac=excluded,
                        max_probe_load_frac=probe,
                        a_passed=bool(block.get("a")),
                        b_passed=bool(block.get("b")),
                        c_passed=bool(block.get("c")),
                        passed=bool(block.get("passed")),
                    )
                )
    for arm, value in as_dict(ev.get("worst_case_regret")).items():
        item = as_dict(value)
        regret = as_float(item.get("value"))
        if regret is None:
            continue
        ci = pair(item.get("ci"))
        parts.regret.append(
            RegretRow(
                arm=arm,
                metric="worst-case regret of np99_aff (95 % percentile bootstrap over seeds)",
                value=regret,
                lo=ci[0] if ci else None,
                hi=ci[1] if ci else None,
                worst_scenario=as_str(item.get("worst_scenario")),
            )
        )
    parts.r2 = [
        ArmFlag(arm=a, passed=bool(p)) for a, p in as_dict(ev.get("R2_max_regret_le_2")).items()
    ]
    rule = flags.get("R2")
    if rule is not None:
        parts.r2_rule = Flag(
            id="R2",
            value=all(f.passed for f in parts.r2 if f.arm == "c3cg2_pg"),
            text=rule.text,
            source=LineRef(path=d.prereg[0], line=rule.line),
        )
    for key, value in as_dict(ev.get("decision")).items():
        record_flag = flags.get(key)
        parts.decision_flags.append(
            Flag(
                id=key,
                value=bool(value),
                text=record_flag.text if record_flag else None,
                source=LineRef(path=d.prereg[0], line=record_flag.line) if record_flag else None,
            )
        )
    parts.secondary = secondary_rows(repo, log, d.secondary_csv)
    parts.secondary_source = d.secondary_csv
    return parts


def stored_regret(
    ev: dict[str, object], values_key: str, ci_key: str | None, metric: str
) -> list[RegretRow]:
    out: list[RegretRow] = []
    cis = as_dict(ev.get(ci_key)) if ci_key else {}
    for arm, value in as_dict(ev.get(values_key)).items():
        regret = as_float(value)
        if regret is None:
            continue
        ci = pair(cis.get(arm))
        out.append(
            RegretRow(
                arm=arm,
                metric=metric,
                value=regret,
                lo=ci[0] if ci else None,
                hi=ci[1] if ci else None,
                worst_scenario=None,
            )
        )
    return out


def gate_parts(repo: Repo, log: SourceLog, ev: dict[str, object], d: SimDef) -> Parts:
    parts = Parts()
    if d.id == "sim-gate4":
        parts.regret = stored_regret(
            ev, "max_regret", "max_regret_ci", "max regret of np99_aff (stored, 95 % CI stored)"
        )
        parts.regret += stored_regret(ev, "goodput_max_regret", None, "goodput max regret (stored)")
        keys: tuple[str, ...] = ("decision",)
    else:
        parts.regret = stored_regret(
            ev,
            "R1_max_regret",
            "R4_bootstrap_maxregret_ci",
            "R1 max regret of np99_aff (stored; CI = R4 bootstrap)",
        )
        parts.regret += stored_regret(
            ev, "R3_goodput_max_regret", None, "R3 goodput max regret (stored)"
        )
        keys = ("R1_minimizer", "R1_final_by_simplicity", "best_caps_arm_validation")
    for key in keys:
        value = as_str(ev.get(key))
        if value:
            parts.stored_decisions.append(
                StoredDecision(key=key, value=value, source=LineRef(path=d.eval_json))
            )
    parts.secondary = secondary_rows(repo, log, d.secondary_csv)
    parts.secondary_source = d.secondary_csv
    return parts


def run_summaries(repo: Repo, log: SourceLog, r: Runner) -> list[RunSummary]:
    out: list[RunSummary] = []
    for row in latest_rows(r.state or []).values():
        if row.status != "ok":
            continue
        check = raw_check(repo, r, row.run_id, "summary.json")
        data: dict[str, object] = {}
        if check.matches:
            loaded = repo.json(check.path)
            if loaded is not None:
                data = as_dict(loaded[0])
                log.file(loaded[1], "K8S-dev", "per-run summary written by collect.py")
        per_class: list[ClassSummary] = []
        for name, value in as_dict(data.get("counts_by_class")).items():
            item = as_dict(value)
            records, non_2xx = as_int(item.get("records")), as_int(item.get("non_2xx"))
            dropped = as_int(item.get("dropped"))
            if records is None or non_2xx is None or dropped is None:
                continue
            per_class.append(
                ClassSummary(
                    class_name=name,
                    records=records,
                    non_2xx=non_2xx,
                    dropped=dropped,
                    p50_latency_us_2xx=as_int(item.get("p50_latency_us_2xx")),
                    p99_latency_us_2xx=as_int(item.get("p99_latency_us_2xx")),
                )
            )
        out.append(
            RunSummary(
                run_id=row.run_id,
                scenario=row.scenario,
                arm=row.arm,
                seed=row.seed,
                status=row.status,
                availability="available" if data else "unavailable",
                reason=None if data else (check.reason or "summary.json is not valid JSON"),
                scope=SUMMARY_SCOPE,
                complete=as_bool(data.get("complete")),
                records=as_int(data.get("records")),
                non_2xx=as_int(data.get("non_2xx")),
                dropped_client_overload=as_int(data.get("dropped_client_overload")),
                per_class=per_class,
                raw=check,
            )
        )
    return out


def experiment_results(repo: Repo, exp_id: str) -> Results | None:
    log = SourceLog()
    if exp_id in SIMS:
        d = SIMS[exp_id]
        summary = sim_summary(repo, log, d)
        evaluation = repo.json(d.eval_json)
        if summary.sealed or evaluation is None:
            availability: Availability = "sealed" if summary.sealed else "unavailable"
            why: str | None = (
                summary.status_reason if summary.sealed else f"{d.eval_json} not readable"
            )
            return build_results(
                repo, log, summary, Parts(), availability, summary.sealed_reason, why
            )
        ev = as_dict(evaluation[0])
        parts = gb5_parts(repo, log, ev, d) if exp_id == "sim-gb5" else gate_parts(repo, log, ev, d)
        return build_results(repo, log, summary, parts, "available", summary.sealed_reason)
    if exp_id not in runner_ids(repo):
        return None
    r = load_runner(repo, log, exp_id)
    summary = runner_summary(repo, log, r)
    if summary.sealed:
        reason = summary.sealed_reason
        if summary.runs.planned is None or summary.runs.done is None:
            reason += f" Runs remaining: unknown — {summary.runs.reason}."
        parts = Parts(planned=planned(repo, log, "b0_results") if r.prereg_rel else None)
        return build_results(repo, log, summary, parts, "sealed", reason, summary.status_reason)
    parts = Parts(run_summaries=run_summaries(repo, log, r))
    available = [s for s in parts.run_summaries if s.availability == "available"]
    if parts.run_summaries and len(available) == len(parts.run_summaries):
        availability = "available"
    elif available:
        availability = "partial"
    else:
        availability = "unavailable"
    missing = [s.reason for s in parts.run_summaries if s.reason]
    why = "; ".join(missing) or (None if parts.run_summaries else summary.runs.reason)
    return build_results(repo, log, summary, parts, availability, summary.sealed_reason, why)
