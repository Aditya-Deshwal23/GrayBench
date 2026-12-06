"""Shared read-only repository context: settings, the file store and cached parsed records."""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from console.api.core import FileSnapshot, FileStore, Settings, api_time, file_source, wall_now
from console.api.models import Evidence, Source, TimeStamp
from console.api.records import (
    DOC16,
    PREREG5,
    REPORT,
    SEED_REGISTRY,
    TRACKER,
    CatalogRow,
    DecisionRow,
    DeviationRecord,
    FlagRecord,
    HypothesisRecord,
    NoteRecord,
    SeedRecord,
    Tracker,
    parse_doc16_decisions,
    parse_doc16_deviations,
    parse_prereg5_flags,
    parse_prereg5_hypotheses,
    parse_report_catalog,
    parse_seed_registry,
    parse_tracker,
)


def _finite(value: object) -> object:
    """JSON-compatible copy: NaN and ±inf (stored by some frozen result files) become None."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): _finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_finite(v) for v in value]
    return value


class SourceLog:
    """Collects the sources[] of one response, once per path."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], Source] = {}

    def add(self, source: Source) -> None:
        self._items.setdefault((source.kind, source.path), source)

    def file(self, snap: FileSnapshot, evidence: Evidence | None, note: str | None = None) -> None:
        self.add(file_source(snap, evidence, note))

    def list(self) -> list[Source]:
        return list(self._items.values())


@dataclass
class Repo:
    settings: Settings
    clock: Callable[[], datetime] = wall_now
    files: FileStore = field(init=False)

    def __post_init__(self) -> None:
        self.files = FileStore(self.settings.root, self.clock)

    def now(self) -> TimeStamp:
        return api_time(self.clock())

    # -- generic readers ----------------------------------------------------------------------

    def text(self, rel: str) -> tuple[str, FileSnapshot] | None:
        snap = self.files.snapshot(rel)
        if snap is None:
            return None
        try:
            return snap.text(), snap
        except UnicodeDecodeError:
            return None

    def json(self, rel: str) -> tuple[object, FileSnapshot] | None:
        """Parsed JSON (NaN/inf → None), cached on (mtime, size); None if missing or invalid."""

        def parse(snap: FileSnapshot) -> object:
            try:
                return _finite(json.loads(snap.data.decode("utf-8")))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return _INVALID

        value = self.files.parsed(rel, "json", parse)
        snap = self.files.snapshot(rel)
        if value is None or value is _INVALID or snap is None:
            return None
        return value, snap

    # -- cached records --------------------------------------------------------------------------

    def tracker(self) -> tuple[Tracker, FileSnapshot] | None:
        value = self.files.parsed(TRACKER, "tracker", lambda s: parse_tracker(s.text()))
        snap = self.files.snapshot(TRACKER)
        return None if value is None or snap is None else (value, snap)

    def doc16(self) -> tuple[list[DecisionRow], list[DeviationRecord], FileSnapshot] | None:
        value = self.files.parsed(
            DOC16,
            "doc16",
            lambda s: (parse_doc16_decisions(s.text()), parse_doc16_deviations(s.text())),
        )
        snap = self.files.snapshot(DOC16)
        return None if value is None or snap is None else (value[0], value[1], snap)

    def registry(self) -> tuple[list[SeedRecord], list[NoteRecord], FileSnapshot] | None:
        value = self.files.parsed(
            SEED_REGISTRY, "registry", lambda s: parse_seed_registry(s.text())
        )
        snap = self.files.snapshot(SEED_REGISTRY)
        return None if value is None or snap is None else (value[0], value[1], snap)

    def catalog(self) -> tuple[list[CatalogRow], int | None, FileSnapshot] | None:
        value = self.files.parsed(REPORT, "catalog", lambda s: parse_report_catalog(s.text()))
        snap = self.files.snapshot(REPORT)
        return None if value is None or snap is None else (value[0], value[1], snap)

    def prereg5(self) -> tuple[list[HypothesisRecord], list[FlagRecord], FileSnapshot] | None:
        value = self.files.parsed(
            PREREG5,
            "prereg5",
            lambda s: (parse_prereg5_hypotheses(s.text()), parse_prereg5_flags(s.text())),
        )
        snap = self.files.snapshot(PREREG5)
        return None if value is None or snap is None else (value[0], value[1], snap)


_INVALID = object()
