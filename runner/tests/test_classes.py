"""Class table loader (graybench_runner.classes): fixtures shared with internal/classes (Go), one
test per rule.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from graybench_runner import classes
from graybench_runner.jcs import canonical_json, format_number
from graybench_runner.strict_yaml import parse_tree
from hypothesis import given
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[2]
TESTDATA = ROOT / "internal" / "classes" / "testdata"
DEPLOY = ROOT / "deploy" / "classes.yaml"


def golden() -> str:
    return (TESTDATA / "hash_golden.txt").read_text(encoding="utf-8").strip()


def read_pairs() -> list[tuple[str, str, str]]:
    out = []
    for line in (TESTDATA / "classify_pairs.tsv").read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        m, p, e = line.split("\t")
        out.append((m, p, e))
    return out


def read_jcs() -> tuple[list[tuple[str, str]], dict[str, str]]:
    cases = [(c["name"], c["yaml"]) for c in parse_tree((TESTDATA / "jcs_cases.yaml").read_bytes())]
    want = {}
    for line in (TESTDATA / "jcs_expected.tsv").read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#"):
            continue
        name, canon = line.split("\t", 1)
        want[name] = canon
    assert len(want) == len(cases)
    return cases, want


def canonical_case(src: str) -> str:
    try:
        return canonical_json(parse_tree(src)).decode("utf-8")
    except ValueError:
        return "ERROR"


def test_valid_fixture_and_deploy_table_share_the_golden_hash() -> None:
    v = classes.load(TESTDATA / "valid.yaml")
    d = classes.load(DEPLOY)
    assert classes.table_hash(v) == classes.table_hash(d) == golden()
    assert v.classes == d.classes
    again = classes.parse(DEPLOY.read_bytes())
    assert again.hash == d.hash and again.canonical == d.canonical
    assert not any(ch in d.canonical.decode() for ch in " \n\t")


def test_deploy_values() -> None:
    """architecture §4 and D-027 values; probe templates per D-034."""
    t = classes.load(DEPLOY)
    size = classes.Size("lognormal", 0.0, 0.5, 0.05, 20.0)
    got = {c.name: c for c in t.classes}
    assert [c.name for c in t.classes] == ["read", "list", "search", "export"]
    expect = {
        "read": (
            100,
            300,
            "cache",
            0.38,
            0.0,
            {"keys": 10000, "zipf_s": 1.0, "lru_capacity": 2000},
            "size=1&key=0",
        ),
        "list": (250, 750, "db_pool", 0.38, 0.5, {"pool_size": 8}, "size=1"),
        "search": (400, 1200, "cpu", 0.22, 0.3, {}, "size=1"),
        "export": (1500, 4500, "dependency", 0.02, 0.7, {}, "size=1"),
    }
    for name, (slo, timeout, res, mix, expo, params, query) in expect.items():
        c = got[name]
        assert (c.method, c.path, c.idempotent) == ("GET", f"/api/{name}", True)
        assert (c.slo_ms, c.route_timeout_ms, c.resource, c.mix, c.size_exponent) == (
            slo,
            timeout,
            res,
            mix,
            expo,
        )
        assert c.size == size and dict(c.params) == params
        assert c.probe == classes.Probe("GET", f"/api/{name}", query)


INVALID = {
    "invalid_duplicate_path.yaml": "classes[1].path: duplicate route GET /api/read",
    "invalid_missing_slo.yaml": "classes[2]: 'slo_ms' is a required property",
    "invalid_unknown_key.yaml": "classes[3]: Additional properties are not allowed ('colour'",
    "invalid_bad_version.yaml": "schema_version: 1 was expected",
    "invalid_timeout_mismatch.yaml": (
        "classes[1].route_timeout_ms: must equal 3 × slo_ms = 750, got 700"
    ),
    "invalid_mix_sum.yaml": "classes[*].mix: must sum to 1",
    "invalid_probe_mismatch.yaml": "classes[1].probe: method and path must equal",
    "invalid_duplicate_key.yaml": "classes[0].slo_ms: duplicate key",
    "invalid_params_resource.yaml": (
        "classes[2].params: Additional properties are not allowed ('pool_size'"
    ),
    "invalid_method_case.yaml": "classes[0].method: 'get' is not one of",
    "invalid_anchor.yaml": "classes[1].size: yaml anchors are not allowed",
}


def test_invalid_fixture_set_is_complete() -> None:
    assert sorted(p.name for p in TESTDATA.glob("invalid_*.yaml")) == sorted(INVALID)


@pytest.mark.parametrize("name", sorted(INVALID))
def test_invalid_fixture_rejected(name: str) -> None:
    with pytest.raises(classes.ClassTableError) as e:
        classes.load(TESTDATA / name)
    assert INVALID[name] in str(e.value)


# Same mutations as ruleCases in internal/classes/classes_test.go.
EXPORT_SIZE = (
    "    size_exponent: 0.7\n"
    "    size: {max: 20.0, min: 0.05, sigma: 0.5, mu: 0.0, dist: lognormal}\n"
)
RULES = [
    ("name_pattern", "- name: read\n", "- name: Read\n", "classes[0].name"),
    ("duplicate_name", "- name: list\n", "- name: read\n", "classes[1].name"),
    (
        "method_enum",
        "    method: GET\n    route_timeout_ms: 1200",
        "    method: FETCH\n    route_timeout_ms: 1200",
        "classes[2].method",
    ),
    (
        "path_pattern",
        "    path: /api/export\n    method",
        "    path: api/export\n    method",
        "classes[3].path",
    ),
    (
        "path_query_in_route",
        "    path: /api/export\n    method",
        "    path: /api/export?x=1\n    method",
        "classes[3].path",
    ),
    ("slo_positive", "    slo_ms: 250\n", "    slo_ms: 0\n", "classes[1].slo_ms"),
    ("slo_integer", "    slo_ms: 250\n", "    slo_ms: 250.5\n", "classes[1].slo_ms"),
    ("slo_type", "    slo_ms: 250\n", '    slo_ms: "250"\n', "classes[1].slo_ms"),
    (
        "timeout_rule",
        "    route_timeout_ms: 4500\n",
        "    route_timeout_ms: 4501\n",
        "classes[3].route_timeout_ms",
    ),
    (
        "idempotent_bool",
        "    idempotent: true\n    mix: 0.22",
        "    idempotent: yes\n    mix: 0.22",
        "classes[2].idempotent",
    ),
    ("resource_enum", "    resource: cpu\n", "    resource: gpu\n", "classes[2].resource"),
    ("mix_positive", "    mix: 0.02\n", "    mix: 0\n", "classes[3].mix"),
    ("mix_max", "    mix: 0.22\n", "    mix: 1.5\n", "classes[2].mix"),
    ("mix_sum", "    mix: 0.22\n", "    mix: 0.2200001\n", "mix"),
    (
        "size_dist",
        "dist: lognormal}\n    params:\n      pool_size",
        "dist: normal}\n    params:\n      pool_size",
        "classes[1].size.dist",
    ),
    ("size_sigma", "      sigma: 0.50\n", "      sigma: 0\n", "classes[0].size.sigma"),
    ("size_min_max", "      max: 20\n", "      max: 0.01\n", "classes[0].size"),
    (
        "size_unknown",
        "      dist: lognormal\n",
        "      dist: lognormal\n      shape: 2\n",
        "classes[0].size",
    ),
    (
        "size_exponent_min",
        "    size_exponent: 0.7\n",
        "    size_exponent: -0.1\n",
        "classes[3].size_exponent",
    ),
    ("params_cache_missing", "      keys: 10000\n", "", "classes[0].params"),
    ("params_cache_zipf", "      zipf_s: 1\n", "      zipf_s: 0\n", "classes[0].params.zipf_s"),
    (
        "params_pool_size",
        "      pool_size: 8\n",
        "      pool_size: 0\n",
        "classes[1].params.pool_size",
    ),
    (
        "params_dependency_extra",
        EXPORT_SIZE + "    params: {}\n",
        EXPORT_SIZE + "    params: {delay_ms: 5}\n",
        "classes[3].params",
    ),
    (
        "probe_missing_query",
        '{query: "size=1", path: /api/export, method: GET}',
        "{path: /api/export, method: GET}",
        "classes[3].probe",
    ),
    (
        "probe_method",
        '{query: "size=1", path: /api/export, method: GET}',
        '{query: "size=1", path: /api/export, method: HEAD}',
        "classes[3].probe",
    ),
    (
        "probe_query_pattern",
        '{query: "size=1", path: /api/export, method: GET}',
        '{query: "size=1#x", path: /api/export, method: GET}',
        "classes[3].probe.query",
    ),
    ("root_unknown", "schema_version: 1\n", "schema_version: 1\nversion: 1\n", "version"),
    ("version_missing", "schema_version: 1\n", "", "schema_version"),
    ("name_newline", "- name: read\n", '- name: "read\\n"\n', "classes[0].name"),
]


@pytest.mark.parametrize(("name", "old", "new", "field"), RULES, ids=[r[0] for r in RULES])
def test_rule(name: str, old: str, new: str, field: str) -> None:
    base = (TESTDATA / "valid.yaml").read_text(encoding="utf-8")
    assert base.count(old) == 1, name
    with pytest.raises(classes.ClassTableError) as e:
        classes.parse(base.replace(old, new, 1))
    assert field in str(e.value)


@pytest.mark.parametrize(
    ("doc", "want"),
    [
        ("schema_version: 1\nclasses: []\n", "classes"),
        ("schema_version: 1\nclasses: {}\n", "classes"),
        ("[1, 2]\n", "(root)"),
        ("", "empty document"),
    ],
)
def test_small_documents(doc: str, want: str) -> None:
    with pytest.raises(classes.ClassTableError) as e:
        classes.parse(doc)
    assert want in str(e.value)


def test_classify_pairs() -> None:
    t = classes.load(DEPLOY)
    pairs = read_pairs()
    assert len(pairs) == 50
    for m, p, want in pairs:
        assert (classes.classify(t, m, p) or "-") == want, (m, p)


def test_classify_rules() -> None:
    t = classes.load(DEPLOY)
    for c in t.classes:
        for q in ["", "?", "?size=3", "?a=b&c=d", "??", "?x=" + c.path]:
            assert t.classify(c.method, c.path + q) == c.name
        assert t.classify(c.method.lower(), c.path) is None
        assert t.classify(c.method, c.path.upper()) is None


@given(st.text(alphabet=st.characters(codec="utf-8"), max_size=40))
def test_classify_ignores_any_query(query: str) -> None:
    t = classes.load(DEPLOY)
    assert t.classify("GET", "/api/list?" + query) == "list"


def test_jcs_cases() -> None:
    cases, want = read_jcs()
    for name, src in cases:
        assert canonical_case(src) == want[name], name


@given(st.floats(allow_nan=False, allow_infinity=False))
def test_format_number_round_trips(x: float) -> None:
    assert float(format_number(x)) == x or (x == 0 and format_number(x) == "0")


def test_format_number_rejects_non_finite() -> None:
    for x in (math.inf, -math.inf, math.nan):
        with pytest.raises(ValueError):
            format_number(x)
    with pytest.raises(ValueError):
        canonical_json(2**53 + 1)


def test_schema_version_constant() -> None:
    assert classes.SCHEMA_VERSION == 1
