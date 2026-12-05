"""Tests of tally.py on SYNTHETIC (fake) notes only. No Gate A interview has been held (P-M3)."""

from __future__ import annotations

import io
import re
import shutil
from contextlib import redirect_stdout
from pathlib import Path

import pytest
import tally

FIX = Path(__file__).resolve().parent / "fixtures_SYNTHETIC"
TEMPLATE = Path(__file__).resolve().parents[1] / "notes" / "TEMPLATE.md"


@pytest.fixture
def notes(tmp_path: Path) -> Path:
    for path in FIX.glob("P*.md"):
        shutil.copy(path, tmp_path / path.name)
    return tmp_path


def set_code(path: Path, code: str, c1: str, c2: str, agreed: str = "-") -> None:
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(rf"^\| {code} \|.*$", f"| {code} | {c1} | {c2} | {agreed} |", text, flags=re.M)
    assert n == 1
    path.write_text(new, encoding="utf-8")


def set_meta(path: Path, key: str, value: str) -> None:
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(rf"^\| {key} \|.*$", f"| {key} | {value} |", text, flags=re.M)
    assert n == 1
    path.write_text(new, encoding="utf-8")


def run(folder: Path, *extra: str) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = tally.main([str(folder), *extra])
    return code, out.getvalue()


def test_fixtures_are_marked_synthetic_and_refused_by_default(notes: Path) -> None:
    for path in FIX.glob("P*.md"):
        assert "| data | SYNTHETIC |" in path.read_text(encoding="utf-8")
    code, out = run(notes)
    assert code == 2
    assert out.count("refused without --allow-synthetic") == 8
    assert "verdict: NOT EVALUATED" in out


def test_five_of_eight_pass(notes: Path) -> None:
    code, out = run(notes, "--allow-synthetic")
    assert code == 0
    assert "SYNTHETIC input" in out
    assert re.findall(r"^(P\d\d)  pass$", out, flags=re.M) == ["P01", "P02", "P03", "P04", "P05"]
    assert "P06  no — class_specific=no, names_family=no" in out
    assert "P08  no — last_12_months=unclear" in out
    assert "complete and in persona: 8 of 8; passes: 5; verdict: PASS" in out


def test_four_of_eight_fail(notes: Path) -> None:
    set_code(notes / "P05.md", "names_workaround", "no", "no")
    code, out = run(notes, "--allow-synthetic")
    assert code == 0
    assert "passes: 4; verdict: FAIL" in out


def test_disagreement_is_listed_not_resolved(notes: Path) -> None:
    set_code(notes / "P02.md", "manual_action", "yes", "no")
    code, out = run(notes, "--allow-synthetic")
    assert code == 1
    assert "P02  incomplete — disagreements: manual_action (coder_1 yes, coder_2 no)" in out
    assert "complete and in persona: 7 of 8; passes: 4; verdict: PENDING" in out
    set_code(notes / "P02.md", "manual_action", "yes", "no", agreed="yes")
    assert run(notes, "--allow-synthetic")[0] == 0


def test_agreed_value_needs_both_codes(notes: Path) -> None:
    set_code(notes / "P03.md", "names_family", "yes", "", agreed="yes")
    code, out = run(notes, "--allow-synthetic")
    assert code == 1
    assert "P03  incomplete — missing: names_family coder_2" in out


def test_outside_persona_is_not_counted(notes: Path) -> None:
    set_meta(notes / "P01.md", "screen_two_replicas", "no")
    code, out = run(notes, "--allow-synthetic")
    assert code == 1
    assert "P01  outside persona (not counted): screen_two_replicas" in out
    assert "7 of 8; passes: 4; verdict: PENDING" in out


def test_fewer_than_eight_is_pending(notes: Path) -> None:
    for pid in ("P06", "P07", "P08"):
        (notes / f"{pid}.md").unlink()
    code, out = run(notes, "--allow-synthetic")
    assert code == 0
    assert "5 of 8; passes: 5; verdict: PENDING" in out


def test_more_than_eight_is_not_decided(notes: Path) -> None:
    text = (notes / "P01.md").read_text(encoding="utf-8").replace("| id | P01 |", "| id | P09 |")
    (notes / "P09.md").write_text(text, encoding="utf-8")
    code, out = run(notes, "--allow-synthetic")
    assert code == 1
    assert "verdict: NOT DECIDABLE (9 complete; the rule is defined for 8)" in out


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda p: set_code(p, "manual_action", "maybe", "yes"), "manual_action coder_1='maybe'"),
        (lambda p: set_code(p, "names_family", "unclear", "yes"), "names_family coder_1='unclear'"),
        (lambda p: set_code(p, "class_specific", "yes", "yes", "y"), "class_specific agreed='y'"),
        (lambda p: set_meta(p, "id", "P02"), "differs from the file name"),
        (lambda p: set_meta(p, "date", "2026-13-01"), "not YYYY-MM-DD"),
        (lambda p: set_meta(p, "consent_notes", "no"), "consent_notes='no'"),
        (lambda p: set_meta(p, "role_category", ""), "'role_category' is empty"),
        (
            lambda p: p.write_text(p.read_text(encoding="utf-8") + "| extra | 1 | 1 | - |\n"),
            "unknown fields ['extra']",
        ),
        (
            lambda p: p.write_text(p.read_text(encoding="utf-8").replace("## Coding", "## Codes")),
            "section '## Coding' is missing",
        ),
    ],
)
def test_malformed_files_are_errors(notes: Path, mutate: object, message: str) -> None:
    assert callable(mutate)
    mutate(notes / "P01.md")
    code, out = run(notes, "--allow-synthetic")
    assert code == 2
    assert "P01.md  ERROR:" in out and message in out
    assert "verdict: NOT EVALUATED" in out


def test_bad_file_name_is_an_error(notes: Path) -> None:
    shutil.copy(notes / "P01.md", notes / "P1.md")
    code, out = run(notes, "--allow-synthetic")
    assert code == 2
    assert "P1.md  ERROR: file name must be P01.md" in out


def test_template_is_ignored_and_parses_once_filled(tmp_path: Path) -> None:
    shutil.copy(TEMPLATE, tmp_path / "TEMPLATE.md")
    assert run(tmp_path)[1].endswith("0 of 8; passes: 0; verdict: PENDING\n")
    note = tmp_path / "P01.md"
    shutil.copy(TEMPLATE, note)
    with pytest.raises(tally.NoteError, match="interviewer='RL / EL / SV'"):
        tally.parse_note(note)
    for key, value in {
        "id": "P01",
        "date": "2026-12-01",
        "interviewer": "RL",
        "role_category": "sre",
        "company_size_band": "unknown",
        "consent_recording": "no",
        "screen_kubernetes": "yes",
        "screen_envoy_ingress": "yes",
        "screen_two_replicas": "yes",
    }.items():
        set_meta(note, key, value)
    parsed = tally.parse_note(note)
    assert not parsed.synthetic and parsed.in_persona and not parsed.complete
    assert len(parsed.missing) == 12  # every coder cell of the template is empty
