"""The `planned` state (D-045 (2)): sources that do not exist yet, with their building milestone,
prerequisite chain (current statuses from the tracker) and one sentence on what will appear."""

from __future__ import annotations

from console.api.milestones import ChainEntry, prerequisite_chain, resolve_milestones
from console.api.models import ChainItem, LineRef, MilestoneChain, Planned
from console.api.records import TRACKER
from console.api.repo import Repo, SourceLog

# key → (building milestone in tracker §2, what will appear). Sentences name catalog metrics and
# record fields only; they never carry numbers.
PLANNED: dict[str, tuple[str, str]] = {
    "picker_state": (
        "M7.4",
        "Picker inspector (ui-context §5.5 and Amendment 2026-11-29-R1): mode, state scope and "
        "gateway; per cell (pod × class) W, μ, lb, ub, state with time in state and last-receipt "
        "age; guards (occupancy, accused vs ⌈R/2⌉, excluded vs ⌊R/2⌋); probe budget; transitions "
        "with reason codes; fail-open by reason; receipt rejects by reason; cap releases; share "
        "estimates per gateway with age; evidence-exchange age per peer; class-table hash — only "
        "the refinement report §8 catalog metrics, with their units.",
    ),
    "picker_events": (
        "M7.4",
        "Picker audit events (exclusion, recovery, cap_release) with time, gateway, pod, class, "
        "reason code and the evidence snapshot μ, V, lb, ub, nbad, nex, R_k, util_high (report §8 "
        "'Audit log').",
    ),
    "mode_change": (
        "M7.2",
        "Picker mode changes (baseline / shadow / canary / enforce) with their audit records "
        "(tracker M7.2 acceptance: 'audit record written').",
    ),
    "live_bins": (
        "M12.5",
        "Live per-second p50/p99 per class and pod × class counts from loadgen --live-bins "
        "(library P-M12.1 step 3, deferred to the console polish task by D-045 (5)); SSE events "
        "bin and share.",
    ),
    "picker_transition": (
        "M7.4",
        "Live picker transitions on the run stream (SSE event picker_transition) from the picker "
        "audit log.",
    ),
    "arms": (
        "M4.1",
        "Arms available (installed / not installed) from deploy/arms/ (D-030 assigns it to M4.1).",
    ),
    "b0_plan": (
        "M2.3",
        "The Gate B0 plan grid (scenario × arm × seed) from experiments/b0-realism/experiment.yaml "
        "written in P-M2.3b once R_B0_rps and target_pods are recorded (prereg §13.12).",
    ),
    "b0_results": (
        "M2.3",
        "Gate B0 results: H1 pass/fail per fault type (affected-class p99 ratio vs baseline, other "
        "classes' ratios) and the A/A control (prereg §3), sealed until the run set is complete.",
    ),
    "c0_results": (
        "M5.3",
        "Gate C0 results (M5.1–M5.3): endpoint echo match, the feedback-transport decision, "
        "fail-open, spoof and added-latency measurements (tracker §2 M5; AT-I01…AT-I11).",
    ),
    "m8_results": (
        "M8.1",
        "Picker-on-testbed results (M8.1–M8.6): shadow agreement and false actions, canary and "
        "enforce safety, probe load, rollback, spoof/chaos suite and the censoring effect.",
    ),
    "m10_prereg": (
        "M10.2",
        "The confirmatory real-study pre-registration and FREEZE (prereg hash recorded before any "
        "confirmatory run; tracker M10.2).",
    ),
    "m11_results": (
        "M11.2",
        "Confirmatory real-study results (H2, H3, H4, H5; tracker M11.2), sealed until every run "
        "of the set has finished.",
    ),
    "noise": (
        "M2.3",
        "AT-R03 slow-noise sd per class and per pod and the AT-R04 replayed false-accusation rate "
        "with its 95 % interval, from Gate B0 A/A receipts on a declared measurement host "
        "(labelled 'measurement, not control'); AT-R03 v2 comes first (P-M2.3b).",
    ),
}


def _item(entry: ChainEntry) -> ChainItem:
    return ChainItem(
        id=entry.id,
        title=entry.title,
        status=entry.status,
        evidence=entry.evidence,
        depends_on=list(entry.depends_on),
        source=LineRef(path=TRACKER, line=entry.line) if entry.line is not None else None,
        note=entry.note,
    )


def planned(repo: Repo, log: SourceLog, key: str) -> Planned:
    target, will_show = PLANNED[key]
    loaded = repo.tracker()
    if loaded is None:
        head = ChainItem(
            id=target,
            title=None,
            status=None,
            evidence=None,
            depends_on=[],
            source=None,
            note=f"{TRACKER} is not readable",
        )
        return Planned(
            will_show=will_show,
            building_milestone=head,
            prerequisite_chain=[],
            record=LineRef(path=TRACKER),
        )
    tracker, snap = loaded
    log.file(snap, "SRC")
    resolved = resolve_milestones(tracker)
    head_entry, chain = prerequisite_chain(target, tracker.tasks, resolved)
    d045 = tracker.decision("D-045")
    return Planned(
        will_show=will_show,
        building_milestone=_item(head_entry),
        prerequisite_chain=[_item(c) for c in chain],
        record=LineRef(path=TRACKER, line=d045.line if d045 else None),
    )


def milestone_chain(repo: Repo, task_id: str) -> MilestoneChain | None:
    """GET /v1/milestones/{task_id}/chain; None when the tracker has no such §2 task."""
    log = SourceLog()
    loaded = repo.tracker()
    if loaded is None:
        return None
    tracker, snap = loaded
    if task_id not in {task.id for task in tracker.tasks}:
        return None
    log.file(snap, "SRC")
    resolved = resolve_milestones(tracker)
    head, chain = prerequisite_chain(task_id, tracker.tasks, resolved)
    return MilestoneChain(
        generated_at=repo.now(),
        sources=log.list(),
        building_milestone=_item(head),
        prerequisite_chain=[_item(c) for c in chain],
        record=LineRef(path=TRACKER, line=head.line),
    )
