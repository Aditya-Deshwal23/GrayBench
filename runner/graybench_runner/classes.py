"""Class table loader (deploy/classes.yaml), the Python twin of internal/classes (Go).

``load`` reads and validates a classes.yaml file (restricted YAML, then deploy/classes.schema.json
via jsonschema, then the rules JSON Schema cannot express); ``classify`` maps (method, path) to a
class; ``table_hash`` is the SHA-256 of the RFC 8785 canonical JSON of the parsed table. Both
loaders are checked on the same fixtures (internal/classes/testdata) and against each other
(runner/tests/test_classes_xlang.py). Decision D-034.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

import jsonschema  # type: ignore[import-untyped]

from graybench_runner.jcs import canonical_json
from graybench_runner.strict_yaml import parse_tree

SCHEMA_VERSION = 1
MIX_TOLERANCE = 1e-9
DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "deploy" / "classes.schema.json"

# JSON Schema patterns are searched with Python's re, where "$" also matches before a final
# newline; the same patterns are re-checked here with fullmatch so both languages accept exactly
# the same strings.
_NAME = re.compile(r"[a-z][a-z0-9_]*")
_PATH = re.compile(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/-]*")
_QUERY = re.compile(r"[A-Za-z0-9._~!$&'()*+,;=:@%/?-]*")


class ClassTableError(ValueError):
    """The class table is invalid; the message names the field."""


@dataclass(frozen=True)
class Size:
    dist: str
    mu: float
    sigma: float
    min: float
    max: float


@dataclass(frozen=True)
class Probe:
    method: str
    path: str
    query: str


@dataclass(frozen=True)
class RequestClass:
    name: str
    method: str
    path: str
    slo_ms: int
    route_timeout_ms: int
    idempotent: bool
    resource: str
    mix: float
    size: Size
    size_exponent: float
    params: Mapping[str, int | float]
    probe: Probe


@dataclass(frozen=True)
class ClassTable:
    classes: tuple[RequestClass, ...]
    canonical: bytes
    hash: str

    routes: Mapping[tuple[str, str], str] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "routes", {(c.method, c.path): c.name for c in self.classes})

    def classify(self, method: str, path: str) -> str | None:
        """Class of a request from method and path only; query ignored. None = unknown route."""
        return self.routes.get((method, path.split("?", 1)[0]))


@cache
def _validator(schema_path: Path) -> Any:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema)


def _field(path: Any) -> str:
    out = ""
    for p in path:
        out += f"[{p}]" if isinstance(p, int) else (f".{p}" if out else str(p))
    return out or "(root)"


def _schema_errors(tree: Any, schema_path: Path) -> None:
    errors = sorted(
        _validator(schema_path).iter_errors(tree),
        key=lambda e: (_field(e.absolute_path), e.message),
    )
    if errors:
        e = errors[0]
        more = f" (+{len(errors) - 1} more)" if len(errors) > 1 else ""
        raise ClassTableError(f"{_field(e.absolute_path)}: {e.message}{more}")


def _build(tree: dict[str, Any]) -> tuple[RequestClass, ...]:
    out: list[RequestClass] = []
    names: dict[str, int] = {}
    routes: dict[tuple[str, str], int] = {}
    total = 0.0
    for i, c in enumerate(tree["classes"]):
        at = f"classes[{i}]"
        for key, rx in (("name", _NAME), ("path", _PATH)):
            if not rx.fullmatch(c[key]):
                raise ClassTableError(f"{at}.{key}: {c[key]!r} does not match {rx.pattern}")
        for key, rx in (("path", _PATH), ("query", _QUERY)):
            if not rx.fullmatch(c["probe"][key]):
                raise ClassTableError(f"{at}.probe.{key}: {c['probe'][key]!r} does not match")
        if c["name"] in names:
            raise ClassTableError(
                f"{at}.name: duplicate class name {c['name']!r} (also classes[{names[c['name']]}])"
            )
        names[c["name"]] = i
        route = (c["method"], c["path"])
        if route in routes:
            raise ClassTableError(
                f"{at}.path: duplicate route {route[0]} {route[1]} (also classes[{routes[route]}])"
            )
        routes[route] = i
        slo_ms, timeout_ms = int(c["slo_ms"]), int(c["route_timeout_ms"])
        if timeout_ms != 3 * slo_ms:
            raise ClassTableError(
                f"{at}.route_timeout_ms: must equal 3 × slo_ms = {3 * slo_ms}, got {timeout_ms}"
            )
        s = c["size"]
        size = Size(
            "lognormal", float(s["mu"]), float(s["sigma"]), float(s["min"]), float(s["max"])
        )
        if size.min >= size.max:
            raise ClassTableError(f"{at}.size: min must be < max")
        p = c["probe"]
        if p["method"] != c["method"] or p["path"] != c["path"]:
            raise ClassTableError(
                f"{at}.probe: method and path must equal the class's ({c['method']} {c['path']})"
            )
        params: dict[str, int | float] = {
            k: (float(v) if k == "zipf_s" else int(v)) for k, v in c["params"].items()
        }
        total += float(c["mix"])
        out.append(
            RequestClass(
                name=c["name"],
                method=c["method"],
                path=c["path"],
                slo_ms=slo_ms,
                route_timeout_ms=timeout_ms,
                idempotent=c["idempotent"],
                resource=c["resource"],
                mix=float(c["mix"]),
                size=size,
                size_exponent=float(c["size_exponent"]),
                params=params,
                probe=Probe(p["method"], p["path"], p["query"]),
            )
        )
    if math.fabs(total - 1.0) > MIX_TOLERANCE:
        raise ClassTableError(f"classes[*].mix: must sum to 1 ± 1e-9, got {total!r}")
    return tuple(out)


def parse(data: bytes | str, schema_path: Path = DEFAULT_SCHEMA_PATH) -> ClassTable:
    """Validate classes.yaml content and return the table (pure; reads the schema file once)."""
    try:
        tree = parse_tree(data)
    except ValueError as e:
        raise ClassTableError(str(e)) from None
    _schema_errors(tree, schema_path)
    classes = _build(tree)
    canonical = canonical_json(tree)
    return ClassTable(classes, canonical, hashlib.sha256(canonical).hexdigest())


def load(path: str | Path, schema_path: Path = DEFAULT_SCHEMA_PATH) -> ClassTable:
    """Read and validate a classes.yaml file."""
    p = Path(path)
    try:
        return parse(p.read_bytes(), schema_path)
    except ClassTableError as e:
        raise ClassTableError(f"{p}: {e}") from None


def classify(table: ClassTable, method: str, path: str) -> str | None:
    """Class of (method, path): exact, case-sensitive, query ignored, no headers. None = unknown."""
    return table.classify(method, path)


def table_hash(table: ClassTable) -> str:
    """Lowercase hex SHA-256 of the RFC 8785 canonical JSON of the parsed table."""
    return table.hash
