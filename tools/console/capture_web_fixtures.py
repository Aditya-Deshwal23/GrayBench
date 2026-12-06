"""Capture REAL console API responses for the console/web tests (task C2 Phase 5).

Each fixture is the verbatim JSON body of one endpoint, saved under
console/web/test/fixtures/<name>/response.json with SOURCE.json (endpoint, query, HTTP status,
request id, capture commit and dirty flag, capture time, conditions). Normal responses come from
the running API over HTTP (``make console-api`` on 127.0.0.1:8787). Failure variants come from
the real app under real conditions, in-process: ``testbed-unavailable`` uses a kubectl context
that does not exist, so kubectl itself fails. States the API cannot produce (loading, network
error, disconnected) are made in the tests, never saved as data (code-standards §11).
Run from the repository root: ``.venv/bin/python tools/console/capture_web_fixtures.py``.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient`")

from fastapi.testclient import TestClient  # noqa: E402

from console.api.app import create_app  # noqa: E402
from console.api.core import Settings, iso_utc, wall_now  # noqa: E402

API = "http://127.0.0.1:8787"
FIXTURES = ROOT / "console" / "web" / "test" / "fixtures"
RUN = "smoke-f_cpu-baseline-91200-bd69f216-a5"

# name → (path, query)
HTTP: dict[str, tuple[str, str]] = {
    "overview": ("/v1/overview", ""),
    "testbed": ("/v1/testbed", ""),
    "runs-current": ("/v1/runs/current", ""),
    "picker-state": ("/v1/picker/state", ""),
    "experiments": ("/v1/experiments", ""),
    "chain-M12.3": ("/v1/milestones/M12.3/chain", ""),
    "chain-M12.4": ("/v1/milestones/M12.4/chain", ""),
    "series-last-run": (f"/v1/runs/{RUN}/series", "metric=p99&bin=1s"),
    "error-unknown-chain": ("/v1/milestones/M99.9/chain", ""),
}
CONDITIONS = (
    "live API (make console-api) on the D-042 development host; kind cluster graybench up; "
    "raw smoke run data present locally (git-ignored)"
)


def _git(*args: str) -> str:
    out = subprocess.run(
        ["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True, check=True
    )
    return out.stdout.decode().strip()


def _write(folder: Path, body: object, source: dict[str, object]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "response.json").write_text(
        json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8"
    )
    (folder / "SOURCE.json").write_text(
        json.dumps(source, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8"
    )


def _source(
    path: str, query: str, status: int, request_id: str | None, how: str
) -> dict[str, object]:
    return {
        "endpoint": path,
        "query": query or None,
        "http_status": status,
        "request_id": request_id,
        "capture_commit": _git("rev-parse", "HEAD"),
        "dirty": bool(_git("status", "--porcelain")),
        "captured_at": iso_utc(wall_now()),
        "captured_by": "tools/console/capture_web_fixtures.py",
        "how": how,
        "note": "Verbatim API response body (real data; not edited).",
    }


def capture_http() -> None:
    for name, (path, query) in HTTP.items():
        url = f"{API}{path}" + (f"?{query}" if query else "")
        try:
            with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310 - 127.0.0.1 only
                status, body, rid = (
                    response.status,
                    response.read(),
                    response.headers.get("x-request-id"),
                )
        except urllib.error.HTTPError as error:
            status, body, rid = error.code, error.read(), error.headers.get("x-request-id")
        how = f"HTTP GET {url}; conditions: {CONDITIONS}"
        _write(FIXTURES / name, json.loads(body), _source(path, query, status, rid, how))
        print(f"{name}: {status}")


def capture_unavailable() -> None:
    context = "graybench-fixture-no-such-context"
    client = TestClient(create_app(Settings(root=ROOT, kube_context=context)), base_url=API)
    response = client.get("/v1/testbed")
    how = (
        "in-process console API (console.api.app.create_app) over this repository with "
        f"Settings(kube_context={context!r}): a kubectl context that does not exist, so the real "
        "kubectl call fails and the API answers live.availability 'unavailable' with its reason"
    )
    source = _source(
        "/v1/testbed", "", response.status_code, response.headers.get("x-request-id"), how
    )
    _write(FIXTURES / "testbed-unavailable", response.json(), source)
    print(f"testbed-unavailable: {response.status_code} {response.json()['live']['availability']}")


if __name__ == "__main__":
    capture_http()
    capture_unavailable()
