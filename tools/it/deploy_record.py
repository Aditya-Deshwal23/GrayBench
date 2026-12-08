"""Deploy record (P-OPS1b, D-058 (c); deploy/TESTBED.md §13.8).

  deploy_record.py --root <repo> --profile <""|m4> --host <""|host> --calibration <""|"r i d">
                   [--experiment <""|name>]
                   --values <file> [--values …] --set-file <file> [--set-file …]
                   --image <name>=<ref file> [--image …] --helm-revision <n>

Called by tools/deploy-testbed.sh after a successful deploy. Writes
<root>/.graybench-data/deploy-records/deploy-<UTC>.json and the same content to latest.json
(git-ignored run data):

  {"format": "graybench-deploy-record v1", "time_utc", "t", "profile", "host", "experiment",
   "calibration_only": bool, "env_overrides": {"TESTBED_CALIBRATION": …} (only those set),
   "values_files": [{"path", "sha256"}…] (in helm order), "set_files": [{"path", "sha256"}…],
   "images": {name: {"ref", "id", "ref_file_mtime"}}, "git": {"head", "dirty"},
   "helm": {"release": "graybench", "revision"}, "host_facts": {…}}

"dirty" follows `git describe --dirty` (the image tag rule, Makefile `images`): tracked files
only. TESTBED_CALIBRATION marks the deploy "calibration-only" (D-058 (b)); host_admission.py
refuses such a record. "experiment" (P-M2.3b, D-064) names the tracked overlay
values-exp-<name>.yaml selected by TESTBED_EXPERIMENT ("" = none); it is a values file, listed
with its SHA-256 like the others, not an override. Standard library only (run with python3 -I).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import host_admission as ha  # noqa: E402

FORMAT = "graybench-deploy-record v1"
RECORD_DIR = ".graybench-data/deploy-records"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _rel(root: str, path: str) -> str:
    p = os.path.abspath(path)
    r = os.path.abspath(root)
    return os.path.relpath(p, r) if p.startswith(r + os.sep) else p


def build_record(
    *,
    root: str,
    profile: str,
    host: str,
    calibration: str,
    experiment: str = "",
    values_files: list[str],
    set_files: list[str],
    images: dict[str, dict[str, Any]],
    git_head: str,
    git_dirty: bool,
    helm_revision: int | None,
    host_facts: dict[str, Any],
    now: float,
) -> dict[str, Any]:
    overrides = {"TESTBED_CALIBRATION": calibration} if calibration else {}
    return {
        "format": FORMAT,
        "time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "t": now,
        "profile": profile,
        "host": host,
        "experiment": experiment,
        "calibration_only": bool(calibration),
        "env_overrides": overrides,
        "values_files": [{"path": _rel(root, f), "sha256": sha256_file(f)} for f in values_files],
        "set_files": [{"path": _rel(root, f), "sha256": sha256_file(f)} for f in set_files],
        "images": images,
        "git": {"head": git_head, "dirty": git_dirty},
        "helm": {"release": "graybench", "revision": helm_revision},
        "host_facts": host_facts,
    }


def read_ref(path: str) -> dict[str, Any]:
    """bin/image/<name>.ref ("<ref> <image id>") with its mtime (make images ran then)."""
    with open(path, encoding="utf-8") as fh:
        parts = fh.read().split()
    return {
        "ref": parts[0] if parts else "",
        "id": parts[1] if len(parts) > 1 else "",
        "ref_file_mtime": os.path.getmtime(path),
    }


def _git(root: str, *args: str) -> str:
    r = subprocess.run(
        ["git", "-C", root, *args], capture_output=True, text=True, timeout=30, check=True
    )
    return r.stdout.strip()


def write(root: str, rec: dict[str, Any]) -> str:
    d = os.path.join(root, RECORD_DIR)
    os.makedirs(d, exist_ok=True)
    stamp = rec["time_utc"].replace("-", "").replace(":", "").lower()
    path = os.path.join(d, f"deploy-{stamp}.json")
    text = json.dumps(rec, indent=1) + "\n"
    for p in (path, os.path.join(d, "latest.json")):
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--profile", default="")
    ap.add_argument("--host", default="")
    ap.add_argument("--calibration", default="")
    ap.add_argument("--experiment", default="")
    ap.add_argument("--values", action="append", default=[])
    ap.add_argument("--set-file", action="append", default=[])
    ap.add_argument("--image", action="append", default=[])
    ap.add_argument("--helm-revision", type=int, default=None)
    a = ap.parse_args()
    images = {}
    for spec in a.image:
        name, _, path = spec.partition("=")
        images[name] = read_ref(path)
    head = _git(a.root, "rev-parse", "HEAD")
    dirty = bool(_git(a.root, "status", "--porcelain", "--untracked-files=no"))
    rec = build_record(
        root=a.root,
        profile=a.profile,
        host=a.host,
        calibration=a.calibration,
        experiment=a.experiment,
        values_files=a.values,
        set_files=a.set_file,
        images=images,
        git_head=head,
        git_dirty=dirty,
        helm_revision=a.helm_revision,
        host_facts=ha.gather_host_facts(),
        now=time.time(),
    )
    path = write(a.root, rec)
    print(
        f"deploy record: {_rel(a.root, path)} (profile {a.profile or 'budget v2'}, host "
        f"{a.host or '-'}{', experiment ' + a.experiment if a.experiment else ''}"
        f"{', calibration-only' if rec['calibration_only'] else ''}, git "
        f"{head[:12]}{' dirty' if dirty else ''}, helm revision {a.helm_revision})"
    )


if __name__ == "__main__":
    main()
