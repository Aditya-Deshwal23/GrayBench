"""Release guard for tools/deploy-testbed.sh and the P-M5.1 ITs (testbed operations only).

  release_guard.py lock --releases <helm list --all -o json file> --release <name>
                        --helm-running <0|1>
  release_guard.py drift --rendered <helm template file> --namespace <default namespace>
                         --live <kubectl get deploy -o json file> [--live …]
  release_guard.py deployed-values --root <repo>

Two failure modes seen on the Mac testbed (2026-12-10) that `helm upgrade` cannot leave by itself:

lock     An interrupted `helm upgrade` (Ctrl-C while --wait waits) leaves the newest revision
         pending-*, and every later upgrade fails with "another operation (install/upgrade/
         rollback) is in progress". Prints "ok <rev> <status>", "busy <rev> <status>" (a helm
         process for the release is still running: wait for it) or "stale <rev> <status>"
         (pending, no helm process: the caller deletes sh.helm.release.v1.<name>.v<rev>).
drift    After a failed upgrade, Helm 3 computes the next upgrade's patch against the last
         *deployed* revision, so a volume that only the failed revision added stays in the live
         Deployment. If its Secret is gone, every new pod waits for it and `helm upgrade --wait`
         times out. Prints one line per live Deployment with volumes the rendered target lacks:
         "<namespace>\t<name>\t<volume,…>\t<strategic merge patch JSON>"; the patch deletes
         those volumes and the mounts that use them. Nothing else is touched.
deployed-values
         The helm arguments of the current deploy record (.graybench-data/deploy-records/
         latest.json, D-058 (c)): "-f <values file>" per values file in helm order, plus the
         TESTBED_CALIBRATION override if the record has one; one argument per line. The ITs
         restore exactly what was deployed instead of the 8-CPU default profile.

Pure functions below; the CLI only reads files and prints. Run with the repo's .venv Python
(PyYAML).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from typing import Any

import yaml

RECORD = os.path.join(".graybench-data", "deploy-records", "latest.json")
CALIBRATION_KEYS = (
    "calibration.listBaseRows",
    "calibration.searchBaseIters",
    "calibration.depBaseDelayMs",
)


def lock_state(
    releases: list[dict[str, Any]], release: str, helm_running: bool
) -> tuple[str, int | None, str]:
    """("ok" | "busy" | "stale", newest revision or None, its status) of `release`."""
    for r in releases:
        if r.get("name") != release:
            continue
        status = str(r.get("status", ""))
        rev = int(r["revision"])
        if status.startswith("pending-"):
            return ("busy" if helm_running else "stale", rev, status)
        return ("ok", rev, status)
    return ("ok", None, "")


@dataclass(frozen=True)
class VolumePatch:
    namespace: str
    name: str
    volumes: tuple[str, ...]
    patch: dict[str, Any]


def _volume_names(pod_spec: dict[str, Any]) -> set[str]:
    return {v["name"] for v in pod_spec.get("volumes") or []}


def leftover_volume_patches(
    rendered: list[dict[str, Any] | None], live: list[dict[str, Any]], namespace: str
) -> list[VolumePatch]:
    """Patches that remove from each live Deployment the volumes its rendered target lacks."""
    want: dict[tuple[str, str], set[str]] = {}
    for doc in rendered:
        if not doc or doc.get("kind") != "Deployment":
            continue
        meta = doc["metadata"]
        want[(meta.get("namespace") or namespace, meta["name"])] = _volume_names(
            doc["spec"]["template"]["spec"]
        )
    out: list[VolumePatch] = []
    for item in live:
        meta = item["metadata"]
        key = (meta.get("namespace") or namespace, meta["name"])
        if key not in want:
            continue
        spec = item["spec"]["template"]["spec"]
        extra = sorted(_volume_names(spec) - want[key])
        if not extra:
            continue
        patch_spec: dict[str, Any] = {"volumes": [{"name": n, "$patch": "delete"} for n in extra]}
        for kind in ("initContainers", "containers"):
            containers = []
            for c in spec.get(kind) or []:
                mounts = [
                    {"mountPath": m["mountPath"], "$patch": "delete"}
                    for m in c.get("volumeMounts") or []
                    if m["name"] in extra
                ]
                if mounts:
                    containers.append({"name": c["name"], "volumeMounts": mounts})
            if containers:
                patch_spec[kind] = containers
        out.append(
            VolumePatch(key[0], key[1], tuple(extra), {"spec": {"template": {"spec": patch_spec}}})
        )
    return out


def deployed_values_args(record: dict[str, Any], root: str) -> list[str]:
    """Helm arguments that reproduce the values of a deploy record."""
    files = record.get("values_files") or []
    if not files:
        raise ValueError("deploy record lists no values files")
    args: list[str] = []
    for f in files:
        path = f["path"] if os.path.isabs(f["path"]) else os.path.join(root, f["path"])
        if not os.path.isfile(path):
            raise ValueError(f"values file of the deploy record is missing: {f['path']}")
        args += ["-f", path]
    calibration = (record.get("env_overrides") or {}).get("TESTBED_CALIBRATION", "")
    if calibration:
        parts = calibration.split()
        if len(parts) != len(CALIBRATION_KEYS) or not all(p.isdigit() for p in parts):
            raise ValueError(f"deploy record has a malformed TESTBED_CALIBRATION: {calibration!r}")
        for key, value in zip(CALIBRATION_KEYS, parts, strict=True):
            args += ["--set", f"{key}={value}"]
    return args


def _load_json(path: str) -> Any:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_lock = sub.add_parser("lock")
    p_lock.add_argument("--releases", required=True)
    p_lock.add_argument("--release", required=True)
    p_lock.add_argument("--helm-running", required=True, choices=("0", "1"))
    p_drift = sub.add_parser("drift")
    p_drift.add_argument("--rendered", required=True)
    p_drift.add_argument("--live", action="append", required=True)
    p_drift.add_argument("--namespace", required=True)
    p_vals = sub.add_parser("deployed-values")
    p_vals.add_argument("--root", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "lock":
        state, rev, status = lock_state(_load_json(a.releases), a.release, a.helm_running == "1")
        print(state, "-" if rev is None else rev, status or "-")
        return 0
    if a.cmd == "drift":
        with open(a.rendered, encoding="utf-8") as fh:
            rendered = list(yaml.safe_load_all(fh))
        live: list[dict[str, Any]] = []
        for path in a.live:
            live += _load_json(path).get("items") or []
        for p in leftover_volume_patches(rendered, live, a.namespace):
            patch = json.dumps(p.patch, separators=(",", ":"))
            print(f"{p.namespace}\t{p.name}\t{','.join(p.volumes)}\t{patch}")
        return 0
    path = os.path.join(a.root, RECORD)
    if not os.path.isfile(path):
        print(f"no deploy record ({RECORD}): run make deploy-testbed", file=sys.stderr)
        return 1
    try:
        args = deployed_values_args(_load_json(path), a.root)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print("\n".join(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
