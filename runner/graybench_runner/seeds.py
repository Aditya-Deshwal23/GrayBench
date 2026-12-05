"""Seed registry parsing and confirmed block allocation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_REGISTRY = ROOT / "experiments" / "SEED_REGISTRY.md"
FIRST_ALLOCATABLE = 91000
BLOCK_SIZE = 100


class SeedRegistryError(ValueError):
    """The seed registry is malformed or an allocation is not authorized."""


@dataclass(frozen=True)
class SeedBlock:
    start: int
    end: int

    def contains(self, seed: int) -> bool:
        return self.start <= seed <= self.end

    def overlaps(self, other: SeedBlock) -> bool:
        return self.start <= other.end and other.start <= self.end

    def __str__(self) -> str:
        return f"{self.start}–{self.end}" if self.start != self.end else str(self.start)


def _cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return None
    return [cell.strip() for cell in stripped[1:-1].split("|")]


def _endpoint(value: str, where: str) -> int:
    if not value.isascii() or not value.isdigit():
        raise SeedRegistryError(f"{where}: expected a non-negative decimal seed, got {value!r}")
    return int(value)


def _parse_range_cell(value: str, where: str) -> tuple[SeedBlock, ...]:
    if not value.strip():
        raise SeedRegistryError(f"{where}: empty range cell")
    blocks: list[SeedBlock] = []
    for raw_part in value.split("/"):
        for raw_range in raw_part.split(","):
            part = raw_range.strip()
            if part.endswith("+"):
                _endpoint(part[:-1].strip(), where)
                continue
            separators = [separator for separator in ("–", "—", "-") if separator in part]
            if len(separators) > 1:
                raise SeedRegistryError(f"{where}: malformed range {part!r}")
            if separators:
                left, right = part.split(separators[0], 1)
                start = _endpoint(left.strip(), where)
                end = _endpoint(right.strip(), where)
            else:
                start = end = _endpoint(part, where)
            if start > end:
                raise SeedRegistryError(f"{where}: range starts after it ends: {part!r}")
            blocks.append(SeedBlock(start, end))
    return tuple(blocks)


def parse_registry(text: str) -> tuple[SeedBlock, ...]:
    """Parse seed ranges only from the registry's Markdown tables."""
    blocks: list[SeedBlock] = []
    in_range_table = False
    range_column = -1
    for line_number, line in enumerate(text.splitlines(), start=1):
        cells = _cells(line)
        if cells is None:
            in_range_table = False
            continue
        if cells and cells[0] == "Range":
            range_column = cells.index("Range")
            in_range_table = True
            continue
        if not in_range_table:
            continue
        if all(cell and set(cell) <= {"-", ":"} for cell in cells):
            continue
        if range_column >= len(cells):
            raise SeedRegistryError(f"line {line_number}: missing Range column")
        blocks.extend(_parse_range_cell(cells[range_column], f"line {line_number} Range"))
    if not blocks:
        raise SeedRegistryError("no seed-range table found")
    return tuple(blocks)


def load_registry(path: str | Path = DEFAULT_REGISTRY) -> tuple[SeedBlock, ...]:
    registry_path = Path(path)
    try:
        text = registry_path.read_text(encoding="utf-8")
    except OSError as error:
        raise SeedRegistryError(f"{registry_path}: {error}") from None
    try:
        return parse_registry(text)
    except SeedRegistryError as error:
        raise SeedRegistryError(f"{registry_path}: {error}") from None


def is_registered(seed: int, path: str | Path = DEFAULT_REGISTRY) -> bool:
    return any(block.contains(seed) for block in load_registry(path))


def check(path: str | Path = DEFAULT_REGISTRY) -> tuple[SeedBlock, ...]:
    """Load and validate the registry, returning every registered range."""
    return load_registry(path)


def allocate(
    use: str,
    source: str,
    *,
    confirm: bool = False,
    path: str | Path = DEFAULT_REGISTRY,
    registered_on: str | None = None,
) -> SeedBlock:
    """Append the next free 100-seed block; mutation requires explicit confirmation."""
    if not confirm:
        raise SeedRegistryError("allocation changes the registry; pass --confirm to authorize it")
    for label, value in (("use", use), ("source", source)):
        if not value.strip() or any(char in value for char in "\r\n|"):
            raise SeedRegistryError(f"{label}: expected non-empty single-line text without '|'")

    registry_path = Path(path)
    blocks = load_registry(registry_path)
    start = FIRST_ALLOCATABLE
    while any(block.overlaps(SeedBlock(start, start + BLOCK_SIZE - 1)) for block in blocks):
        start += BLOCK_SIZE
    allocated = SeedBlock(start, start + BLOCK_SIZE - 1)
    registered_date = registered_on or date.today().isoformat()
    if not registered_date:
        raise SeedRegistryError("registered_on: expected a date")

    suffix = "" if registry_path.read_text(encoding="utf-8").endswith("\n") else "\n"
    addition = (
        f"{suffix}\nRegistration ({registered_date}, graybench seeds allocate, "
        "before first use):\n\n"
        "| Range | Use | Source | Registered |\n"
        "|---|---|---|---|\n"
        f"| {allocated} | {use} | {source} | {registered_date} |\n"
    )
    try:
        with registry_path.open("a", encoding="utf-8") as registry:
            registry.write(addition)
    except OSError as error:
        raise SeedRegistryError(f"{registry_path}: could not append allocation: {error}") from None
    return allocated
