"""Route rendering (P-M1.3): golden YAML, per-class fields, header-removal policy, CLI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]
from graybench_runner import classes, cli, headers, routes

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "testdata" / "routes_golden.yaml"
TABLE_HASH = "232d0370463661564714986a0d05579678d32ecdc70cf0105cea26d0f75c8f63"


def table() -> classes.ClassTable:
    return classes.load(ROOT / "deploy" / "classes.yaml")


def test_render_matches_golden() -> None:
    # Regenerate on an intended change: python -m graybench_runner routes render > <golden>
    assert routes.render(table()) == GOLDEN.read_text(encoding="utf-8")


def test_one_route_per_class() -> None:
    t = table()
    assert t.hash == TABLE_HASH
    docs = list(yaml.safe_load_all(routes.render(t)))
    http_routes = [d for d in docs if d["kind"] == "HTTPRoute"]
    assert [r["metadata"]["name"] for r in http_routes] == [f"route-{c.name}" for c in t.classes]
    for r, c in zip(http_routes, t.classes, strict=True):
        assert r["metadata"]["annotations"][routes.HASH_ANNOTATION] == TABLE_HASH
        assert r["metadata"]["labels"]["app.kubernetes.io/part-of"] == "graybench"
        assert r["metadata"]["labels"]["app.kubernetes.io/managed-by"] == "graybench"
        (rule,) = r["spec"]["rules"]
        assert rule["matches"] == [{"path": {"type": "Exact", "value": c.path}, "method": c.method}]
        assert rule["timeouts"] == {"request": f"{c.route_timeout_ms}ms"}
        assert c.route_timeout_ms == 3 * c.slo_ms
        (backend,) = rule["backendRefs"]
        assert (backend["kind"], backend["name"], backend["port"]) == ("Service", "svc", 8080)
        assert r["spec"]["parentRefs"] == [
            {"group": "gateway.networking.k8s.io", "kind": "Gateway", "name": "graybench"}
        ]


def test_client_traffic_policy_removes_every_internal_header() -> None:
    docs = list(yaml.safe_load_all(routes.render(table())))
    (ctp,) = [d for d in docs if d["kind"] == "ClientTrafficPolicy"]
    assert ctp["apiVersion"] == "gateway.envoyproxy.io/v1alpha1"
    assert ctp["spec"]["targetRefs"] == [
        {"group": "gateway.networking.k8s.io", "kind": "Gateway", "name": "graybench"}
    ]
    removed = ctp["spec"]["headers"]["earlyRequestHeaders"]["remove"]
    assert removed == list(headers.EARLY_REMOVED_REQUEST_HEADERS)
    assert "x-gateway-destination-endpoint" in removed
    assert {"x-graybench-feedback", "x-graybench-pod", "x-graybench-class"} <= set(removed)


def test_cli_routes_render(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["routes", "render"]) == 0
    assert capsys.readouterr().out == GOLDEN.read_text(encoding="utf-8")


def test_cli_routes_render_bad_table(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "classes.yaml"
    bad.write_text("schema_version: 2\nclasses: []\n", encoding="utf-8")
    assert cli.main(["routes", "render", "--classes", str(bad)]) == 1
    assert "graybench routes render" in capsys.readouterr().err


def test_console_script_entry() -> None:
    out = subprocess.run(
        [sys.executable, "-m", "graybench_runner", "routes", "render"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert out == GOLDEN.read_text(encoding="utf-8")
