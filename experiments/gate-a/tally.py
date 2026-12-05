"""Gate A tally: read the coding tables of notes/P*.md and apply the pass rule (P-M3).

Sources: tracker §6 and §4 G-A; project-overview §3; experiments/gate-a/README.md. Gate A passes
when >= 5 of 8 interviewees report a class-specific slowdown on a subset of pods in the last
12 months that needed manual action AND can name the endpoint family and the workaround. One counts
only when all six final codes are ``yes``.

Strict: field names, values and table shapes are checked; nothing is guessed. A field whose coders
differ and that has no ``agreed`` value is listed as a disagreement; an empty cell is listed as
missing. Files marked ``data: SYNTHETIC`` (test fixtures) are refused unless ``--allow-synthetic``.

Usage from the repository root:
``.venv/bin/python experiments/gate-a/tally.py experiments/gate-a/notes``;
inside ``experiments/gate-a``: ``python -m tally notes``. Exit 0: all parsed and resolved;
1: missing fields, disagreements, interviewees outside the persona or more than 8 complete;
2: malformed or refused files. Stdlib only.
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED = 8
THRESHOLD = 5
FILE_RE = re.compile(r"^P\d\d\.md$")
YES, NO, UNCLEAR = "yes", "no", "unclear"
YN = frozenset({YES, NO})
YNU = frozenset({YES, NO, UNCLEAR})
UNSET = frozenset({"", "-"})

CODES: dict[str, frozenset[str]] = {
    "class_specific": YNU,
    "subset_of_pods": YNU,
    "last_12_months": YNU,
    "manual_action": YN,
    "names_family": YN,
    "names_workaround": YN,
}
SCREENS = ("screen_kubernetes", "screen_envoy_ingress", "screen_two_replicas")
META: dict[str, frozenset[str] | None] = {
    "id": None,
    "data": frozenset({"real", "SYNTHETIC"}),
    "date": None,
    "interviewer": frozenset({"RL", "EL", "SV"}),
    "role_category": frozenset({"platform", "sre", "devops", "backend", "other"}),
    "company_size_band": frozenset({"1-49", "50-249", "250-999", "1000+", "unknown"}),
    "consent_notes": frozenset({YES}),
    "consent_recording": YN,
    **{s: YN for s in SCREENS},
}
META_HEADER = ("field", "value")
CODING_HEADER = ("field", "coder_1", "coder_2", "agreed")


class NoteError(ValueError):
    """The notes file is malformed: the tally refuses it instead of guessing."""


@dataclass
class Note:
    pid: str
    synthetic: bool
    meta: dict[str, str]
    final: dict[str, str] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)
    disagreements: list[str] = field(default_factory=list)

    @property
    def in_persona(self) -> bool:
        return all(self.meta[s] == YES for s in SCREENS)

    @property
    def complete(self) -> bool:
        return not self.missing and not self.disagreements

    @property
    def passes(self) -> bool:
        return self.complete and all(self.final[c] == YES for c in CODES)


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def _sections(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            if name in out:
                raise NoteError(f"section '## {name}' appears twice")
            current = out[name] = []
        elif current is not None:
            current.append(line)
    return out


def _table(lines: list[str], header: tuple[str, ...], section: str) -> dict[str, list[str]]:
    rows = [line.strip() for line in lines if line.strip().startswith("|")]
    if len(rows) < 2:
        raise NoteError(f"'## {section}': no table")

    def cells(row: str) -> list[str]:
        if not row.endswith("|"):
            raise NoteError(f"'## {section}': row does not end with '|': {row!r}")
        return [c.strip() for c in row[1:-1].split("|")]

    if tuple(cells(rows[0])) != header:
        raise NoteError(f"'## {section}': header must be {' | '.join(header)}")
    if not all(set(c) <= set("-: ") and c for c in cells(rows[1])):
        raise NoteError(f"'## {section}': second row must be the separator")
    table: dict[str, list[str]] = {}
    for row in rows[2:]:
        values = cells(row)
        if len(values) != len(header):
            raise NoteError(f"'## {section}': row has {len(values)} cells, expected {len(header)}")
        if values[0] in table:
            raise NoteError(f"'## {section}': field {values[0]!r} appears twice")
        table[values[0]] = values[1:]
    return table


def _check_fields(table: dict[str, list[str]], expected: Sequence[str], section: str) -> None:
    unknown = sorted(set(table) - set(expected))
    missing = [f for f in expected if f not in table]
    if unknown or missing:
        raise NoteError(f"'## {section}': unknown fields {unknown}, missing rows {missing}")


def parse_note(path: Path) -> Note:
    """Parse one notes file; raises :class:`NoteError` for anything malformed."""
    if not FILE_RE.match(path.name):
        raise NoteError("file name must be P01.md … P99.md")
    sections = _sections(_strip_comments(path.read_text(encoding="utf-8")))
    for name in ("Metadata", "Coding"):
        if name not in sections:
            raise NoteError(f"section '## {name}' is missing")
    meta_table = _table(sections["Metadata"], META_HEADER, "Metadata")
    _check_fields(meta_table, list(META), "Metadata")
    meta = {k: v[0] for k, v in meta_table.items()}
    for key, allowed in META.items():
        if meta[key] == "":
            raise NoteError(f"metadata {key!r} is empty")
        if allowed is not None and meta[key] not in allowed:
            raise NoteError(f"metadata {key}={meta[key]!r} not in {sorted(allowed)}")
    if meta["id"] != path.stem:
        raise NoteError(f"metadata id {meta['id']!r} differs from the file name {path.name!r}")
    try:
        datetime.date.fromisoformat(meta["date"])
    except ValueError as exc:
        raise NoteError(f"metadata date {meta['date']!r} is not YYYY-MM-DD") from exc

    coding = _table(sections["Coding"], CODING_HEADER, "Coding")
    _check_fields(coding, list(CODES), "Coding")
    note = Note(meta["id"], meta["data"] == "SYNTHETIC", meta)
    for code, allowed in CODES.items():
        c1, c2, agreed = coding[code]
        for who, value in (("coder_1", c1), ("coder_2", c2)):
            if value and value not in allowed:
                raise NoteError(f"{code} {who}={value!r} not in {sorted(allowed)}")
        if agreed not in UNSET and agreed not in allowed:
            raise NoteError(f"{code} agreed={agreed!r} not in {sorted(allowed)} or '-'")
        if not c1 or not c2:  # both independent codes are required, even with an agreed value
            note.missing.extend(
                f"{code} {w}" for w, v in (("coder_1", c1), ("coder_2", c2)) if not v
            )
        elif agreed not in UNSET:
            note.final[code] = agreed
        elif c1 != c2:
            note.disagreements.append(f"{code} (coder_1 {c1}, coder_2 {c2})")
        else:
            note.final[code] = c1
    return note


@dataclass
class Tally:
    notes: list[Note]
    errors: dict[str, str]

    @property
    def counted(self) -> list[Note]:
        return [n for n in self.notes if n.in_persona and n.complete]

    @property
    def passes(self) -> int:
        return sum(n.passes for n in self.counted)

    @property
    def verdict(self) -> str:
        if self.errors:
            return "NOT EVALUATED (malformed or refused files)"
        if len(self.counted) > REQUIRED:
            return (
                f"NOT DECIDABLE ({len(self.counted)} complete; the rule is defined for {REQUIRED})"
            )
        if len(self.counted) < REQUIRED or any(not n.complete for n in self.notes):
            return "PENDING"
        return "PASS" if self.passes >= THRESHOLD else "FAIL"

    @property
    def exit_code(self) -> int:
        if self.errors:
            return 2
        flagged = any(not (n.complete and n.in_persona) for n in self.notes)
        return 1 if flagged or len(self.counted) > REQUIRED else 0


def tally(notes_dir: Path, allow_synthetic: bool = False) -> Tally:
    notes: list[Note] = []
    errors: dict[str, str] = {}
    for path in sorted(notes_dir.glob("P*.md")):
        try:
            note = parse_note(path)
        except NoteError as exc:
            errors[path.name] = str(exc)
            continue
        if note.synthetic and not allow_synthetic:
            errors[path.name] = "marked SYNTHETIC (test fixture); refused without --allow-synthetic"
            continue
        notes.append(note)
    return Tally(notes, errors)


def report(result: Tally, notes_dir: Path) -> str:
    lines = [f"Gate A tally — {notes_dir}"]
    if any(n.synthetic for n in result.notes):
        lines.append("SYNTHETIC input (test fixtures) — not interview data")
    lines.append(f"rule: >= {THRESHOLD} of {REQUIRED} with every code yes: " + ", ".join(CODES))
    for note in result.notes:
        if not note.in_persona:
            status = "outside persona (not counted): " + ", ".join(
                s for s in SCREENS if note.meta[s] != YES
            )
        elif not note.complete:
            parts = []
            if note.disagreements:
                parts.append("disagreements: " + "; ".join(note.disagreements))
            if note.missing:
                parts.append("missing: " + ", ".join(note.missing))
            status = "incomplete — " + " | ".join(parts)
        elif note.passes:
            status = "pass"
        else:
            status = "no — " + ", ".join(f"{c}={v}" for c, v in note.final.items() if v != YES)
        lines.append(f"{note.pid}  {status}")
    for name, message in sorted(result.errors.items()):
        lines.append(f"{name}  ERROR: {message}")
    lines.append(
        f"complete and in persona: {len(result.counted)} of {REQUIRED}; passes: {result.passes}; "
        f"verdict: {result.verdict}"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gate A tally (tracker §6 pass rule).")
    parser.add_argument("notes_dir", type=Path, help="folder with P01.md … P08.md")
    parser.add_argument(
        "--allow-synthetic", action="store_true", help="accept SYNTHETIC fixtures (tests only)"
    )
    args = parser.parse_args(argv)
    if not args.notes_dir.is_dir():
        parser.error(f"{args.notes_dir} is not a folder")
    result = tally(args.notes_dir, args.allow_synthetic)
    print(report(result, args.notes_dir))
    return result.exit_code


if __name__ == "__main__":
    sys.exit(main())
