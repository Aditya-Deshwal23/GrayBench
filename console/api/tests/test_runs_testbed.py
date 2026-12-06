"""Run and testbed endpoints: contract fixtures captured from REAL sources, and raw-data checks.

Fixtures (console/api/tests/fixtures/, see each SOURCE.json) are derived outputs of the two ok
smoke runs on the D-042 development host and of the live development-host testbed. Tests that
need the git-ignored raw run data skip with a reason when it is absent (CI).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from graybench_runner import classes as runner_classes

from console.api import models as api_models
from console.api.core import ROOT, Settings
from console.api.models import CurrentRun, LiveTopology, RunSummary, Series, Share
from console.api.testbed import STRIP_KEYS, KubeFetch, kubectl_args, project
from console.api.tests.conftest import client_for, raw_data_present

FIXTURES = Path(__file__).resolve().parent / "fixtures"
RUNS = ("smoke-healthy-baseline-91200-647d4149-a4", "smoke-f_cpu-baseline-91200-bd69f216-a5")
RAW_REASON = "git-ignored raw run data (experiments/smoke/raw/) is not on this machine"


def load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


@pytest.mark.parametrize("run_id", RUNS)
def test_run_fixtures_validate_and_agree_with_summary(run_id: str) -> None:
    folder = FIXTURES / run_id
    series = Series.model_validate(load(folder / "series_p99_1s.json"))
    Series.model_validate(load(folder / "series_p50_5s.json"))
    shares = Share.model_validate(load(folder / "share_5s.json"))
    summary = RunSummary.model_validate(load(folder / "run_summary.json"))
    source = load(folder / "SOURCE.json")
    assert source["evidence"] == "K8S-dev" and source["source"] == {
        "run_id": run_id,
        "experiment": "experiments/smoke",
    }
    assert series.availability == "available" and series.run.evidence.level == "K8S-dev"
    whole = {q.class_name: q for q in series.totals if q.scope == "run"}
    for cls in summary.per_class:
        assert whole[cls.class_name].p50_latency_us_2xx == cls.p50_latency_us_2xx
        assert whole[cls.class_name].p99_latency_us_2xx == cls.p99_latency_us_2xx
        assert whole[cls.class_name].n_2xx == cls.records - cls.non_2xx
    assert shares.n_pods == len(shares.pods) and shares.fair_share_frac == 1 / shares.n_pods
    for cls_share in shares.whole_run:
        assert sum(c.count for c in cls_share.cells) == cls_share.total
    # Derived outputs only: no request-level fields in any fixture.
    text = (folder / "series_p99_1s.json").read_text(encoding="utf-8")
    assert '"lid"' not in text and '"rid"' not in text


def test_fault_window_fixture_keeps_clocks_apart() -> None:
    series = Series.model_validate(load(FIXTURES / RUNS[1] / "series_p99_1s.json"))
    assert series.faults is not None
    assert [
        (f.fault, f.label, f.window_start_s, f.window_end_s) for f in series.faults.scheduled
    ] == [("F-CPU", "scheduled", 20.0, 40.0)]
    alignment = series.faults.alignment[0]
    assert (
        alignment.scheduled_start is not None and alignment.scheduled_start.clock == "runner_mono"
    )
    assert alignment.actual_start_wall is not None
    assert alignment.actual_start_wall.clock == "runner_wall"
    assert all(e.t_pod_us_opaque is not None for e in series.faults.faultd_events)


def test_current_run_fixture_validates() -> None:
    current = CurrentRun.model_validate(load(FIXTURES / "runs-current" / "current_run.json"))
    assert current.state in ("idle", "running") and current.t_elapsed_note.startswith(
        "display only"
    )


@pytest.mark.skipif(not raw_data_present(), reason=RAW_REASON)
@pytest.mark.parametrize("run_id", RUNS)
def test_whole_run_quantiles_equal_summary_json_exactly(client: TestClient, run_id: str) -> None:
    """Consistency: whole-run p50/p99 per class from the API == summary.json (collect.py)."""
    summary = load(ROOT / "experiments" / "smoke" / "raw" / run_id / "summary.json")
    counts = summary["counts_by_class"]
    assert isinstance(counts, dict)
    series = Series.model_validate(client.get(f"/v1/runs/{run_id}/series?metric=p99&bin=1s").json())
    assert series.raw is not None and series.raw.matches
    whole = {q.class_name: q for q in series.totals if q.scope == "run"}
    assert set(whole) == set(counts)
    for cls, value in counts.items():
        assert whole[cls].p50_latency_us_2xx == value["p50_latency_us_2xx"]
        assert whole[cls].p99_latency_us_2xx == value["p99_latency_us_2xx"]


@pytest.mark.skipif(not raw_data_present(), reason=RAW_REASON)
@pytest.mark.parametrize("run_id", RUNS)
def test_fixtures_reproduce_from_raw_data(client: TestClient, run_id: str) -> None:
    folder = FIXTURES / run_id
    for name, query in (
        ("series_p99_1s.json", "series?metric=p99&bin=1s"),
        ("series_p50_5s.json", "series?metric=p50&bin=5s"),
        ("share_5s.json", "share?window=5s"),
    ):
        fixture = load(folder / name)
        live = client.get(f"/v1/runs/{run_id}/{query}").json()
        for body in (fixture, live):
            body.pop("generated_at")
            body.pop("sources")
        assert live == fixture, name
    inputs = load(folder / "SOURCE.json")["inputs"]
    assert isinstance(inputs, list) and inputs
    for item in inputs:
        assert isinstance(item, dict)
        path = ROOT / str(item["path"])
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"], item["path"]


def test_unknown_run_and_bad_parameters(client: TestClient) -> None:
    assert client.get("/v1/runs/no-such-run-a1/series").status_code == 404
    assert client.get("/v1/runs/idle-anything/share").status_code == 404
    assert client.get("/v1/runs/../etc/series").status_code == 404
    assert client.get(f"/v1/runs/{RUNS[0]}/series?metric=p95").status_code == 422
    assert client.get(f"/v1/runs/{RUNS[0]}/series?bin=2s").status_code == 422
    assert client.get(f"/v1/runs/{RUNS[0]}/share?window=7s").status_code == 422


def test_missing_raw_data_answers_unavailable(tmp_path: Path) -> None:
    """A run the manifest lists but whose raw files are absent: unavailable with a reason."""
    folder = tmp_path / "experiments" / "demo" / "raw"
    folder.mkdir(parents=True)
    (tmp_path / "experiments" / "demo" / "experiment.yaml").write_text("SYNTHETIC: true\n", "utf-8")
    entry = {"bytes": 10, "sha256": "0" * 64}
    manifest = {"raw/demo-run-a1/requests.jsonl.gz": entry, "raw/demo-run-a1/run.json": entry}
    (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    client = client_for(Settings(root=tmp_path))
    body = Series.model_validate(client.get("/v1/runs/demo-run-a1/series").json())
    assert body.availability == "unavailable" and body.classes == []
    assert body.reason is not None and "not present on this machine" in body.reason


def _class_table() -> runner_classes.ClassTable:
    return runner_classes.parse((ROOT / "deploy" / "classes.yaml").read_bytes())


def test_testbed_fixture_is_stripped_and_reprojects() -> None:
    folder = FIXTURES / "testbed-kind-graybench"
    items: list[dict[str, object]] = []

    def keys(value: object) -> set[str]:
        if isinstance(value, dict):
            return set(value) | {k for v in value.values() for k in keys(v)}
        if isinstance(value, list):
            return {k for v in value for k in keys(v)}
        return set()

    for path in sorted(folder.glob("kubectl_*.json")):
        raw = load(path)
        assert not keys(raw) & STRIP_KEYS, path.name
        listed = raw["items"]
        assert isinstance(listed, list)
        items += [dict(i) for i in listed]
    expected = LiveTopology.model_validate(load(folder / "projected.json"))
    fetched = KubeFetch(items=items, raw=[], observed_at=datetime.now(UTC), error=None)
    again = project(fetched, Settings(root=ROOT), _class_table())
    assert again.model_dump(exclude={"observed_at"}) == expected.model_dump(exclude={"observed_at"})
    assert expected.availability == "available" and expected.evidence.level == "K8S-dev"
    assert {r.class_name for r in expected.httproutes} == {"read", "list", "search", "export"}
    assert all(c.status == "True" for g in expected.gateways for c in g.conditions)


def test_kubectl_command_is_get_json_only() -> None:
    settings = Settings(root=ROOT)
    args = kubectl_args(settings, ("pods",), "graybench")
    assert args[args.index("--request-timeout") + 1] == "3s"
    assert args[5:] == ["get", "pods", "-o", "json", "-n", "graybench"]
    for kinds, ns in ((("secrets",), "graybench"), (("configmaps",), None), (("pods",), "default")):
        with pytest.raises(ValueError):
            kubectl_args(settings, kinds, ns)


def test_testbed_static_parts_survive_a_missing_cluster() -> None:
    settings = Settings(root=ROOT, kube_context="graybench-console-test-no-such-context")
    body = api_models.Testbed.model_validate(client_for(settings).get("/v1/testbed").json())
    assert body.live.availability == "unavailable" and body.live.reason
    assert body.eg_version.pinned == "v1.9.4"
    assert body.versions and body.records and body.classes
    assert body.classes_hash == _class_table().hash
    assert [h.role for h in body.hosts] == ["development", "measurement"]
    assert body.arms.building_milestone.id == "M4.1"
