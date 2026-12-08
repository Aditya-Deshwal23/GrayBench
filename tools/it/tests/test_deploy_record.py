"""Unit tests for tools/it/deploy_record.py (P-OPS1b, D-058 (c))."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import deploy_record as dr  # noqa: E402


def files(tmp_path: pathlib.Path) -> tuple[list[str], str, str]:
    chart = tmp_path / "deploy" / "helm" / "graybench"
    chart.mkdir(parents=True)
    vals = []
    for name, text in (
        ("values-testbed.yaml", "profile: testbed\n"),
        ("values-testbed-m4.yaml", "svc: {}\n"),
        ("values-host-cs-epyc7763.yaml", "calibration: {listBaseRows: 7000}\n"),
    ):
        (chart / name).write_text(text, encoding="utf-8")
        vals.append(str(chart / name))
    classes = tmp_path / "deploy" / "classes.yaml"
    classes.write_text("classes: []\n", encoding="utf-8")
    ref = tmp_path / "svc.ref"
    ref.write_text("graybench/svc:1653dbb39bc6 sha256:d8339ac7\n", encoding="utf-8")
    return vals, str(classes), str(ref)


def build(tmp_path: pathlib.Path, calibration: str = "", experiment: str = "") -> dict:
    vals, classes, ref = files(tmp_path)
    return dr.build_record(
        root=str(tmp_path),
        profile="m4",
        host="cs-epyc7763",
        calibration=calibration,
        experiment=experiment,
        values_files=vals,
        set_files=[classes],
        images={"svc": dr.read_ref(ref)},
        git_head="f" * 40,
        git_dirty=False,
        helm_revision=3,
        host_facts={"boot_id": "b1"},
        now=1_765_170_000.0,
    )


def test_record_fields(tmp_path: pathlib.Path) -> None:
    rec = build(tmp_path)
    assert rec["format"] == "graybench-deploy-record v1"
    assert rec["time_utc"] == "2025-12-08T05:00:00Z"
    assert (rec["profile"], rec["host"]) == ("m4", "cs-epyc7763")
    assert rec["calibration_only"] is False and rec["env_overrides"] == {}
    assert [v["path"] for v in rec["values_files"]] == [
        "deploy/helm/graybench/values-testbed.yaml",
        "deploy/helm/graybench/values-testbed-m4.yaml",
        "deploy/helm/graybench/values-host-cs-epyc7763.yaml",
    ]
    want = hashlib.sha256(b"calibration: {listBaseRows: 7000}\n").hexdigest()
    assert rec["values_files"][2]["sha256"] == want
    assert rec["set_files"][0]["path"] == "deploy/classes.yaml"
    svc = rec["images"]["svc"]
    assert (svc["ref"], svc["id"]) == ("graybench/svc:1653dbb39bc6", "sha256:d8339ac7")
    assert svc["ref_file_mtime"] > 0
    assert rec["git"] == {"head": "f" * 40, "dirty": False} and rec["helm"]["revision"] == 3


def test_calibration_marks_calibration_only(tmp_path: pathlib.Path) -> None:
    rec = build(tmp_path, calibration="7000 240000 257")
    assert rec["calibration_only"] is True
    assert rec["env_overrides"] == {"TESTBED_CALIBRATION": "7000 240000 257"}


def test_write_keeps_history_and_latest(tmp_path: pathlib.Path) -> None:
    rec = build(tmp_path)
    path = dr.write(str(tmp_path), rec)
    assert pathlib.Path(path).name == "deploy-20251208t050000z.json"
    latest = tmp_path / ".graybench-data" / "deploy-records" / "latest.json"
    assert json.loads(latest.read_text(encoding="utf-8")) == rec
    assert json.loads(pathlib.Path(path).read_text(encoding="utf-8")) == rec


def test_experiment_overlay_is_not_an_override(tmp_path: pathlib.Path) -> None:
    rec = build(tmp_path, experiment="b0")  # P-M2.3b, D-064
    assert rec["experiment"] == "b0"
    assert rec["calibration_only"] is False and rec["env_overrides"] == {}
    (tmp_path / "plain").mkdir()
    assert build(tmp_path / "plain")["experiment"] == ""
