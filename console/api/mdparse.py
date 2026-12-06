"""Pure Markdown helpers: pipe tables and ATX sections with 1-based line numbers.

No I/O. Cells keep their text as rendered: surrounding spaces are stripped and an escaped pipe
(``\\|``) becomes ``|``; everything else is kept verbatim (bold, code spans, links).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True)
class Row:
    line: int
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Table:
    header: tuple[str, ...]
    header_line: int
    rows: tuple[Row, ...]
    heading: str | None
    heading_line: int | None


@dataclass(frozen=True)
class Section:
    level: int
    title: str
    line: int
    line_end: int
    body: str


def split_cells(line: str) -> list[str] | None:
    """Cells of one pipe-table line, or None when the line is not a table row."""
    s = line.strip()
    if len(s) < 2 or not (s.startswith("|") and s.endswith("|")):
        return None
    inner = s[1:-1]
    cells: list[str] = []
    current: list[str] = []
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner) and inner[i + 1] == "|":
            current.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
        i += 1
    cells.append("".join(current).strip())
    return cells


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(c and set(c) <= set("-: ") and "-" in c for c in cells)


def strip_emphasis(text: str) -> str:
    return text.replace("**", "").strip()


def tables(text: str) -> list[Table]:
    """Every pipe table outside fenced code, with the nearest preceding heading."""
    lines = text.splitlines()
    out: list[Table] = []
    heading: str | None = None
    heading_line: int | None = None
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        match = _HEADING.match(line)
        if match:
            heading, heading_line = match.group(2), i + 1
            i += 1
            continue
        header = split_cells(line)
        separator = split_cells(lines[i + 1]) if i + 1 < len(lines) else None
        if header is not None and separator is not None and _is_separator(separator):
            rows: list[Row] = []
            j = i + 2
            while j < len(lines):
                cells = split_cells(lines[j])
                if cells is None:
                    break
                rows.append(Row(j + 1, tuple(cells)))
                j += 1
            out.append(Table(tuple(header), i + 1, tuple(rows), heading, heading_line))
            i = j
            continue
        i += 1
    return out


def sections(text: str, max_level: int = 6) -> list[Section]:
    """ATX sections (outside fenced code) up to ``max_level``; a body ends at the next heading."""
    lines = text.splitlines()
    marks: list[tuple[int, int, str]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(line)
        if match and len(match.group(1)) <= max_level:
            marks.append((index, len(match.group(1)), match.group(2)))
    out: list[Section] = []
    for position, (index, level, title) in enumerate(marks):
        end = marks[position + 1][0] if position + 1 < len(marks) else len(lines)
        body_lines = lines[index + 1 : end]
        while body_lines and not body_lines[-1].strip():
            body_lines.pop()
        out.append(
            Section(level, title, index + 1, index + len(body_lines) + 1, "\n".join(body_lines))
        )
    return out


def find_table(all_tables: list[Table], heading_prefix: str, first_header: str) -> Table | None:
    """The first table under a heading that starts with ``heading_prefix`` and whose first
    header cell is ``first_header``."""
    for table in all_tables:
        if (
            table.heading is not None
            and table.heading.startswith(heading_prefix)
            and table.header
            and table.header[0] == first_header
        ):
            return table
    return None
