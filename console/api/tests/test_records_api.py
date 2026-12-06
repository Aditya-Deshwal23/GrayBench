"""Record endpoints on the committed records, and the sealing rule on SYNTHETIC trees."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console.api.core import ROOT, Settings
from console.api.models import (
    Acceptance,
    Audit,
    ExperimentDetail,
    ExperimentList,
    Overview,
    PickerState,
    Results,
    Seeds,
)
from console.api.models import (
    TestbedNoise as NoiseModel,
)
from console.api.tests.conftest import client_for, raw_data_present
from console.api.tests.synthetic import write_experiment

TRACKER = ROOT / "progress-tracker.md"


def _raw_row(prefix: str) -> tuple[int, list[str]]:
    """(line number, cells split on ' | ') of the first tracker line starting with ``prefix``."""
    for number, line in enumerate(TRACKER.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith(prefix):
            return number, [c.strip() for c in line.strip().strip("|").split(" | ")]
    raise AssertionError(f"{prefix} not found")


def _newest_status_row() -> tuple[int, list[str]]:
    lines = TRACKER.read_text(encoding="utf-8").splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("## Status log"))
    rows = [(i + 1, ln) for i, ln in enumerate(lines) if i > start and ln.startswith("| M")]
    number, line = rows[-1]
    return number, [c.strip() for c in line.strip().strip("|").split(" | ")]


def test_every_response_has_generated_at_and_sources(client: TestClient) -> None:
    for path in (
        "/v1/overview",
        "/v1/experiments",
        "/v1/acceptance",
        "/v1/seeds",
        "/v1/audit",
        "/v1/picker/state",
        "/v1/testbed/noise",
    ):
        body = client.get(path).json()
        assert body["generated_at"]["clock"] == "api_host_wall", path
        assert body["generated_at"]["value"].endswith("Z"), path
        assert body["sources"], path
        for source in body["sources"]:
            assert not source["path"].startswith("/"), (path, source["path"])
            assert source["sha256"] or source["commit"] or source["kind"] != "file", path


GATE_ORDER = ["G-A", "G-B0", "G-C0", "Enforce", "G-P", "PREREG-R", "G-B2"]  # brief §G1


def test_overview_gates_milestones_and_gate_a(client: TestClient) -> None:
    body = Overview.model_validate(client.get("/v1/overview").json())
    gates = {g.id: g for g in body.gates}
    assert list(gates) == GATE_ORDER
    for gate_id in ("G-A", "G-B0", "G-C0", "G-P", "G-B2"):
        line, cells = _raw_row(f"| {gate_id} |")
        assert gates[gate_id].source.line == line
        assert (gates[gate_id].fails_when, gates[gate_id].then) == (cells[1], cells[2])
        quote_roles = {q.role for q in gates[gate_id].pass_rule + gates[gate_id].consequence}
        assert {"fails_when", "consequence"} <= quote_roles
    for gate_id in ("Enforce", "PREREG-R"):
        assert gates[gate_id].fails_when is None and gates[gate_id].then is None
    # Every quote is verbatim on the line it cites (or null with a note).
    for gate in body.gates:
        assert gate.timing and gate.pass_rule and gate.consequence, gate.id
        assert gate.reason, gate.id
        for quote in gate.timing + gate.pass_rule + gate.consequence:
            assert quote.quote is not None, (gate.id, quote.record, quote.note)
            assert quote.source.line is not None
            lines = (ROOT / quote.source.path).read_text(encoding="utf-8").splitlines()
            assert quote.quote in lines[quote.source.line - 1], (gate.id, quote.record)
    enforce = gates["Enforce"]
    assert {q.record for q in enforce.pass_rule} >= {"R-009", "R-012"}
    assert [t.id for t in enforce.tests] == ["AT-R03", "AT-R04", "AT-K01", "AT-K02"]
    for test in enforce.tests:
        line, cells = _raw_row(f"| {test.id} |")
        assert test.source is not None and test.source.line == line and test.status == cells[4]
    assert any(
        q.source.path.endswith("00_GRAYBENCH_FINAL_DECISION.md")
        for q in gates["PREREG-R"].pass_rule
    )
    d042_line, _ = _raw_row("| D-042 |")
    for gate_id in ("G-B0", "G-C0", "G-B2"):
        assert gates[gate_id].status == "blocked"
        assert gates[gate_id].reason.startswith("D-042: ")
        assert [b.record for b in gates[gate_id].blocked_by] == ["D-042"]
        assert gates[gate_id].blocked_by[0].source.line == d042_line
        assert gates[gate_id].blocked_by[0].quote in TRACKER.read_text(encoding="utf-8")
    for gate_id in ("Enforce", "G-P", "PREREG-R"):
        assert gates[gate_id].status == "pending" and not gates[gate_id].blocked_by
    assert gates["G-A"].status == "in_progress"
    assert gates["G-A"].reason.startswith(f"{body.gate_a.complete_in_persona} of 8 interviews")
    # Newest Status-log row wins (D-029), verbatim.
    line, cells = _newest_status_row()
    task = cells[0].split(" ")[0]
    milestone = next(m for m in body.milestones if m.id == task)
    assert milestone.origin == "status_log" and milestone.source.line == line
    assert milestone.status == cells[1] and milestone.evidence == cells[2]
    assert body.gate_a.required == 8 and body.gate_a.pass_threshold == 5
    assert body.gate_a.complete_in_persona == len(
        list((ROOT / "experiments" / "gate-a" / "notes").glob("P*.md"))
    )
    roles = {h.role: h for h in body.hosts}
    assert roles["development"].record is not None
    assert roles["development"].record.record == "D-042"
    assert roles["measurement"].declared is False


def test_d044_and_newest_status_row_verbatim_in_audit(client: TestClient) -> None:
    body = Audit.model_validate(client.get("/v1/audit?type=decision,status").json())
    line, cells = _raw_row("| D-044 |")
    d044 = next(e for e in body.events if e.subject == "D-044")
    assert d044.source_ref.line == line and d044.details.startswith(cells[2])
    assert d044.time is not None and d044.time.value == "2026-12-06"
    line, cells = _newest_status_row()
    status = next(e for e in body.events if e.type == "status" and e.source_ref.line == line)
    assert status.subject == cells[0] and cells[1] in status.details and cells[2] in status.details
    ids = [e.subject for e in body.events if e.type == "decision"]
    for missing_in_tracker in ("D-006", "D-011"):
        assert missing_in_tracker in ids  # from document 16 §1
    assert len(ids) == len(set(ids))


def test_audit_filters_and_order(client: TestClient) -> None:
    assert client.get("/v1/audit?type=bogus").status_code == 422
    assert client.get("/v1/audit?since=yesterday").status_code == 422
    body = Audit.model_validate(client.get("/v1/audit?type=decision&since=2026-12-06").json())
    assert body.events and all(e.type == "decision" for e in body.events)
    assert all(e.time is not None and e.time.value >= "2026-12-06" for e in body.events)
    planned = {p.type for p in body.planned_types}
    assert planned == {"exclusion", "recovery", "cap_release", "mode_change"}
    full = Audit.model_validate(client.get("/v1/audit").json())
    keys = [e.time.value if e.time else "" for e in full.events if e.time]
    dates = [k[:10] for k in keys]
    assert dates == sorted(dates, reverse=True)


def test_experiment_list_ids_and_planned(client: TestClient) -> None:
    body = ExperimentList.model_validate(client.get("/v1/experiments").json())
    ids = [e.id for e in body.experiments]
    assert ids[-3:] == ["sim-gb5", "sim-gate4", "sim-gate3"]
    assert "gate-a" not in ids and {"smoke", "b0-realism"} <= set(ids)
    sims = {e.id: e for e in body.experiments if e.format == "sim_evidence"}
    assert all(e.evidence.level == "SIM" and e.evidence.label == "Simulator" for e in sims.values())
    assert (sims["sim-gb5"].runs.planned, sims["sim-gb5"].runs.done) == (9720, 9720)
    assert sims["sim-gb5"].seeds[0].ranges == ["72000–72029"]
    assert sims["sim-gate4"].seeds[0].ranges == ["60000–60015"]
    assert sims["sim-gate3"].seeds[0].ranges == ["50000–50015"]
    b0 = next(e for e in body.experiments if e.id == "b0-realism")
    assert b0.status == "draft" and b0.sealed and b0.runs.planned is None
    assert [b.record for b in b0.blocked_by] == ["D-042"]
    assert [p.key for p in body.planned] == [
        "gate-c0",
        "m8-picker-testbed",
        "m10-prereg",
        "m11-confirmatory",
    ]
    assert all(p.planned.availability == "planned" for p in body.planned)


@pytest.mark.parametrize(
    ("exp_id", "total"), [("sim-gb5", 23), ("sim-gate4", 15), ("sim-gate3", 17), ("b0-realism", 10)]
)
def test_freeze_tables_match_current_files(client: TestClient, exp_id: str, total: int) -> None:
    body = ExperimentDetail.model_validate(client.get(f"/v1/experiments/{exp_id}").json())
    assert body.freeze is not None
    assert body.freeze.total == total and body.freeze.matched == total


def test_sim_gb5_results_equal_stored_values(client: TestClient) -> None:
    body = Results.model_validate(client.get("/v1/experiments/sim-gb5/results").json())
    stored = json.loads((ROOT / "sim/gb5/results/gate5_eval.json").read_text(encoding="utf-8"))
    assert not body.sealed and body.evidence.level == "SIM"
    pg = next(r for r in body.regret if r.arm == "c3cg2_pg")
    assert (round(pg.value, 3), round(pg.lo or 0, 3), round(pg.hi or 0, 3)) == (1.096, 1.065, 1.202)
    wcr = stored["worst_case_regret"]["c3cg2_pg"]
    assert (pg.value, pg.lo, pg.hi) == (wcr["value"], wcr["ci"][0], wcr["ci"][1])
    h1 = [e for e in body.effects if e.hypothesis == "H1"]
    assert [(e.scenario, e.pct, e.lo, e.hi, e.wins, e.n) for e in h1] == [
        (r["scenario"], r["pct"], r["lo"], r["hi"], r["wins"], r["n"])
        for r in stored["H1"]["results"]
    ]
    prereg = (ROOT / "sim/gb5/PREREG5.md").read_text(encoding="utf-8").splitlines()
    for h in body.hypotheses:
        assert h.source.line is not None
        assert prereg[h.source.line - 1].startswith(f"{h.id} ({h.name}): ")
    assert {f.id: f.value for f in body.decision_flags} == stored["decision"]


def test_sim_gb5_serves_every_preregistered_hypothesis(client: TestClient) -> None:
    """H1…H9 of PREREG5 §6, none omitted; H8 rows and H9 retention exactly as stored."""
    body = Results.model_validate(client.get("/v1/experiments/sim-gb5/results").json())
    stored = json.loads((ROOT / "sim/gb5/results/gate5_eval.json").read_text(encoding="utf-8"))
    prereg = (ROOT / "sim/gb5/PREREG5.md").read_text(encoding="utf-8").splitlines()
    labelled = [ln.split(" ", 1)[0] for ln in prereg if re.match(r"^H\d+ \([^)]*\): ", ln)]
    assert labelled == [f"H{n}" for n in range(1, 10)]
    assert [h.id for h in body.hypotheses] == labelled
    by_id = {h.id: h for h in body.hypotheses}
    assert (by_id["H8"].name, by_id["H9"].name) == ("reported", "component retention")
    assert all(h.reason is None for h in body.hypotheses)
    assert {c.key: c.value for c in by_id["H8"].counts} == {
        "sh_better": stored["H8"]["sh_better"],
        "sh_worse": stored["H8"]["sh_worse"],
    }
    keys = ("scenario", "a", "b", "pct", "lo", "hi", "wins", "n", "p", "p_holm")
    for hid in ("H7", "H8"):
        rows = [e for e in body.effects if e.hypothesis == hid]
        assert [
            (e.scenario, e.arm, e.comparator, e.pct, e.lo, e.hi, e.wins, e.n, e.p, e.p_holm)
            for e in rows
        ] == [tuple(r[k] for k in keys) for r in stored[hid]["results"]]
        assert all(e.hypothesis_kind == "reported" for e in rows)
        assert all(e.hypothesis_source and e.hypothesis_source.line for e in rows)
    h9_rows = [e for e in body.effects if e.hypothesis == "H9"]
    expected = [r for ab in stored["H9"].values() for r in ab["results"]]
    assert [(e.scenario, e.arm, e.comparator, e.pct, e.p_holm) for e in h9_rows] == [
        (r["scenario"], r["a"], r["b"], r["pct"], r["p_holm"]) for r in expected
    ]
    assert [r.ablation for r in body.retention] == list(stored["H9"])
    for item in body.retention:
        record = stored["H9"][item.ablation]
        assert item.sig_worse_without == record["sig_worse_without"]
        assert item.sig_better_without == record["sig_better_without"]
        assert item.retained_with_evidence == record["retained_with_evidence"]
        assert item.worst_case_regret == record["worst_case_regret"]
        assert item.rows == len(record["results"]) and item.comparator == "c3cg2_pg"


def test_b0_results_sealed_without_effects(client: TestClient) -> None:
    body = Results.model_validate(client.get("/v1/experiments/b0-realism/results").json())
    assert body.sealed and body.availability == "sealed"
    assert body.effects == [] and body.regret == [] and body.run_summaries == []
    assert body.runs_remaining is None and "unknown" in body.sealed_reason
    assert body.planned is not None and body.planned.building_milestone.id == "M2.3"


def test_sealing_rule_on_synthetic_confirmatory_experiment(tmp_path: Path) -> None:
    write_experiment(tmp_path, "confirmatory", seeds=[99000, 99001], ok_seeds=[99000])
    client = client_for(Settings(root=tmp_path))
    body = Results.model_validate(client.get("/v1/experiments/synth/results").json())
    assert body.sealed and body.runs_total == 2 and body.runs_remaining == 1
    assert body.effects == [] and body.run_summaries == [] and body.availability == "sealed"

    done = tmp_path / "done"
    write_experiment(done, "confirmatory", seeds=[99000, 99001], ok_seeds=[99000, 99001])
    complete = Results.model_validate(
        client_for(Settings(root=done)).get("/v1/experiments/synth/results").json()
    )
    assert not complete.sealed and complete.runs_remaining == 0
    # The runs are SYNTHETIC: no summary.json is listed in the manifest, so nothing is shown.
    assert all(s.availability == "unavailable" and s.reason for s in complete.run_summaries)


def test_smoke_detail_and_results(client: TestClient) -> None:
    detail = ExperimentDetail.model_validate(client.get("/v1/experiments/smoke").json())
    results = Results.model_validate(client.get("/v1/experiments/smoke/results").json())
    assert not results.sealed
    if raw_data_present():
        assert len(detail.runs) >= 2 and any(r.status != "ok" for r in detail.runs)
        assert all(r.evidence.level == "K8S-dev" for r in detail.runs)
        assert all("/Users/" not in (r.failure_reason or "") for r in detail.runs)
        assert results.availability == "available" and len(results.run_summaries) == 2
    else:
        assert detail.runs == [] and detail.runs_reason
        assert results.availability == "unavailable" and results.reason


def test_acceptance_seeds_picker_and_noise(client: TestClient) -> None:
    acceptance = Acceptance.model_validate(client.get("/v1/acceptance").json())
    line, cells = _raw_row("| AT-U01 |")
    first = acceptance.rows[0]
    assert (first.id, first.source.line) == ("AT-U01", line)
    assert first.pass_criterion == cells[2].replace("\\|", "|") == "|Δ| ≤ 1e-9 on every vector"
    assert acceptance.total == len(acceptance.rows) == 58

    seeds = Seeds.model_validate(client.get("/v1/seeds").json())
    blocks = [(b.start, b.end) for row in seeds.rows for b in row.blocks]
    assert seeds.next_free_block is not None
    nxt = seeds.next_free_block
    assert nxt.start % 100 == 0 and nxt.end == nxt.start + 99
    assert not any(s <= nxt.end and nxt.start <= e for s, e in blocks)
    prev = nxt.start - 100
    assert prev < 91000 or any(s <= prev + 99 and prev <= e for s, e in blocks)

    picker = PickerState.model_validate(client.get("/v1/picker/state").json())
    assert picker.availability == "planned"
    assert picker.planned.building_milestone.id == "M7.4"
    chain = [c.id for c in picker.planned.prerequisite_chain]
    assert chain[:2] == ["M7.2", "M7.1"]
    assert len(picker.catalog) == 18 and picker.catalog[0].metric.startswith(
        "`graybench_decisions_total"
    )
    assert any("class-table hash" in a for a in picker.amendment_additions)

    noise = NoiseModel.model_validate(client.get("/v1/testbed/noise").json())
    assert noise.availability == "not_measured"
    assert [r.id for r in noise.acceptance_rows] == ["AT-R03", "AT-R04"]
    assert noise.status_rows and all(s.task == "M2.3a" for s in noise.status_rows)
    assert {q.record for q in noise.reason_records} == {"D-042", "AT-R03"}


def test_milestone_chain_statuses_come_from_the_tracker(client: TestClient) -> None:
    body = client.get("/v1/milestones/M12.3/chain").json()
    head = body["building_milestone"]
    line, cells = _raw_row("| M12.3 |")
    assert head["id"] == "M12.3" and head["depends_on"] == ["M12.2"]
    overview = Overview.model_validate(client.get("/v1/overview").json())
    statuses = {m.id: m.status for m in overview.milestones}
    assert head["status"] == statuses["M12.3"]
    for item in body["prerequisite_chain"]:
        assert item["status"] == statuses.get(item["id"], item["status"])
    assert client.get("/v1/milestones/M99.9/chain").status_code == 404
