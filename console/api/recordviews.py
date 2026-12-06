"""GET /v1/acceptance, /v1/seeds, /v1/picker/state (planned), /v1/testbed/noise (not measured)."""

from __future__ import annotations

from graybench_runner import seeds as runner_seeds

from console.api.core import redact
from console.api.milestones import blocking_quote
from console.api.models import (
    Acceptance,
    AcceptanceRow,
    CatalogMetric,
    LineRef,
    PickerState,
    RecordQuote,
    SeedBlockModel,
    SeedRow,
    Seeds,
    StatusRowModel,
    TestbedNoise,
    UsageNote,
)
from console.api.planned import planned
from console.api.records import REPORT, SEED_REGISTRY, TRACKER, AcceptanceRecord
from console.api.repo import Repo, SourceLog

UI_CONTEXT = "ui-context.md"


def _at_row(repo: Repo, row: AcceptanceRecord) -> AcceptanceRow:
    root = repo.settings.root
    return AcceptanceRow(
        id=row.id,
        requirement=redact(row.requirement, root),
        pass_criterion=redact(row.pass_criterion, root),
        gate=redact(row.gate, root),
        status=redact(row.status, root),
        evidence=redact(row.evidence, root),
        source=LineRef(path=TRACKER, line=row.line),
    )


def acceptance(repo: Repo) -> Acceptance:
    log = SourceLog()
    loaded = repo.tracker()
    rows: list[AcceptanceRow] = []
    if loaded is not None:
        tracker, snap = loaded
        log.file(snap, "SRC", "Appendix AT (verbatim)")
        rows = [_at_row(repo, row) for row in tracker.acceptance]
    return Acceptance(generated_at=repo.now(), sources=log.list(), rows=rows, total=len(rows))


def _blocks(text: str) -> list[SeedBlockModel]:
    """Blocks of one Range cell, parsed by the runner's own registry parser."""
    try:
        parsed = runner_seeds.parse_registry(f"| Range |\n|---|\n| {text} |\n")
    except runner_seeds.SeedRegistryError:
        return []
    return [SeedBlockModel(start=b.start, end=b.end) for b in parsed]


def seeds(repo: Repo) -> Seeds:
    log = SourceLog()
    loaded = repo.registry()
    rows: list[SeedRow] = []
    notes: list[UsageNote] = []
    next_free: SeedBlockModel | None = None
    if loaded is not None:
        records, note_records, snap = loaded
        log.file(snap, "SRC")
        rows = [
            SeedRow(
                range=r.range,
                use=r.use,
                source_text=r.source,
                registered=r.registered,
                blocks=_blocks(r.range),
                context=r.context,
                source=LineRef(path=SEED_REGISTRY, line=r.line),
            )
            for r in records
        ]
        notes = [
            UsageNote(
                text=n.text, source=LineRef(path=SEED_REGISTRY, line=n.line, line_end=n.line_end)
            )
            for n in note_records
        ]
        try:
            blocks = runner_seeds.parse_registry(snap.text())
        except runner_seeds.SeedRegistryError:
            blocks = ()
        start = runner_seeds.FIRST_ALLOCATABLE
        while any(
            b.overlaps(runner_seeds.SeedBlock(start, start + runner_seeds.BLOCK_SIZE - 1))
            for b in blocks
        ):
            start += runner_seeds.BLOCK_SIZE
        if blocks:
            next_free = SeedBlockModel(start=start, end=start + runner_seeds.BLOCK_SIZE - 1)
    rule = (
        f"next free block = the first {runner_seeds.BLOCK_SIZE}-seed block from "
        f"{runner_seeds.FIRST_ALLOCATABLE} that overlaps no registered range (the rule of "
        "`graybench seeds allocate`; this API never allocates)"
    )
    return Seeds(
        generated_at=repo.now(),
        sources=log.list(),
        rows=rows,
        usage_notes=notes,
        next_free_block=next_free,
        next_free_rule=rule,
    )


def picker_state(repo: Repo) -> PickerState:
    log = SourceLog()
    plan = planned(repo, log, "picker_state")
    catalog: list[CatalogMetric] = []
    heading_line: int | None = None
    loaded = repo.catalog()
    if loaded is not None:
        rows, heading_line, snap = loaded
        log.file(snap, "SRC", "metric catalog (R-021)")
        catalog = [
            CatalogMetric(
                metric=r.metric,
                unit_type=r.unit_type,
                window=r.window,
                source=r.source,
                freshness=r.freshness,
                line=r.line,
            )
            for r in rows
        ]
    additions: list[str] = []
    addition_line: int | None = None
    ui = repo.text(UI_CONTEXT)
    if ui is not None:
        text, snap = ui
        log.file(snap, "SRC")
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if line.startswith("- **§5.5 Picker inspector:**"):
                addition_line = index + 1
                for item in lines[index + 1 :]:
                    if not item.startswith("  - "):
                        break
                    additions.append(item[4:].strip())
                break
    return PickerState(
        generated_at=repo.now(),
        sources=log.list(),
        availability="planned",
        what="Picker inspector: the C3-CG2.1 picker's live state (ui-context §5.5)",
        planned=plan,
        catalog=catalog,
        catalog_source=LineRef(path=REPORT, line=heading_line),
        amendment_additions=additions,
        amendment_source=LineRef(path=UI_CONTEXT, line=addition_line),
    )


def testbed_noise(repo: Repo) -> TestbedNoise:
    log = SourceLog()
    plan = planned(repo, log, "noise")
    loaded = repo.tracker()
    rows: list[AcceptanceRow] = []
    status_rows: list[StatusRowModel] = []
    quotes: list[RecordQuote] = []
    if loaded is not None:
        tracker, snap = loaded
        log.file(snap, "SRC")
        rows = [_at_row(repo, r) for r in tracker.acceptance if r.id in ("AT-R03", "AT-R04")]
        status_rows = [
            StatusRowModel(
                task=s.task,
                status=s.status,
                evidence=redact(s.evidence, repo.settings.root),
                date=s.date,
                commit=s.commit,
                source=LineRef(path=TRACKER, line=s.line),
            )
            for s in tracker.status_rows
            if s.key == "M2.3a"
        ]
        d042 = tracker.decision("D-042")
        quote = blocking_quote(d042)
        if d042 is not None and quote is not None:
            quotes.append(
                RecordQuote(
                    record="D-042", quote=quote, source=LineRef(path=TRACKER, line=d042.line)
                )
            )
        for row in rows:
            if row.id == "AT-R03":
                quotes.append(RecordQuote(record="AT-R03", quote=row.status, source=row.source))
    reason = " ".join(
        (
            "No A/A runs exist. Gate B0, A/A and the noise gate run only on a declared",
            "measurement host (D-042), and AT-R03 v2 is required before the PREREG-B0 freeze",
            "(Appendix AT, AT-R03). The rows below are the SIM estimator validation records,",
            "not a testbed measurement.",
        )
    )
    return TestbedNoise(
        generated_at=repo.now(),
        sources=log.list(),
        availability="not_measured",
        reason=reason,
        reason_records=quotes,
        evidence_note="SIM estimator validation (graybench replay --selftest), not a measurement",
        acceptance_rows=rows,
        status_rows=status_rows,
        planned=plan,
    )
