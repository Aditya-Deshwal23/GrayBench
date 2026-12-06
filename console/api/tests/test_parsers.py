"""Pure helpers: Markdown tables and sections, record parsers, milestone logic, redaction."""

from __future__ import annotations

from pathlib import Path

from console.api.core import FAULTD_MARK, LOCAL_PATH_MARK, redact
from console.api.experiments import ranges, verdict
from console.api.mdparse import sections, split_cells, tables
from console.api.milestones import parse_depends
from console.api.records import evidence_levels, parse_prereg5_flags, task_key


def test_split_cells_unescapes_pipes_and_keeps_text() -> None:
    assert split_cells(r"| AT-U01 | \|Δ\| ≤ 1e-9 | `x` |") == ["AT-U01", "|Δ| ≤ 1e-9", "`x`"]
    assert split_cells("not a row") is None
    assert split_cells("| a | b |") == ["a", "b"]


def test_tables_skip_fenced_code_and_track_headings() -> None:
    text = "\n".join(
        [
            "# Title",
            "```",
            "| x | y |",
            "|---|---|",
            "| 1 | 2 |",
            "```",
            "## Data",
            "",
            "| ID | Value |",
            "|---|---|",
            "| A | 1 |",
            "| B | 2 |",
            "",
            "text",
        ]
    )
    found = tables(text)
    assert len(found) == 1
    assert found[0].heading == "Data" and found[0].header == ("ID", "Value")
    assert [(r.line, r.cells) for r in found[0].rows] == [(11, ("A", "1")), (12, ("B", "2"))]


def test_sections_have_line_ranges() -> None:
    text = "# A\nbody a\n\n## B\nbody b\n"
    found = sections(text)
    assert [(s.level, s.title, s.line, s.line_end) for s in found] == [
        (1, "A", 1, 2),
        (2, "B", 4, 5),
    ]


def test_task_key_and_evidence_levels() -> None:
    assert task_key("M0.1 (P01: Go toolchain)") == "M0.1"
    assert task_key("M1.7 (Mac)") == "M1.7"
    assert task_key("M2.3a") == "M2.3a"
    assert task_key("**M3**") == "M3"
    assert task_key("**Gate G-P (month 12)**") == "G-P"
    assert task_key("note") is None
    assert evidence_levels("`UNIT` + `K8S-dev`: x; `UNIT`") == ["UNIT", "K8S-dev"]
    assert evidence_levels("SIMULATED PRODUCTION") == []


def test_parse_depends_ranges_wildcards_and_groups() -> None:
    known = ["M1.1", "M1.2", "M1.3", "M6.1", "M6.2", "M6.3", "M6.4", "M8.1", "M8.2", "M9"]
    assert parse_depends("M6.1–M6.4", known) == ["M6.1", "M6.2", "M6.3", "M6.4"]
    assert parse_depends("M1.*, M6.2", known) == ["M1.1", "M1.2", "M1.3", "M6.2"]
    assert parse_depends("M8, M9", known) == ["M8.1", "M8.2", "M9"]
    assert parse_depends("—", known) == []
    assert parse_depends("all", known) == ["all"]


def test_ranges_and_verdict() -> None:
    assert ranges([3, 1, 2, 7, 9, 8]) == ["1–3", "7–9"]
    assert ranges([5]) == ["5"]
    assert ranges([]) == []
    assert verdict(-5.0, -1.0) == "better (interval below 0)"
    assert verdict(1.0, 3.0) == "worse (interval above 0)"
    assert verdict(-1.0, 2.0) == "no detectable difference"


def test_redact_local_paths_and_faultd_admin() -> None:
    root = Path("/Users/someone/GrayBench")
    text = (
        "kubectl at /Users/someone/GrayBench/.tools/bin/kubectl; spec /var/folders/ab/T/x.json; "
        "admin 127.0.0.1:9091/v1/faults/F-CPU and GET /v1/run, "
        "token /var/run/graybench/faultd-token; "
        "keep /v1/runs/x and https://example.org/home/page"
    )
    out = redact(text, root)
    assert "/Users/" not in out and "/var/folders" not in out
    assert "./.tools/bin/kubectl" in out and LOCAL_PATH_MARK in out
    assert "9091" not in out and "/v1/faults" not in out and "faultd-token" not in out
    assert out.count(FAULTD_MARK) >= 3
    assert "/v1/runs/x" in out and "https://example.org/home/page" in out


def test_prereg5_flags_include_k1_k2_on_one_line() -> None:
    text = "\n".join(
        [
            "## 7. Decision rules (fixed now)",
            "",
            "D1: first rule.",
            "K1: one.  K2: two",
            "    continued.  R2 (screen, reported): last.",
        ]
    )
    flags = parse_prereg5_flags(text)
    assert [(f.id, f.line) for f in flags] == [("D1", 3), ("K1", 4), ("K2", 4), ("R2", 5)]
    assert flags[2].text == "K2: two continued."
