"""Committed demo-data fixtures (console/demo-data/v1) against the contract (task C3 stage 1).

Where the git-ignored raw data exists (.graybench-data), re-extraction must reproduce the committed
fixture bytes exactly; in CI those two tests skip (the raw data is never pushed).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "console"))

import demo_data as dd  # noqa: E402

FIXTURES = ROOT / "console" / "demo-data" / "v1"
ARCHIVE = ROOT / ".graybench-data" / "archive" / "p-ops1a.tar.gz"
IT_DIR = ROOT / ".graybench-data" / "it"


def test_committed_fixtures_valid() -> None:
    assert dd.validate(FIXTURES) == []
    rec = json.loads((FIXTURES / "recorded-run.json").read_text(encoding="utf-8"))
    assert (FIXTURES / "recorded-run.json").stat().st_size <= dd.RECORDED_MAX_BYTES
    assert rec["run"]["selection"]["rank"] == 10 and rec["run"]["selection"]["of"] == 20
    assert rec["run"]["routing"] == dd.ROUTING_AS_RECORDED
    manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["generated_by"]["tree_clean"] is True
    assert manifest["generated_by"]["script_commit"]


def test_validate_flags_codes_and_tampering(tmp_path: Path) -> None:
    for f in FIXTURES.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes())
    sim = json.loads((tmp_path / "simulation.json").read_text(encoding="utf-8"))
    sim["study"] = "SIM evidence (D-056)"
    (tmp_path / "simulation.json").write_text(json.dumps(sim), encoding="utf-8")
    problems = dd.validate(tmp_path)
    assert any("SHA-256 or size" in p for p in problems)
    assert any("codes in UI text" in p for p in problems)


def test_bundle_round_trip(tmp_path: Path) -> None:
    out = tmp_path / "demo-data.js"
    dd.bundle(FIXTURES, out)
    text = out.read_text(encoding="utf-8")
    prefix = text.split("window.GRAYBENCH_DEMO = ", 1)[1]
    obj = json.loads(prefix.rstrip().removesuffix(";"))
    assert set(obj) == {"manifest", "recorded_run", "routing_proof", "simulation"}
    assert obj["simulation"] == json.loads((FIXTURES / "simulation.json").read_text("utf-8"))


@pytest.mark.skipif(not ARCHIVE.is_file(), reason="raw run archive is git-ignored (not in CI)")
def test_reextraction_reproduces_recorded_run() -> None:
    fixture, _ = dd.build_recorded_run(dd.Archive(ARCHIVE))
    assert dd.dumps(fixture, compact=True) == (FIXTURES / "recorded-run.json").read_bytes()


@pytest.mark.skipif(not IT_DIR.is_dir(), reason="raw IT reports are git-ignored (not in CI)")
def test_reextraction_reproduces_routing_proof() -> None:
    fixture, _ = dd.build_routing_proof(IT_DIR)
    assert dd.dumps(fixture, compact=False) == (FIXTURES / "routing-proof.json").read_bytes()
