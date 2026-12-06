"""SYNTHETIC repository trees for tests (never real data; every file says so)."""

from __future__ import annotations

import json
from pathlib import Path

REGISTRY = """# SYNTHETIC seed registry (test only)

| Range | Use | Source | Registered |
|---|---|---|---|
| 99000–99099 | SYNTHETIC test block | console/api/tests/synthetic.py | 2026-12-06 |
"""

SPEC = """id: synth
kind: {kind}
prereg: experiments/synth/prereg.md
classes: deploy/classes.yaml
topology:
  gateways: 1
  envoy_replicas: 1
  svc_replicas: 1
  shares:
    envoy-0: 1.0
arms:
  baseline:
    manifests: null
    params: {{}}
scenarios:
  healthy:
    load:
      phases:
        - start_s: 0
          rate_per_s: 1
    faults: []
seeds:
  registry_block: "99000-99099"
  list:
{seeds}
run:
  warmup_s: 1
  measure_s: 1
  cooldown_s: 0
order: declared
analysis:
  script: SYNTHETIC/none.py
  config: SYNTHETIC/none.json
"""


def write_experiment(root: Path, kind: str, seeds: list[int], ok_seeds: list[int]) -> Path:
    """A SYNTHETIC runner-format experiment 'synth' with one state row per finished seed."""
    (root / "experiments").mkdir(parents=True, exist_ok=True)
    (root / "experiments" / "SEED_REGISTRY.md").write_text(REGISTRY, encoding="utf-8")
    folder = root / "experiments" / "synth"
    (folder / "raw").mkdir(parents=True, exist_ok=True)
    (folder / "prereg.md").write_text(
        "# SYNTHETIC prereg (test only)\n\n## 10. Deviations\n\nNone (SYNTHETIC).\n",
        encoding="utf-8",
    )
    lines = "\n".join(f"    - {s}" for s in seeds)
    (folder / "experiment.yaml").write_text(SPEC.format(kind=kind, seeds=lines), encoding="utf-8")
    rows = [
        {
            "scenario": "healthy",
            "arm": "baseline",
            "seed": s,
            "run_id": f"synth-healthy-baseline-{s}-a1",
            "idle_run_id": f"idle-synth-healthy-baseline-{s}-a1",
            "status": "ok",
            "failure_reason": None,
        }
        for s in ok_seeds
    ]
    (folder / "raw" / "state.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    (folder / "raw" / "manifest.json").write_text("{}\n", encoding="utf-8")
    return folder
