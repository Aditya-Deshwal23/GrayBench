"""Pure milestone, prerequisite-chain and gate derivations over the parsed tracker (no I/O).

Milestones: newest Status-log row per task (D-029: "the newest row for a task wins"), else the
tracker §2 cell. Gate status comes only from the mapped milestone rows; "blocked" is used only where
a record says so (the GATE_SPECS citations below).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from console.api.records import TRACKER, DecisionRow, StatusRow, TaskRow, Tracker, evidence_levels


@dataclass(frozen=True)
class ResolvedMilestone:
    id: str
    label: str
    title: str | None
    status: str
    evidence: str
    levels: tuple[str, ...]
    date: str | None
    commit: str | None
    origin: str
    line: int


def _natural_key(task_id: str) -> tuple[int, int, str]:
    gate_after = {"G-P": (8, 99), "G-B2": (11, 99)}
    if task_id in gate_after:
        major, minor = gate_after[task_id]
        return major, minor, ""
    match = re.match(r"^M(\d+)(?:\.(\d+))?([a-z]?)$", task_id)
    if not match:
        return 999, 0, task_id
    return int(match.group(1)), int(match.group(2)) if match.group(2) else -1, match.group(3)


def resolve_milestones(tracker: Tracker) -> list[ResolvedMilestone]:
    """One entry per task id: newest Status-log row, else the §2 row."""
    newest: dict[str, StatusRow] = {}
    for row in tracker.status_rows:
        if row.key is not None:
            newest[row.key] = row
    titles = {task.id: task.title for task in tracker.tasks}
    out: dict[str, ResolvedMilestone] = {}
    for task in tracker.tasks:
        out[task.id] = ResolvedMilestone(
            id=task.id,
            label=task.label,
            title=task.title,
            status=task.status,
            evidence=task.evidence,
            levels=tuple(evidence_levels(task.evidence)),
            date=task.date or None,
            commit=None,
            origin="tracker_section_2",
            line=task.line,
        )
    for key, row in newest.items():
        out[key] = ResolvedMilestone(
            id=key,
            label=row.task,
            title=titles.get(key),
            status=row.status,
            evidence=row.evidence,
            levels=tuple(evidence_levels(row.evidence)),
            date=row.date,
            commit=row.commit,
            origin="status_log",
            line=row.line,
        )
    return sorted(out.values(), key=lambda m: _natural_key(m.id))


def parse_depends(cell: str, known: list[str]) -> list[str]:
    """Task ids named by a §2 'Depends on' cell: 'M6.1–M6.4', 'M1.*', 'M8', 'M2.1, M2.2', '—'."""
    text = cell.strip()
    if text in {"", "—", "-"}:
        return []
    out: list[str] = []
    for part in (p.strip() for p in text.split(",")):
        if not part:
            continue
        span = re.fullmatch(r"(M\d+)\.(\d+)\s*[–—-]\s*(?:M\d+\.)?(\d+)", part)
        star = re.fullmatch(r"(M\d+)\.\*", part)
        if span:
            major, low, high = span.group(1), int(span.group(2)), int(span.group(3))
            out += [f"{major}.{n}" for n in range(low, high + 1) if f"{major}.{n}" in known]
        elif star or re.fullmatch(r"M\d+", part):
            prefix = (star.group(1) if star else part) + "."
            members = [k for k in known if k.startswith(prefix)]
            out += members or ([part] if part in known else [part])
        else:
            out.append(part)
    seen: list[str] = []
    for item in out:
        if item not in seen:
            seen.append(item)
    return seen


@dataclass(frozen=True)
class ChainEntry:
    id: str
    title: str | None
    status: str | None
    evidence: str | None
    depends_on: tuple[str, ...]
    line: int | None
    note: str | None


# Prerequisite edges waived by a decision: (task, prerequisite) -> note. The waived prerequisite is
# listed with the note but not expanded further.
WAIVED: dict[tuple[str, str], str] = {
    ("M12.1", "M7.4"): "waived for M12 by D-045 (1) for sources that already exist",
}


def prerequisite_chain(
    target: str,
    tasks: tuple[TaskRow, ...],
    resolved: list[ResolvedMilestone],
    waived: dict[tuple[str, str], str] | None = None,
) -> tuple[ChainEntry, list[ChainEntry]]:
    """The target's entry and its transitive prerequisites (breadth first, each once)."""
    waived = WAIVED if waived is None else waived
    by_id = {task.id: task for task in tasks}
    status = {m.id: m for m in resolved}
    known = [task.id for task in tasks]

    def entry(task_id: str) -> ChainEntry:
        task = by_id.get(task_id)
        current = status.get(task_id)
        if task is None:
            return ChainEntry(task_id, None, None, None, (), None, "not a tracker §2 task")
        return ChainEntry(
            task_id,
            task.title,
            current.status if current else task.status,
            current.evidence if current else task.evidence,
            tuple(parse_depends(task.depends_on, known)),
            current.line if current else task.line,
            None if current is None or current.origin == "tracker_section_2" else "Status log",
        )

    head = entry(target)
    chain: list[ChainEntry] = []
    queue = [(target, d) for d in head.depends_on]
    seen = {target}
    while queue:
        parent, task_id = queue.pop(0)
        if task_id in seen:
            continue
        seen.add(task_id)
        item = entry(task_id)
        note = waived.get((parent, task_id))
        if note is not None:
            chain.append(
                ChainEntry(item.id, item.title, item.status, item.evidence, (), item.line, note)
            )
            continue
        chain.append(item)
        queue += [(task_id, d) for d in item.depends_on if d not in seen]
    return head, chain


QuoteRole = Literal["timing", "pass", "fails_when", "consequence"]

REFINEMENT_LOG = "docs/refinement/GRAYBENCH_REFINEMENT_DECISION_LOG.md"
MATRIX = "docs/refinement/GRAYBENCH_ACCEPTANCE_TEST_MATRIX.md"
ACTION_PLAN = "docs/refinement/GRAYBENCH_P0_P1_P2_ACTION_PLAN.md"
DOC00 = "docs/final-package/00_GRAYBENCH_FINAL_DECISION.md"
DOC02 = "docs/final-package/02_RESEARCH_QUESTIONS_AND_HYPOTHESES.md"

# R-001 levels, as shown next to each quote (brief §A1; CLAUDE.md §4).
AUTH_00 = "final decision (00)"
AUTH_DECISION = "decision record"
AUTH_TRACKER = "progress-tracker.md (domain-binding)"
AUTH_PACKAGE = "final package (domain-binding)"
AUTH_SUPPORTING = "supporting document (explains and plans; never overrides a decision)"


@dataclass(frozen=True)
class QuoteSpec:
    """A verbatim quote: the first line of ``path`` that starts with ``line_prefix`` (if given)
    and contains ``needle``; the quote is ``needle`` itself, so it is verbatim by construction."""

    role: QuoteRole
    record: str
    authority: str
    path: str
    needle: str
    line_prefix: str | None = None
    note: str | None = None


@dataclass(frozen=True)
class GateSpec:
    id: str
    milestones: tuple[str, ...]
    mapping: str
    blocked_by: tuple[str, ...]
    quotes: tuple[QuoteSpec, ...]
    tests: tuple[str, ...] = ()
    tracker_row: bool = True  # the gate has a tracker §4 row (fails_when / then)


def _q(
    role: QuoteRole,
    record: str,
    authority: str,
    path: str,
    needle: str,
    prefix: str | None = None,
    note: str | None = None,
) -> QuoteSpec:
    return QuoteSpec(role, record, authority, path, needle, prefix, note)


# The seven gates of brief §G1, in its order. The five tracker §4 gates also serve their §4 row
# (fails_when → pass rule, then → consequence); timing comes from the tracker §2 heading rows.
# Enforce and PREREG-R have no §4 row: their quotes come from the records brief §E7/§E8 rest on.
GATE_SPECS: tuple[GateSpec, ...] = (
    GateSpec(
        "G-A",
        ("M3",),
        "tracker §2 row M3 'Gate A: customer validity (months 1–3, parallel)'; §3 months 1–3",
        (),
        (
            _q(
                "timing",
                "tracker §2 M3",
                AUTH_TRACKER,
                TRACKER,
                "Gate A: customer validity (months 1–3, parallel)",
                "| **M3** |",
            ),
            _q(
                "pass",
                "tracker §2 M3 (acceptance)",
                AUTH_TRACKER,
                TRACKER,
                "§6 protocol; ≥ 5 of 8",
                "| **M3** |",
            ),
        ),
    ),
    GateSpec(
        "G-B0",
        ("M2.1", "M2.2", "M2.3"),
        "tracker §2 group 'M2 Gate B0: fault realism (month 3)' (M2.1–M2.3); §3 roadmap months 1–3",
        ("D-042",),
        (
            _q(
                "timing",
                "tracker §2 M2",
                AUTH_TRACKER,
                TRACKER,
                "Gate B0: fault realism (month 3)",
                "| **M2** |",
            ),
        ),
    ),
    GateSpec(
        "G-C0",
        ("M5.1", "M5.2", "M5.3"),
        "tracker §2 group 'M5 Gate C0: integration spike (month 5)' (M5.1–M5.3); §3 months 3–5",
        ("D-042",),
        (
            _q(
                "timing",
                "tracker §2 M5",
                AUTH_TRACKER,
                TRACKER,
                "Gate C0: integration spike (month 5)",
                "| **M5** |",
            ),
        ),
    ),
    GateSpec(
        "Enforce",
        ("M8.2",),
        "R-009 (noise gate) and R-012 (AT-K01, stamped M8 safety protocol) before the first "
        "enforce-mode run; tracker §2 M8.2 'Canary 10 % → enforce'; tests per acceptance matrix §8",
        (),
        (
            _q(
                "timing",
                "R-009",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "before any enforce-mode run",
                "| R-009 |",
            ),
            _q(
                "timing",
                "R-012",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "Thresholds are fixed in a stamped M8 safety protocol before the first enforce run",
                "| R-012 |",
            ),
            _q(
                "pass",
                "R-009",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "from B0 A/A receipts, slow-noise sd ≤ 0.10 (per class and per pod) and "
                "frozen-rule replay ≤ 0.02 false accusations per healthy cell-hour",
                "| R-009 |",
            ),
            _q(
                "pass",
                "R-012",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "C5 made measurable: two replicas, spread, PDB and the kill-one gate AT-K01",
                "| R-012 |",
            ),
            _q(
                "pass",
                "acceptance matrix §8 'Enforce mode (M8.2)'",
                AUTH_SUPPORTING,
                MATRIX,
                "AT-R03, AT-R04, AT-K01, AT-K02 pass",
                "| Enforce mode (M8.2) |",
            ),
            _q(
                "consequence",
                "R-009",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "If it fails, no enforce-mode run until a PREREG6 candidate passes; if none passes "
                "by G-P (month 12), the existing G-P rule applies",
                "| R-009 |",
            ),
        ),
        tests=("AT-R03", "AT-R04", "AT-K01", "AT-K02"),
        tracker_row=False,
    ),
    GateSpec(
        "G-P",
        ("M8.1", "M8.2", "M8.3", "M8.4", "M8.5", "M8.6", "G-P"),
        "tracker §2 rows M8.1–M8.6 and 'Gate G-P (month 12)'; §3 roadmap months 10–12",
        (),
        (
            _q(
                "timing",
                "tracker §2 Gate G-P",
                AUTH_TRACKER,
                TRACKER,
                "Gate G-P (month 12)",
                "| **Gate G-P (month 12)** |",
            ),
            _q(
                "pass",
                "tracker §2 Gate G-P",
                AUTH_TRACKER,
                TRACKER,
                "Safety holds in M8.2/M8.5 and validation (exploratory) shows ≥ 20 % "
                "affected-class p99/SLO reduction vs LeastRequest",
                "| **Gate G-P (month 12)** |",
            ),
        ),
    ),
    GateSpec(
        "PREREG-R",
        ("M10.1", "M10.2"),
        "tracker §2 group 'M10 Pre-registration' (M10.1–M10.2); 00 §5; final package 02 §3",
        (),
        (
            _q(
                "timing",
                "final package 02 §3",
                AUTH_PACKAGE,
                DOC02,
                "PREREG-R, to be frozen in month 15 with fresh seeds",
            ),
            _q(
                "timing",
                "tracker §2 M10",
                AUTH_TRACKER,
                TRACKER,
                "Pre-registration (months 13–14)",
                "| **M10** |",
                "the two timing records differ (month 15 vs months 13–14); both quoted, not "
                "resolved here",
            ),
            _q("pass", "00 §5", AUTH_00, DOC00, "write PREREG-R before any real confirmatory run."),
            _q(
                "pass",
                "tracker §2 M10.2 (acceptance)",
                AUTH_TRACKER,
                TRACKER,
                "prereg hash recorded before any confirmatory run",
                "| M10.2 |",
            ),
            _q(
                "pass",
                "action plan gate table 'PREREG-R (month 15)'",
                AUTH_SUPPORTING,
                ACTION_PLAN,
                "hypotheses, families, n (P1-9), arms (P1-8), scenario set (D-020) frozen and "
                "hashed before the first confirmatory run",
                "| PREREG-R (month 15) |",
            ),
            _q(
                "consequence",
                "00 §5",
                AUTH_00,
                DOC00,
                "write PREREG-R before any real confirmatory run.",
                None,
                "no record states a separate consequence; this rule means no real confirmatory "
                "run starts without PREREG-R",
            ),
        ),
        tracker_row=False,
    ),
    GateSpec(
        "G-B2",
        ("M11.1", "M11.2", "M11.3", "G-B2"),
        "tracker §2 rows M11.1–M11.3 and 'Gate G-B2 (month 17)'; R-019 (analysis month 18)",
        ("D-042",),
        (
            _q(
                "timing",
                "tracker §2 Gate G-B2",
                AUTH_TRACKER,
                TRACKER,
                "Gate G-B2 (month 17)",
                "| **Gate G-B2 (month 17)** |",
            ),
            _q(
                "timing",
                "R-019",
                AUTH_DECISION,
                REFINEMENT_LOG,
                "G-B2: decision at month 17 (tracker), analysis complete at month 18 (00, 15)",
                "| R-019 |",
            ),
            _q(
                "pass",
                "tracker §2 Gate G-B2",
                AUTH_TRACKER,
                TRACKER,
                "H2, H3, H5 pass → C3-CG becomes a product component; otherwise negative-result "
                "paper and static recommendation",
                "| **Gate G-B2 (month 17)** |",
            ),
        ),
    ),
)


def find_quote(text: str, spec: QuoteSpec) -> int | None:
    """1-based line of the first line matching the spec (prefix and needle), else None."""
    for number, line in enumerate(text.splitlines(), start=1):
        if spec.line_prefix is not None and not line.startswith(spec.line_prefix):
            continue
        if spec.needle in line:
            return number
    return None


# D-042's sentence that blocks measurements until a measurement host is declared.
D042_BLOCK = (
    "Stability acceptance, B0, A/A, C0 measurements, and G-B2 begin only on a declared "
    "measurement host after it passes acceptance (future P-OPS1, with a new D-row)."
)


def blocking_quote(row: DecisionRow | None) -> str | None:
    """D-042's blocking sentence, if the record still says it."""
    if row is None or D042_BLOCK not in row.decision:
        return None
    return D042_BLOCK


GateStatus = Literal["pending", "in_progress", "blocked", "decided"]


@dataclass(frozen=True)
class GateState:
    status: GateStatus
    reason: str


def gate_state(
    spec: GateSpec,
    resolved: list[ResolvedMilestone],
    blocked: bool,
) -> GateState:
    """Status from the mapped milestones; blocked only when a cited record blocks it."""
    by_id = {m.id: m for m in resolved}
    statuses = [by_id[m].status for m in spec.milestones if m in by_id]
    if statuses and all(s.startswith("done") for s in statuses):
        return GateState("decided", "every mapped milestone is done; the outcome is a D-row")
    if blocked:
        return GateState(
            "blocked", "a record blocks the measurements this gate needs (see blocked_by)"
        )
    if any("progress" in s for s in statuses):
        return GateState("in_progress", "a mapped milestone is in progress")
    done = sum(s.startswith("done") for s in statuses)
    return GateState("pending", f"{done} of {len(spec.milestones)} mapped milestones done")


def first_open(spec: GateSpec, resolved: list[ResolvedMilestone]) -> str | None:
    """'M8.1 todo': the first mapped milestone that is not done, with its status."""
    by_id = {m.id: m for m in resolved}
    for task_id in spec.milestones:
        current = by_id.get(task_id)
        if current is None or not current.status.startswith("done"):
            return f"{task_id} {current.status if current else 'unknown'}"
    return None


def measurement_host_records(tracker: Tracker) -> list[str]:
    """D-rows after D-042 that mention a measurement host (a declaration would be one of them)."""
    out: list[str] = []
    after = False
    for row in tracker.decisions:
        if row.id == "D-042":
            after = True
            continue
        if after and "measurement host" in row.decision:
            out.append(row.id)
    return out


SOURCE_PATH = TRACKER
