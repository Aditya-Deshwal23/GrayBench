"""Capture console API contract fixtures from REAL sources (task C1 Phase 4; D-045 (6)).

Writes console/api/tests/fixtures/<folder>/ with SOURCE.json (run id or kubectl context, source
paths, SHA-256 of the inputs, capture commit, date) and DERIVED outputs only:
  - the two ok smoke runs: /v1/runs/<id>/series (p99 1 s, p50 5 s), /v1/runs/<id>/share (5 s) and
    the run's summary from /v1/experiments/smoke/results — never request-level records;
  - /v1/runs/current;
  - the live development-host testbed: kubectl JSON with env, envFrom, args, command, volumes,
    volumeMounts, annotations and managedFields stripped BEFORE saving, plus its projection.
Run from the repository root: ``.venv/bin/python tools/console/capture_fixtures.py``. It reads
the git-ignored raw run data (verified against raw/manifest.json) and calls kubectl get only.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient`")

from fastapi.testclient import TestClient  # noqa: E402
from graybench_runner import classes as runner_classes  # noqa: E402

from console.api.app import create_app  # noqa: E402
from console.api.core import Settings, iso_utc, wall_now  # noqa: E402
from console.api.testbed import fetch, project, strip  # noqa: E402

FIXTURES = ROOT / "console" / "api" / "tests" / "fixtures"
RUNS = (
    "smoke-healthy-baseline-91200-647d4149-a4",
    "smoke-f_cpu-baseline-91200-bd69f216-a5",
)
NOTE = "Derived outputs only (no request-level records). Real data from the D-042 development host."


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8")


def _git(*args: str) -> str:
    out = subprocess.run(
        ["git", "--no-optional-locks", *args], cwd=ROOT, capture_output=True, check=True
    )
    return out.stdout.decode().strip()


def _commit() -> dict[str, object]:
    return {
        "capture_commit": _git("rev-parse", "HEAD"),
        "dirty": bool(_git("status", "--porcelain")),
    }


def _inputs(body: dict[str, object]) -> list[dict[str, object]]:
    sources = body.get("sources")
    return [
        {"path": s["path"], "sha256": s.get("sha256"), "commit": s.get("commit")}
        for s in (sources if isinstance(sources, list) else [])
        if isinstance(s, dict)
    ]


def main() -> int:
    client = TestClient(create_app(Settings(root=ROOT)), base_url="http://127.0.0.1:8787")
    captured = iso_utc(wall_now())
    commit = _commit()
    results = client.get("/v1/experiments/smoke/results").json()
    summaries = {s["run_id"]: s for s in results["run_summaries"]}
    for run_id in RUNS:
        folder = FIXTURES / run_id
        outputs = {
            "series_p99_1s.json": client.get(f"/v1/runs/{run_id}/series?metric=p99&bin=1s").json(),
            "series_p50_5s.json": client.get(f"/v1/runs/{run_id}/series?metric=p50&bin=5s").json(),
            "share_5s.json": client.get(f"/v1/runs/{run_id}/share?window=5s").json(),
        }
        if outputs["series_p99_1s.json"]["availability"] != "available":
            print(f"{run_id}: raw data unavailable — {outputs['series_p99_1s.json']['reason']}")
            return 1
        for name, body in outputs.items():
            _write(folder / name, body)
        _write(folder / "run_summary.json", summaries[run_id])
        inputs = {
            (i["path"], i["sha256"])
            for body in outputs.values()
            for i in _inputs(body)
            if i["sha256"]
        }
        _write(
            folder / "SOURCE.json",
            {
                "source": {"run_id": run_id, "experiment": "experiments/smoke"},
                "inputs": [{"path": p, "sha256": s} for p, s in sorted(inputs)],
                **commit,
                "captured_at": captured,
                "evidence": "K8S-dev",
                "derived_by": "console/api (tools/console/capture_fixtures.py)",
                "note": NOTE,
            },
        )
        print(f"captured {folder.relative_to(ROOT)}")
    current = client.get("/v1/runs/current").json()
    _write(FIXTURES / "runs-current" / "current_run.json", current)
    _write(
        FIXTURES / "runs-current" / "SOURCE.json",
        {
            "source": {"endpoint": "/v1/runs/current"},
            "inputs": [i for i in _inputs(current) if i["sha256"]],
            **commit,
            "captured_at": captured,
            "evidence": "K8S-dev",
            "derived_by": "console/api (tools/console/capture_fixtures.py)",
            "note": NOTE,
        },
    )
    settings = Settings(root=ROOT)
    fetched = fetch(settings)
    if fetched.error is not None:
        print(f"testbed: {fetched.error}")
        return 1
    folder = FIXTURES / "testbed-kind-graybench"
    stripped_inputs = []
    for label, raw in fetched.raw:
        name = f"kubectl_{label}.json"
        _write(folder / name, strip(json.loads(raw)))
        stripped_inputs.append(
            {"file": name, "kubectl": f"get ({label}) -o json", "sha256_after_strip": None}
        )
    table = runner_classes.parse((ROOT / "deploy" / "classes.yaml").read_bytes())
    projected = project(fetched, settings, table).model_dump(mode="json")
    _write(folder / "projected.json", projected)
    for item in stripped_inputs:
        item["sha256_after_strip"] = hashlib.sha256(
            (folder / str(item["file"])).read_bytes()
        ).hexdigest()
    _write(
        folder / "SOURCE.json",
        {
            "source": {
                "kubectl_context": settings.kube_context,
                "namespaces": list(settings.namespaces),
            },
            "inputs": stripped_inputs,
            "stripped_keys": sorted(
                [
                    "env",
                    "envFrom",
                    "args",
                    "command",
                    "volumes",
                    "volumeMounts",
                    "annotations",
                    "managedFields",
                ]
            ),
            **commit,
            "captured_at": captured,
            "evidence": "K8S-dev",
            "derived_by": "console/api/testbed.py fetch → strip; project with deploy/classes.yaml",
            "classes_hash": table.hash,
            "note": "Live development-host testbed (D-042); kubectl get only.",
        },
    )
    print(f"captured {folder.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
