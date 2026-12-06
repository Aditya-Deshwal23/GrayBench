"""Pure parsers of the project records the console serves verbatim (no I/O).

Sources: ``progress-tracker.md`` (§2 tasks, §4 gates, §8 and the decision-log continuation, Appendix
AT, Status log), ``docs/final-package/16_…`` (§1 decisions, §2 deviations), the seed registry, the
refinement report §8 catalog and the PREREG5 hypotheses and decision rules. Line numbers are 1-based
lines of the file they came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from console.api.mdparse import Row, find_table, sections, split_cells, strip_emphasis, tables

TRACKER = "progress-tracker.md"
DOC16 = "docs/final-package/16_DECISION_LOG_AND_EXPERIMENT_DEVIATIONS.md"
SEED_REGISTRY = "experiments/SEED_REGISTRY.md"
REPORT = "docs/refinement/GRAYBENCH_COMPLETE_REFINEMENT_REPORT.md"
PREREG5 = "sim/gb5/PREREG5.md"

_TASK = re.compile(r"^(M\d+(?:\.\d+)?[a-z]?)(?![\w.])")
_GATE_TASK = re.compile(r"^Gate (G-[A-Z0-9]+)\b")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DECISION_ID = re.compile(r"^[DR]-\d{3}$")
_LEVEL = re.compile(r"(?<![\w-])(K8S-dev|SRC|UNIT|SIM|SEP|PROXY|K8S|RFAULT|CUST|PROD)(?![\w-])")


def task_key(cell: str) -> str | None:
    """Task id of a §2 or Status-log cell: 'M0.1 (P01: …)' → 'M0.1', 'Gate G-P (…)' → 'G-P'."""
    text = strip_emphasis(cell)
    match = _TASK.match(text)
    if match:
        return match.group(1)
    gate = _GATE_TASK.match(text)
    return gate.group(1) if gate else None


def evidence_levels(text: str) -> list[str]:
    """Evidence levels named in free text, in order of first mention (brief §F5 + K8S-dev)."""
    seen: list[str] = []
    for match in _LEVEL.finditer(text):
        if match.group(1) not in seen:
            seen.append(match.group(1))
    return seen


def _cell(cells: tuple[str, ...], index: int) -> str | None:
    return cells[index] if index < len(cells) else None


@dataclass(frozen=True)
class TaskRow:
    id: str
    label: str
    title: str
    depends_on: str
    acceptance: str
    status: str
    evidence: str
    date: str
    line: int


@dataclass(frozen=True)
class GateRow:
    id: str
    fails_when: str
    then: str
    line: int


@dataclass(frozen=True)
class DecisionRow:
    id: str
    date: str | None
    decision: str
    evidence: str | None
    supersedes: str | None
    reversible: str | None
    path: str
    line: int


@dataclass(frozen=True)
class StatusRow:
    task: str
    key: str | None
    status: str
    evidence: str
    date: str | None
    commit: str | None
    line: int


@dataclass(frozen=True)
class AcceptanceRecord:
    id: str
    requirement: str
    pass_criterion: str
    gate: str
    status: str
    evidence: str
    line: int


@dataclass(frozen=True)
class Tracker:
    tasks: tuple[TaskRow, ...]
    gates: tuple[GateRow, ...]
    decisions: tuple[DecisionRow, ...]
    status_rows: tuple[StatusRow, ...]
    acceptance: tuple[AcceptanceRecord, ...]
    warnings: tuple[str, ...]

    def decision(self, decision_id: str) -> DecisionRow | None:
        for row in self.decisions:
            if row.id == decision_id:
                return row
        return None


def _decision(row: Row, columns: tuple[str, ...], path: str) -> DecisionRow | None:
    cells = row.cells
    if not cells or not _DECISION_ID.match(cells[0]):
        return None
    by_name = {name: _cell(cells, i) for i, name in enumerate(columns)}
    return DecisionRow(
        id=cells[0],
        date=by_name.get("Date"),
        decision=by_name.get("Decision") or "",
        evidence=by_name.get("Evidence + approval") or by_name.get("Evidence"),
        supersedes=by_name.get("Supersedes"),
        reversible=by_name.get("Reversible?"),
        path=path,
        line=row.line,
    )


def parse_tracker(text: str) -> Tracker:
    all_tables = tables(text)
    warnings: list[str] = []

    tasks: list[TaskRow] = []
    t2 = find_table(all_tables, "2. Milestones", "ID")
    if t2 is None:
        warnings.append("tracker §2 task table not found")
    else:
        for row in t2.rows:
            cells = row.cells
            key = task_key(cells[0]) if cells else None
            status = strip_emphasis(_cell(cells, 4) or "")
            if key is None or not status:
                continue
            tasks.append(
                TaskRow(
                    id=key,
                    label=strip_emphasis(cells[0]),
                    title=strip_emphasis(_cell(cells, 1) or ""),
                    depends_on=strip_emphasis(_cell(cells, 2) or ""),
                    acceptance=_cell(cells, 3) or "",
                    status=status,
                    evidence=_cell(cells, 5) or "",
                    date=_cell(cells, 6) or "",
                    line=row.line,
                )
            )

    gates: list[GateRow] = []
    t4 = find_table(all_tables, "4. Kill and re-scope", "Gate")
    if t4 is None:
        warnings.append("tracker §4 gate table not found")
    else:
        gates = [
            GateRow(r.cells[0], _cell(r.cells, 1) or "", _cell(r.cells, 2) or "", r.line)
            for r in t4.rows
            if r.cells
        ]

    decisions: list[DecisionRow] = []
    for prefix in ("8. Decision log", "Decision log continuation"):
        table = find_table(all_tables, prefix, "ID")
        if table is None:
            warnings.append(f"tracker decision table '{prefix}' not found")
            continue
        for row in table.rows:
            parsed = _decision(row, table.header, TRACKER)
            if parsed is not None:
                decisions.append(parsed)

    status_rows: list[StatusRow] = []
    ts = find_table(all_tables, "Status log", "Task")
    if ts is None:
        warnings.append("tracker Status log table not found")
    else:
        for row in ts.rows:
            cells = row.cells
            if len(cells) < 3:
                continue
            date_index = next(
                (i for i in range(2, len(cells)) if _DATE.match(cells[i])), len(cells)
            )
            status_rows.append(
                StatusRow(
                    task=cells[0],
                    key=task_key(cells[0]),
                    status=cells[1],
                    evidence=" | ".join(cells[2:date_index]),
                    date=cells[date_index] if date_index < len(cells) else None,
                    commit=" | ".join(cells[date_index + 1 :]) or None,
                    line=row.line,
                )
            )

    acceptance: list[AcceptanceRecord] = []
    ta = find_table(all_tables, "Appendix AT", "ID")
    if ta is None:
        warnings.append("tracker Appendix AT table not found")
    else:
        for row in ta.rows:
            c = row.cells
            acceptance.append(
                AcceptanceRecord(
                    id=c[0],
                    requirement=_cell(c, 1) or "",
                    pass_criterion=_cell(c, 2) or "",
                    gate=_cell(c, 3) or "",
                    status=_cell(c, 4) or "",
                    evidence=_cell(c, 5) or "",
                    line=row.line,
                )
            )
    return Tracker(
        tuple(tasks),
        tuple(gates),
        tuple(decisions),
        tuple(status_rows),
        tuple(acceptance),
        tuple(warnings),
    )


def parse_doc16_decisions(text: str) -> list[DecisionRow]:
    """Decision rows of document 16 §1 (D-001…D-017)."""
    table = find_table(tables(text), "1. Decisions", "ID")
    if table is None:
        return []
    out = [_decision(row, table.header, DOC16) for row in table.rows]
    return [row for row in out if row is not None]


@dataclass(frozen=True)
class DeviationRecord:
    id: str | None
    text: str
    effect: str | None
    path: str
    line: int


def parse_doc16_deviations(text: str) -> list[DeviationRecord]:
    """Document 16 §2 'Experiment deviations and disclosures (PREREG5 programme)', X1…Xn."""
    table = find_table(tables(text), "2. Experiment deviations", "#")
    if table is None:
        return []
    return [
        DeviationRecord(r.cells[0], _cell(r.cells, 1) or "", _cell(r.cells, 2), DOC16, r.line)
        for r in table.rows
        if r.cells
    ]


@dataclass(frozen=True)
class SeedRecord:
    range: str
    use: str
    source: str
    registered: str
    context: str | None
    line: int


@dataclass(frozen=True)
class NoteRecord:
    text: str
    line: int
    line_end: int


def parse_seed_registry(text: str) -> tuple[list[SeedRecord], list[NoteRecord]]:
    """Every row of every 'Range' table, and every 'Usage note' paragraph."""
    lines = text.splitlines()
    rows: list[SeedRecord] = []
    for table in tables(text):
        if not table.header or table.header[0] != "Range":
            continue
        context: str | None = None
        k = table.header_line - 2
        while k >= 0 and not lines[k].strip():
            k -= 1
        if k >= 0 and split_cells(lines[k]) is None and not lines[k].startswith("#"):
            context = lines[k].strip()
        for row in table.rows:
            c = row.cells
            rows.append(
                SeedRecord(
                    range=c[0],
                    use=_cell(c, 1) or "",
                    source=_cell(c, 2) or "",
                    registered=_cell(c, 3) or "",
                    context=context,
                    line=row.line,
                )
            )
    notes: list[NoteRecord] = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("Usage note"):
            start = i
            while i + 1 < len(lines) and lines[i + 1].strip():
                i += 1
            notes.append(
                NoteRecord(" ".join(x.strip() for x in lines[start : i + 1]), start + 1, i + 1)
            )
        i += 1
    return rows, notes


@dataclass(frozen=True)
class CatalogRow:
    metric: str
    unit_type: str
    window: str
    source: str
    freshness: str
    line: int


def parse_report_catalog(text: str) -> tuple[list[CatalogRow], int | None]:
    """Refinement report §8 metric catalog (R-021), verbatim, and the section's heading line."""
    table = find_table(tables(text), "8. Area F", "Metric")
    if table is None:
        return [], None
    rows = [
        CatalogRow(
            r.cells[0],
            _cell(r.cells, 1) or "",
            _cell(r.cells, 2) or "",
            _cell(r.cells, 3) or "",
            _cell(r.cells, 4) or "",
            r.line,
        )
        for r in table.rows
    ]
    return rows, table.heading_line


@dataclass(frozen=True)
class HypothesisRecord:
    id: str
    name: str
    statement: str
    line: int
    line_end: int


_HYPOTHESIS = re.compile(r"^(H\d+) \(([^)]*)\): (.*)$")


def parse_prereg5_hypotheses(text: str) -> list[HypothesisRecord]:
    """'H<n> (<name>): <statement>' lines of PREREG5 §6, with indented continuation lines."""
    lines = text.splitlines()
    out: list[HypothesisRecord] = []
    for i, line in enumerate(lines):
        match = _HYPOTHESIS.match(line)
        if not match:
            continue
        parts = [match.group(3)]
        j = i
        while j + 1 < len(lines) and lines[j + 1].startswith("    "):
            j += 1
            parts.append(lines[j].strip())
        out.append(HypothesisRecord(match.group(1), match.group(2), " ".join(parts), i + 1, j + 1))
    return out


@dataclass(frozen=True)
class FlagRecord:
    id: str
    text: str
    line: int


_FLAG = re.compile(r"(?<!\S)(D[1-9]|K[1-9]|R2)(?: \(([^)]*)\))?: ")


def parse_prereg5_flags(text: str) -> list[FlagRecord]:
    """Decision rules of PREREG5 §7 (D1…D3, K1, K2 and the R2 screen), verbatim."""
    section = next((s for s in sections(text) if s.title.startswith("7. Decision rules")), None)
    if section is None:
        return []
    body_lines = section.body.splitlines()
    joined = ""
    offsets: list[tuple[int, int]] = []
    for index, raw in enumerate(body_lines):
        piece = raw.strip()
        if not piece:
            continue
        offsets.append((len(joined) + (1 if joined else 0), section.line + 1 + index))
        joined = f"{joined} {piece}" if joined else piece
    marks = list(_FLAG.finditer(joined))
    out: list[FlagRecord] = []
    for position, match in enumerate(marks):
        end = marks[position + 1].start() if position + 1 < len(marks) else len(joined)
        line = max((ln for start, ln in offsets if start <= match.start()), default=section.line)
        out.append(FlagRecord(match.group(1), joined[match.start() : end].strip(), line))
    return out


def first_heading(text: str) -> tuple[str, int] | None:
    for section in sections(text):
        if section.level == 1:
            return strip_emphasis(section.title), section.line
    return None


def section_by_title(text: str, prefix: str) -> tuple[str, int, int] | None:
    """Body text of the first section whose title starts with ``prefix``: (body, line, line_end)."""
    for section in sections(text):
        if section.title.startswith(prefix):
            return section.body, section.line, section.line_end
    return None
