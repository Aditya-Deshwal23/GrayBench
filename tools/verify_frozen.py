#!/usr/bin/env python3
"""Verify every frozen file in the repository against its recorded SHA-256 (R1).

Standard library only. Run from anywhere as:  python3 -I tools/verify_frozen.py
Prints one line per check ("OK n/n" or the failing paths). Exit code 0 only if every check passes.

Checks:
  a) sim/PROVENANCE.json: exact sha256, or for "check": "prefix" the first <bytes> bytes;
  b) PREREG5_STAMP (22) and FREEZE5 (23): "gb5/X" -> sim/gb5/X, "frozen/X" -> sim/frozen/X;
  c) sim/frozen/FREEZE3_MANIFEST.json (17) and sim/frozen/PREREG4_STAMP.json (15);
  d) AUDIT6_STAMP (6) and AUDIT6_ADD1_STAMP (3), relative to sim/audit6
     (moved from evidence/audit6 in R3);
  e) AUDIT6 "frozen_manifests_sha256" (2) against sim/gb5.
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "sim"
EXPECTED_COUNTS = {
    "PREREG5_STAMP.json": 22,
    "FREEZE5_MANIFEST.json": 23,
    "FREEZE3_MANIFEST.json": 17,
    "PREREG4_STAMP.json": 15,
    "AUDIT6_STAMP.json": 6,
    "AUDIT6_ADD1_STAMP.json": 3,
}


def sha256(path, limit=None):
    digest = hashlib.sha256()
    remaining = limit
    with open(path, "rb") as f:
        while True:
            size = 1 << 20 if remaining is None else min(1 << 20, remaining)
            if size == 0:
                break
            chunk = f.read(size)
            if not chunk:
                break
            digest.update(chunk)
            if remaining is not None:
                remaining -= len(chunk)
    if remaining:  # file shorter than the recorded prefix
        return None
    return digest.hexdigest()


def matches(path, expected, limit=None):
    return path.is_file() and sha256(path, limit) == expected


def report(name, total, failures, note=""):
    if failures:
        print(f"FAIL {name}: {total - len(failures)}/{total}; failing: {', '.join(failures)}{note}")
        return False
    print(f"OK {total}/{total} {name}{note}")
    return True


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def guarded(label, check, *args):
    """Run one check; an unreadable or malformed manifest is a FAIL line, not a traceback."""
    try:
        return check(*args)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return report(label, 1, [f"cannot read manifest: {type(exc).__name__}: {exc}"])


def check_provenance():
    path = SIM / "PROVENANCE.json"
    if not path.is_file():
        return report("a) sim/PROVENANCE.json", 1, ["sim/PROVENANCE.json missing"])
    entries = load_json(path)
    failures = []
    for e in entries:
        limit = e["bytes"] if e.get("check") == "prefix" else None
        target = ROOT / e["repo_path"]
        ok = matches(target, e["sha256"], limit)
        if ok and limit is None and target.stat().st_size != e["bytes"]:
            ok = False
        if not ok:
            failures.append(e["repo_path"])
    prefix = sum(1 for e in entries if e.get("check") == "prefix")
    return report("a) sim/PROVENANCE.json", len(entries), failures, f" ({prefix} prefix checks)")


def check_manifest(label, manifest, resolve):
    if not manifest.is_file():
        return report(label, 1, [str(manifest.relative_to(ROOT)) + " missing"])
    hashes = load_json(manifest)["sha256"]
    failures = [key for key, value in hashes.items() if not matches(resolve(key), value)]
    expected = EXPECTED_COUNTS[manifest.name]
    if len(hashes) != expected:
        failures.append(f"entry count {len(hashes)} != {expected}")
    return report(label, len(hashes), failures)


def gb5_resolve(key):
    # "gb5/X" -> sim/gb5/X and "frozen/X" -> sim/frozen/X (the manifests' own layout).
    if key.startswith(("gb5/", "frozen/")):
        return SIM / key
    return SIM / "gb5" / key


def audit6_dir():
    # Since R3: sim/audit6 only; a leftover evidence/audit6 is a failure, not a fallback.
    return [p for p in (ROOT / "evidence" / "audit6", SIM / "audit6") if p.is_dir()]


def check_frozen_manifests(stamp):
    fm = load_json(stamp)["frozen_manifests_sha256"]
    failures = [k for k, v in fm.items() if not matches(SIM / "gb5" / k, v)]
    return report("e) AUDIT6 frozen_manifests_sha256 vs sim/gb5", len(fm), failures)


def main():
    results = [guarded("a) sim/PROVENANCE.json", check_provenance)]
    results.append(
        guarded(
            "b) PREREG5_STAMP",
            check_manifest,
            "b) PREREG5_STAMP",
            SIM / "gb5" / "PREREG5_STAMP.json",
            gb5_resolve,
        )
    )
    results.append(
        guarded(
            "b) FREEZE5_MANIFEST",
            check_manifest,
            "b) FREEZE5_MANIFEST",
            SIM / "gb5" / "FREEZE5_MANIFEST.json",
            gb5_resolve,
        )
    )
    frozen = SIM / "frozen"
    results.append(
        guarded(
            "c) FREEZE3_MANIFEST",
            check_manifest,
            "c) FREEZE3_MANIFEST",
            frozen / "FREEZE3_MANIFEST.json",
            lambda k: frozen / k,
        )
    )
    results.append(
        guarded(
            "c) PREREG4_STAMP",
            check_manifest,
            "c) PREREG4_STAMP",
            frozen / "PREREG4_STAMP.json",
            lambda k: frozen / k,
        )
    )

    dirs = audit6_dir()
    if dirs != [SIM / "audit6"]:
        found = ", ".join(str(d.relative_to(ROOT)) for d in dirs) or "neither"
        results.append(
            report(
                "d) audit6 folder",
                1,
                [f"expected sim/audit6 only; found {found}"],
            )
        )
        results.append(report("e) AUDIT6 frozen_manifests_sha256", 1, ["no unique audit6 folder"]))
    else:
        a6 = dirs[0]
        note = f" ({a6.relative_to(ROOT)})"
        for name in ("AUDIT6_STAMP.json", "AUDIT6_ADD1_STAMP.json"):
            label = f"d) {name[:-5]}{note}"
            results.append(
                guarded(label, check_manifest, label, a6 / name, lambda k, base=a6: base / k)
            )
        stamp = a6 / "AUDIT6_STAMP.json"
        if stamp.is_file():
            label = "e) AUDIT6 frozen_manifests_sha256 vs sim/gb5"
            results.append(guarded(label, check_frozen_manifests, stamp))
        else:
            results.append(
                report("e) AUDIT6 frozen_manifests_sha256", 1, ["AUDIT6_STAMP.json missing"])
            )

    ok = all(results)
    print("verify-frozen: ALL OK" if ok else "verify-frozen: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
