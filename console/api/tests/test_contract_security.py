"""Contract and security checks of the console API (task C1 Phase 5; D-045 (8)).

- the committed OpenAPI document matches the app (drift fails make check);
- only GET/HEAD/OPTIONS routes exist; every /v1 JSON endpoint validates against its model;
- console/api source: no file-writing calls, kubectl verb `get` only, no Secret/ConfigMap access;
- every response is scanned for token-like values, faultd admin paths, absolute home paths, env
  dumps and the host name;
- CORS allows only the two dev origins; the Host header must be 127.0.0.1 or localhost.
"""

from __future__ import annotations

import ast
import json
import re
import socket
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel

from console.api.app import create_app
from console.api.core import ROOT, Settings
from console.api.openapi_export import document
from console.api.tests.conftest import BASE_URL, client_for

API_DIR = ROOT / "console" / "api"
SOURCES = sorted(p for p in API_DIR.glob("*.py"))
RUN_IDS = ("smoke-healthy-baseline-91200-647d4149-a4", "smoke-f_cpu-baseline-91200-bd69f216-a5")
EXPERIMENTS = ("smoke", "b0-realism", "sim-gb5", "sim-gate4", "sim-gate3")


def test_openapi_matches_the_app() -> None:
    committed = (API_DIR / "openapi.json").read_text(encoding="utf-8")
    assert committed == document(), "run make console-openapi"


def test_only_get_head_options_routes(client: TestClient) -> None:
    app = _app(client)
    methods = {m for route in app.routes for m in (getattr(route, "methods", None) or set())}
    assert methods <= {"GET", "HEAD", "OPTIONS"}
    v1 = [r for r in app.routes if isinstance(r, APIRoute) and r.path.startswith("/v1/")]
    assert len(v1) == 15 and all(r.methods == {"GET"} for r in v1)
    root = [r for r in app.routes if isinstance(r, APIRoute) and r.path == "/"]
    assert len(root) == 1 and root[0].methods == {"GET"}


def test_root_index_links(client: TestClient) -> None:
    body = client.get("/").json()
    assert body["name"] == "GrayBench Console API"
    assert {link["href"] for link in body["links"]} == {"/docs", "/openapi.json", "/v1/overview"}
    assert [link["href"] for link in body["web_console"]] == [
        "http://127.0.0.1:5173/",
        "http://127.0.0.1:4173/",
    ]
    assert body["head"] is None or re.fullmatch(r"[0-9a-f]{40}", body["head"]["sha"])
    for href in ("/docs", "/openapi.json", "/v1/overview"):
        assert client.get(href).status_code == 200
    assert client.post("/").status_code == 405


def _urls() -> list[str]:
    urls = [
        "/",
        "/v1/overview",
        "/v1/experiments",
        "/v1/acceptance",
        "/v1/seeds",
        "/v1/audit",
        "/v1/audit?type=run_attempt,fault,freeze",
        "/v1/picker/state",
        "/v1/milestones/M12.3/chain",
        "/v1/testbed/noise",
        "/v1/testbed",
        "/v1/runs/current",
    ]
    for exp in EXPERIMENTS:
        urls += [f"/v1/experiments/{exp}", f"/v1/experiments/{exp}/results"]
    for run in RUN_IDS:
        urls += [f"/v1/runs/{run}/series?metric=p99&bin=1s", f"/v1/runs/{run}/share?window=5s"]
    return urls


def _app(client: TestClient) -> FastAPI:
    app = client.app
    assert isinstance(app, FastAPI)
    return app


def test_every_endpoint_validates_against_its_model(client: TestClient) -> None:
    routes = {
        r.path: r
        for r in _app(client).routes
        if isinstance(r, APIRoute) and r.response_model is not None
    }
    covered: set[str] = set()
    for url in _urls():
        path = url.split("?")[0]
        route = next(
            r for p, r in routes.items() if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", p), path)
        )
        response = client.get(url)
        assert response.status_code == 200, url
        model = route.response_model
        assert isinstance(model, type) and issubclass(model, BaseModel)
        model.model_validate(response.json())
        covered.add(route.path)
    assert covered == set(routes)  # every JSON endpoint was exercised


# ------------------------------------------------------------------------------- static checks

WRITE_ATTRS = {
    "write_text",
    "write_bytes",
    "write",
    "writelines",
    "mkdir",
    "makedirs",
    "unlink",
    "rmdir",
    "rename",
    "touch",
    "symlink_to",
    "hardlink_to",
    "chmod",
    "remove",
    "removedirs",
    "dump",
}
WRITE_MODULES = {"shutil", "tempfile"}
KUBECTL_VERBS = {
    "apply",
    "create",
    "delete",
    "patch",
    "edit",
    "replace",
    "scale",
    "exec",
    "port-forward",
    "logs",
    "cp",
    "annotate",
    "label",
    "rollout",
    "drain",
    "cordon",
    "uncordon",
    "taint",
    "expose",
    "set",
    "proxy",
    "attach",
}


def _docstrings(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                ids.add(id(body[0].value))
    return ids


@pytest.mark.parametrize("path", SOURCES, ids=[p.name for p in SOURCES])
def test_source_has_no_writes_no_mutating_kubectl_no_secrets(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = _docstrings(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id == "open":
                modes = [a for a in node.args[1:2]] + [
                    k.value for k in node.keywords if k.arg == "mode"
                ]
                for mode in modes:
                    assert isinstance(mode, ast.Constant) and not set(str(mode.value)) & set(
                        "wax+"
                    ), path
            if isinstance(func, ast.Attribute):
                assert func.attr not in WRITE_ATTRS, f"{path.name}: .{func.attr}()"
                base = func.value
                assert not (isinstance(base, ast.Name) and base.id in WRITE_MODULES), path.name
                assert not (
                    isinstance(base, ast.Name)
                    and base.id == "os"
                    and func.attr.startswith(("re", "mk"))
                ), path.name
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + [getattr(node, "module", None) or ""]
            assert not any(n.split(".")[0] in WRITE_MODULES for n in names), path.name
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
        ):
            text = node.value
            assert not re.search(r"\b(secrets?|configmaps?)\b", text, re.I), (
                f"{path.name}: {text!r}"
            )
            if path.name != "core.py":  # core.py holds the redaction patterns themselves
                assert "faultd-token" not in text and "/var/run/graybench" not in text, path.name


def _strings_in_function(path: Path, name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    func = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    return {
        n.value for n in ast.walk(func) if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }


def test_subprocesses_are_kubectl_get_and_read_only_git() -> None:
    callers = sorted(p.name for p in SOURCES if "subprocess" in p.read_text("utf-8"))
    assert callers == ["gitinfo.py", "testbed.py"]
    kubectl = _strings_in_function(API_DIR / "testbed.py", "kubectl_args")
    assert "get" in kubectl and "json" in kubectl and not kubectl & KUBECTL_VERBS
    assert (API_DIR / "testbed.py").read_text("utf-8").count("subprocess.run(") == 1
    from console.api.gitinfo import READ_ONLY
    from console.api.testbed import ALLOWED_KINDS

    assert READ_ONLY == {"rev-parse", "log", "status", "rev-list", "show"}
    assert not any(k.split(".")[0] in {"secrets", "configmaps"} for k in ALLOWED_KINDS)
    git = (API_DIR / "gitinfo.py").read_text("utf-8")
    assert '"--no-optional-locks"' in git and git.count("subprocess.run(") == 1


# ------------------------------------------------------------------------------- response scan

FORBIDDEN = [
    ("token", re.compile(r"Bearer [A-Za-z0-9._~+/=-]{16,}")),
    ("token", re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w+|sk-[A-Za-z0-9]{20,})")),
    ("token", re.compile(r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY")),
    ("token", re.compile(r'"(password|passwd|token|secret|dsn|api_key)"\s*:\s*"[^"]+"', re.I)),
    ("faultd", re.compile(r"/v1/faults|/v1/receipt-log|/v1/run(?![s\w-])")),
    (
        "faultd",
        re.compile(r"(127\.0\.0\.1|localhost|\[::1\]):9091|faultd-token|/var/run/graybench"),
    ),
    (
        "home path",
        re.compile(r"/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|/var/folders/|/private/var/"),
    ),
    ("env dump", re.compile(r"\b(PATH|HOME|USER|SHELL|KUBECONFIG|GOPATH|VIRTUAL_ENV)=")),
    ("env dump", re.compile(r'"(PATH|HOME|KUBECONFIG|SHELL)"\s*:')),
]


def _scan(text: str, where: str) -> None:
    for label, pattern in FORBIDDEN:
        match = pattern.search(text)
        assert match is None, f"{where}: {label}: {match.group(0) if match else ''}"
    host = socket.gethostname()
    if host and len(host) > 3:
        assert host not in text, f"{where}: host name"


def test_scan_every_response(client: TestClient) -> None:
    for url in [*_urls(), "/v1/audit?type=decision", "/docs", "/openapi.json"]:
        response = client.get(url)
        assert response.status_code == 200, url
        _scan(response.text, url)
    errors = ["/v1/experiments/nope", "/v1/runs/nope-a1/series", "/v1/audit?type=bad"]
    for url in errors:
        _scan(client.get(url).text, url)


def test_scan_stream_and_fixtures() -> None:
    settings = Settings(root=ROOT, sse_max_events=2, sse_heartbeat_s=0.05, sse_poll_s=0.01)
    with client_for(settings).stream("GET", "/v1/stream/run") as response:
        _scan(response.read().decode("utf-8"), "/v1/stream/run")
    for path in sorted((Path(__file__).parent / "fixtures").rglob("*.json")):
        _scan(path.read_text(encoding="utf-8"), str(path.name))


def test_scan_web_fixtures() -> None:
    """The console/web test fixtures (real API responses, task C2) pass the same scan."""
    folder = ROOT / "console" / "web" / "test" / "fixtures"
    paths = sorted(folder.rglob("*.json"))
    assert paths, "console/web/test/fixtures is empty"
    for path in paths:
        _scan(path.read_text(encoding="utf-8"), f"web/{path.parent.name}/{path.name}")
    routes = [
        r
        for r in create_app(Settings(root=ROOT)).routes
        if isinstance(r, APIRoute) and r.response_model
    ]
    for source in folder.rglob("SOURCE.json"):
        meta = json.loads(source.read_text(encoding="utf-8"))
        assert meta["endpoint"].startswith("/v1/") and meta["capture_commit"], source
        if meta["http_status"] != 200:
            continue
        route = next(
            r
            for r in routes
            if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", r.path), meta["endpoint"])
        )
        model = route.response_model
        assert isinstance(model, type) and issubclass(model, BaseModel)
        body = json.loads((source.parent / "response.json").read_text(encoding="utf-8"))
        model.model_validate(body)  # the web tests' typed fixtures match the API contract


# ----------------------------------------------------------------------------- CORS and hosts


def test_cors_allows_only_the_dev_origins(client: TestClient) -> None:
    for origin in ("http://127.0.0.1:5173", "http://localhost:5173"):
        preflight = client.options(
            "/v1/overview",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == origin
        assert "GET" in preflight.headers["access-control-allow-methods"]
        simple = client.get("/v1/seeds", headers={"Origin": origin})
        assert simple.headers["access-control-allow-origin"] == origin
    for origin in ("http://evil.example", "http://127.0.0.1:8080", "null"):
        preflight = client.options(
            "/v1/overview",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        assert "access-control-allow-origin" not in preflight.headers
        simple = client.get("/v1/seeds", headers={"Origin": origin})
        assert "access-control-allow-origin" not in simple.headers
    blocked = client.options(
        "/v1/overview",
        headers={"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "POST"},
    )
    assert blocked.status_code == 400


def test_only_local_hosts_and_request_ids(client: TestClient) -> None:
    assert client.get("/v1/seeds", headers={"Host": "evil.example"}).status_code == 400
    for host in ("127.0.0.1:8787", "localhost:8787"):
        assert client.get("/v1/seeds", headers={"Host": host}).status_code == 200
    ok = client.get("/v1/seeds")
    assert re.fullmatch(r"[0-9a-f]{32}", ok.headers["x-request-id"])
    missing = client.get("/v1/experiments/nope")
    assert missing.status_code == 404
    assert missing.json()["request_id"] == missing.headers["x-request-id"]
    assert BASE_URL.startswith("http://127.0.0.1:")


def test_post_and_delete_are_rejected(client: TestClient) -> None:
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert client.request(method, "/v1/overview").status_code == 405
