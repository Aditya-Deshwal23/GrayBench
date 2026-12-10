"""Unit tests for tools/it/release_guard.py (stuck helm lock, leftover volumes, deployed values)."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import release_guard as rg  # noqa: E402


def rel(status: str, rev: str = "77", name: str = "graybench") -> dict[str, str]:
    return {"name": name, "namespace": "graybench", "revision": rev, "status": status}


# --- lock -----------------------------------------------------------------------------------------


def test_lock_deployed_is_ok() -> None:
    assert rg.lock_state([rel("deployed")], "graybench", False) == ("ok", 77, "deployed")


def test_lock_failed_is_ok() -> None:
    # A failed revision does not block an upgrade; only pending-* does.
    assert rg.lock_state([rel("failed", "76")], "graybench", False) == ("ok", 76, "failed")


@pytest.mark.parametrize("status", ["pending-upgrade", "pending-install", "pending-rollback"])
def test_lock_pending_without_helm_is_stale(status: str) -> None:
    assert rg.lock_state([rel(status)], "graybench", False) == ("stale", 77, status)


def test_lock_pending_with_helm_running_is_busy() -> None:
    assert rg.lock_state([rel("pending-upgrade")], "graybench", True) == (
        "busy",
        77,
        "pending-upgrade",
    )


def test_lock_no_release_and_other_release() -> None:
    assert rg.lock_state([], "graybench", False) == ("ok", None, "")
    assert rg.lock_state([rel("pending-upgrade", name="other")], "graybench", False) == (
        "ok",
        None,
        "",
    )


# --- drift ----------------------------------------------------------------------------------------


def deployment(
    name: str, ns: str | None, volumes: list[str], mounts: dict[str, list[tuple[str, str]]]
) -> dict:
    meta = {"name": name}
    if ns is not None:
        meta["namespace"] = ns
    containers = [
        {"name": c, "volumeMounts": [{"name": v, "mountPath": p} for v, p in ms]}
        for c, ms in mounts.items()
    ]
    return {
        "kind": "Deployment",
        "metadata": meta,
        "spec": {
            "template": {
                "spec": {"volumes": [{"name": v} for v in volumes], "containers": containers}
            }
        },
    }


SVC_TARGET = deployment(
    "svc",
    "graybench",
    ["config", "db", "run-data", "fault-token"],
    {"svc": [("config", "/etc/graybench/classes.yaml"), ("db", "/etc/graybench/db")]},
)
PICKER_TARGET = deployment(
    "picker",
    "graybench-system",
    ["config"],
    {"picker": [("config", "/etc/graybench/classes.yaml")]},
)


def test_drift_none_when_live_matches() -> None:
    assert (
        rg.leftover_volume_patches(
            [SVC_TARGET, PICKER_TARGET, None], [SVC_TARGET, PICKER_TARGET], "graybench"
        )
        == []
    )


def test_drift_the_2026_12_10_case() -> None:
    # Live after the failed IT upgrade (revision 75): hmac in svc; hmac and run-data in the picker.
    svc_live = deployment(
        "svc",
        "graybench",
        ["config", "db", "run-data", "fault-token", "hmac"],
        {
            "svc": [
                ("config", "/etc/graybench/classes.yaml"),
                ("db", "/etc/graybench/db"),
                ("hmac", "/var/run/graybench/hmac"),
            ]
        },
    )
    svc_live["spec"]["template"]["spec"]["initContainers"] = [
        {
            "name": "toxiproxy",
            "volumeMounts": [{"name": "config", "mountPath": "/etc/toxiproxy/toxiproxy.json"}],
        }
    ]
    picker_live = deployment(
        "picker",
        "graybench-system",
        ["config", "run-data", "hmac"],
        {
            "picker": [
                ("config", "/etc/graybench/classes.yaml"),
                ("run-data", "/graybench-data"),
                ("hmac", "/var/run/graybench/hmac"),
            ]
        },
    )
    patches = rg.leftover_volume_patches(
        [SVC_TARGET, PICKER_TARGET], [svc_live, picker_live], "graybench"
    )
    assert [(p.namespace, p.name, p.volumes) for p in patches] == [
        ("graybench", "svc", ("hmac",)),
        ("graybench-system", "picker", ("hmac", "run-data")),
    ]
    assert patches[0].patch == {
        "spec": {
            "template": {
                "spec": {
                    "volumes": [{"name": "hmac", "$patch": "delete"}],
                    "containers": [
                        {
                            "name": "svc",
                            "volumeMounts": [
                                {"mountPath": "/var/run/graybench/hmac", "$patch": "delete"}
                            ],
                        }
                    ],
                }
            }
        }
    }
    picker_spec = patches[1].patch["spec"]["template"]["spec"]
    assert picker_spec["volumes"] == [
        {"name": "hmac", "$patch": "delete"},
        {"name": "run-data", "$patch": "delete"},
    ]
    assert picker_spec["containers"][0]["volumeMounts"] == [
        {"mountPath": "/graybench-data", "$patch": "delete"},
        {"mountPath": "/var/run/graybench/hmac", "$patch": "delete"},
    ]
    assert "initContainers" not in patches[0].patch["spec"]["template"]["spec"]


def test_drift_default_namespace_and_unknown_deployments() -> None:
    target = deployment("depstub", None, [], {"depstub": []})
    live = deployment("depstub", "graybench", ["x"], {"depstub": [("x", "/x")]})
    stranger = deployment("other", "graybench", ["y"], {"other": [("y", "/y")]})
    patches = rg.leftover_volume_patches([target], [live, stranger], "graybench")
    assert [(p.namespace, p.name, p.volumes) for p in patches] == [("graybench", "depstub", ("x",))]


def test_drift_never_removes_target_volumes() -> None:
    live = deployment(
        "svc", "graybench", ["config"], {"svc": [("config", "/etc/graybench/classes.yaml")]}
    )
    assert rg.leftover_volume_patches([SVC_TARGET], [live], "graybench") == []


# --- deployed-values ------------------------------------------------------------------------------


def record_tree(tmp_path: pathlib.Path, overrides: dict[str, str] | None = None) -> dict:
    chart = tmp_path / "deploy" / "helm" / "graybench"
    chart.mkdir(parents=True)
    files = []
    for name in ("values-testbed.yaml", "values-testbed-m4.yaml", "values-host-mac-m5.yaml"):
        (chart / name).write_text("{}\n", encoding="utf-8")
        files.append({"path": f"deploy/helm/graybench/{name}", "sha256": "x"})
    return {"values_files": files, "env_overrides": overrides or {}}


def test_deployed_values_in_helm_order(tmp_path: pathlib.Path) -> None:
    args = rg.deployed_values_args(record_tree(tmp_path), str(tmp_path))
    chart = tmp_path / "deploy" / "helm" / "graybench"
    assert args == [
        "-f",
        str(chart / "values-testbed.yaml"),
        "-f",
        str(chart / "values-testbed-m4.yaml"),
        "-f",
        str(chart / "values-host-mac-m5.yaml"),
    ]


def test_deployed_values_calibration_override(tmp_path: pathlib.Path) -> None:
    args = rg.deployed_values_args(
        record_tree(tmp_path, {"TESTBED_CALIBRATION": "7000 240000 257"}), str(tmp_path)
    )
    assert args[-6:] == [
        "--set",
        "calibration.listBaseRows=7000",
        "--set",
        "calibration.searchBaseIters=240000",
        "--set",
        "calibration.depBaseDelayMs=257",
    ]


@pytest.mark.parametrize(
    "mutate, message",
    [
        (lambda r: r.update(values_files=[]), "no values files"),
        (lambda r: r["values_files"].append({"path": "deploy/missing.yaml"}), "missing"),
        (lambda r: r.update(env_overrides={"TESTBED_CALIBRATION": "7000 x"}), "malformed"),
    ],
)
def test_deployed_values_refusals(tmp_path: pathlib.Path, mutate, message: str) -> None:
    record = record_tree(tmp_path)
    mutate(record)
    with pytest.raises(ValueError, match=message):
        rg.deployed_values_args(record, str(tmp_path))


def test_cli_deployed_values_without_record(
    tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert rg.main(["deployed-values", "--root", str(tmp_path)]) == 1
    assert "run make deploy-testbed" in capsys.readouterr().err


def test_cli_lock_and_drift(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    releases = tmp_path / "releases.json"
    releases.write_text(json.dumps([rel("pending-upgrade")]), encoding="utf-8")
    assert (
        rg.main(
            ["lock", "--releases", str(releases), "--release", "graybench", "--helm-running", "0"]
        )
        == 0
    )
    assert capsys.readouterr().out == "stale 77 pending-upgrade\n"

    rendered = tmp_path / "rendered.yaml"
    rendered.write_text("---\n" + json.dumps(PICKER_TARGET) + "\n---\n# empty\n", encoding="utf-8")
    live_doc = deployment(
        "picker", "graybench-system", ["config", "hmac"], {"picker": [("hmac", "/h")]}
    )
    live = tmp_path / "live.json"
    live.write_text(json.dumps({"items": [live_doc]}), encoding="utf-8")
    assert (
        rg.main(
            ["drift", "--rendered", str(rendered), "--live", str(live), "--namespace", "graybench"]
        )
        == 0
    )
    ns, name, vols, patch = capsys.readouterr().out.rstrip("\n").split("\t")
    assert (ns, name, vols) == ("graybench-system", "picker", "hmac")
    assert json.loads(patch)["spec"]["template"]["spec"]["volumes"] == [
        {"name": "hmac", "$patch": "delete"}
    ]
