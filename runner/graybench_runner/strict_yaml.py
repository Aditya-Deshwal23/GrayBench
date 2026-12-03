"""Restricted YAML reader shared in meaning with internal/classes/yamltree.go.

One document of mappings, sequences and scalars. Plain scalars are resolved with the YAML 1.2 core
schema (decimal integers only); quoted and block scalars are strings. Anchors, aliases, explicit
tags, duplicate keys, non-string keys, integers with |n| > 2^53 and non-finite numbers are errors.
PyYAML resolves YAML 1.1 (``yes`` is a bool, ``1e3`` is a string), so the tree is built from parser
events, not from PyYAML's resolver. A non-specific ``!`` tag is ignored, as the Go library
(go.yaml.in/yaml/v3) does.
"""

from __future__ import annotations

import math
import re
from typing import Any

import yaml  # type: ignore[import-untyped]

MAX_EXACT_INT = 2**53

_NULL = re.compile(r"(~|null|Null|NULL|)")
_TRUE = re.compile(r"(true|True|TRUE)")
_FALSE = re.compile(r"(false|False|FALSE)")
_INT = re.compile(r"[-+]?[0-9]+")
_FLOAT = re.compile(r"[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?")
_INF = re.compile(r"([-+]?\.(inf|Inf|INF)|\.(nan|NaN|NAN))")


class StrictYAMLError(ValueError):
    """The input is not the restricted YAML the class table uses."""


def resolve_plain(s: str) -> Any:
    """Resolve a plain scalar (YAML 1.2 core schema, decimal integers only)."""
    if _NULL.fullmatch(s):
        return None
    if _TRUE.fullmatch(s):
        return True
    if _FALSE.fullmatch(s):
        return False
    if _INT.fullmatch(s):
        i = int(s, 10)
        if abs(i) > MAX_EXACT_INT:
            raise StrictYAMLError(f"integer {s!r} out of range (|n| ≤ 2^53)")
        return i
    if _FLOAT.fullmatch(s):
        f = float(s)
        if not math.isfinite(f):
            raise StrictYAMLError(f"number {s!r} is not a finite double")
        return f
    if _INF.fullmatch(s):
        raise StrictYAMLError(f"non-finite number {s!r} is not allowed")
    return s


def _where(path: str) -> str:
    return path or "(root)"


def _line(ev: Any) -> int:
    return int(ev.start_mark.line) + 1


def _check_node(ev: Any, path: str) -> None:
    if isinstance(ev, yaml.AliasEvent):
        raise StrictYAMLError(f"{_where(path)}: yaml aliases are not allowed (line {_line(ev)})")
    if ev.anchor is not None:
        raise StrictYAMLError(f"{_where(path)}: yaml anchors are not allowed (line {_line(ev)})")
    if ev.tag is not None and ev.tag != "!":
        raise StrictYAMLError(
            f"{_where(path)}: explicit yaml tags are not allowed (line {_line(ev)})"
        )


class _Builder:
    def __init__(self, events: list[Any]) -> None:
        self.events = events
        self.i = 0

    def next(self) -> Any:
        ev = self.events[self.i]
        self.i += 1
        return ev

    def node(self, path: str) -> Any:
        ev = self.next()
        _check_node(ev, path)
        if isinstance(ev, yaml.ScalarEvent):
            if ev.style is None or ev.style == "":
                try:
                    return resolve_plain(ev.value)
                except StrictYAMLError as e:
                    raise StrictYAMLError(f"{_where(path)}: {e} (line {_line(ev)})") from None
            return ev.value
        if isinstance(ev, yaml.SequenceStartEvent):
            seq: list[Any] = []
            while not isinstance(self.events[self.i], yaml.SequenceEndEvent):
                seq.append(self.node(f"{path}[{len(seq)}]"))
            self.next()
            return seq
        if isinstance(ev, yaml.MappingStartEvent):
            out: dict[str, Any] = {}
            while not isinstance(self.events[self.i], yaml.MappingEndEvent):
                kev = self.events[self.i]
                key = self.node(path)
                if not isinstance(key, str) or not isinstance(kev, yaml.ScalarEvent):
                    raise StrictYAMLError(
                        f"{_where(path)}: mapping keys must be strings (line {_line(kev)})"
                    )
                child = f"{path}.{key}" if path else key
                if key in out:
                    raise StrictYAMLError(f"{child}: duplicate key (line {_line(kev)})")
                out[key] = self.node(child)
            self.next()
            return out
        raise StrictYAMLError(f"{_where(path)}: unsupported yaml node (line {_line(ev)})")


def parse_tree(data: bytes | str) -> Any:
    """Parse one YAML document into None, bool, int, float, str, list and dict values."""
    try:
        events = list(yaml.parse(data, Loader=yaml.SafeLoader))
    except yaml.YAMLError as e:
        raise StrictYAMLError(f"yaml: {e}") from None
    docs = sum(isinstance(ev, yaml.DocumentStartEvent) for ev in events)
    if docs == 0:
        raise StrictYAMLError("yaml: empty document")
    if docs > 1:
        raise StrictYAMLError("yaml: more than one document")
    b = _Builder(events)
    while not isinstance(b.events[b.i], yaml.DocumentStartEvent):
        b.i += 1
    b.i += 1
    return b.node("")
