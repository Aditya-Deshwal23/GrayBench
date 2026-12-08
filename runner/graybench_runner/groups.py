"""Seed groups: per-seed run blocks, order rules, segments and the plan file (P-M2.3b, D-064).

An experiment may declare `groups` instead of a single `seeds` list. Each group is a seed set with
the runs every seed gets (arm × scenario pairs, declared order), an order rule and a segment:

  groups:
    - name: pairs-1
      segment: 2
      seeds: {registry_block: "90000-90009", list: [90000, 90001]}
      order: b0-paired
      runs:
        - {arm: baseline, scenario: healthy}
        - {arm: fault, scenario: f_cpu}

Order rules (per seed; the seed is the RNG seed):
  declared         the runs as listed;
  b0-paired        the first listed run first, then the others shuffled with the seed;
  counterbalanced  exactly two runs: even seeds as listed, odd seeds reversed.
The shuffle is a Fisher–Yates that draws only `random.Random(seed).random()`:
j = floor(random() × (i + 1)) for i = n − 1 … 1. `random.shuffle` is not used because its
algorithm may change between Python versions; `random()` and integer seeding do not.

Groups run in declared order, seeds in list order; segments are numbered from 1, never decrease
along the groups and have no gaps. The plan file (`plan.tsv`: position, segment, group, seed, arm,
scenario) is written by `graybench run <dir> --dry-run` and hashed by FREEZE.json; freeze and
verify regenerate it and refuse a file that differs byte for byte.
"""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

ORDERS = frozenset({"declared", "b0-paired", "counterbalanced"})
PLAN_FILE = "plan.tsv"
PLAN_HEADER = ("position", "segment", "group", "seed", "arm", "scenario")


class GroupError(ValueError):
    """The groups section is invalid."""


@dataclass(frozen=True)
class PlanEntry:
    position: int
    segment: int
    group: str
    seed: int
    arm: str
    scenario: str


def stable_shuffle(items: Sequence[object], seed: int) -> list[object]:
    """Fisher–Yates with random.Random(seed).random() only (stable across Python versions)."""
    out = list(items)
    rng = random.Random(seed)
    for i in range(len(out) - 1, 0, -1):
        j = int(rng.random() * (i + 1))
        out[i], out[j] = out[j], out[i]
    return out


def ordered_runs(runs: Sequence[tuple[str, str]], order: str, seed: int) -> list[tuple[str, str]]:
    if order == "declared":
        return list(runs)
    if order == "b0-paired":
        rest = stable_shuffle(runs[1:], seed)
        return [runs[0], *(r for r in rest if isinstance(r, tuple))]
    if order == "counterbalanced":
        return list(runs) if seed % 2 == 0 else list(reversed(runs))
    raise GroupError(f"unknown order rule {order!r}")


def _groups(experiment: Mapping[str, object]) -> list[Mapping[str, object]]:
    groups = experiment.get("groups")
    if not isinstance(groups, list) or not all(isinstance(g, dict) for g in groups):
        raise GroupError("groups: expected a list of mappings")
    return groups


def _runs(group: Mapping[str, object]) -> list[tuple[str, str]]:
    runs = group.get("runs")
    if not isinstance(runs, list):
        raise GroupError("runs: expected a list")
    out = []
    for r in runs:
        if not isinstance(r, dict):
            raise GroupError("runs: expected mappings")
        out.append((str(r["arm"]), str(r["scenario"])))
    return out


def plan_entries(experiment: Mapping[str, object]) -> list[PlanEntry]:
    """The full ordered plan of a validated experiment with groups."""
    out: list[PlanEntry] = []
    for g in _groups(experiment):
        seeds = g.get("seeds")
        if not isinstance(seeds, dict) or not isinstance(seeds.get("list"), list):
            raise GroupError("seeds: invalid validated value")
        runs = _runs(g)
        for seed in seeds["list"]:
            for arm, scenario in ordered_runs(runs, str(g["order"]), int(seed)):
                out.append(
                    PlanEntry(
                        len(out) + 1,
                        int(str(g["segment"])),
                        str(g["name"]),
                        int(seed),
                        arm,
                        scenario,
                    )
                )
    return out


def plan_tsv(entries: Sequence[PlanEntry]) -> str:
    lines = ["\t".join(PLAN_HEADER)]
    lines += [
        f"{e.position}\t{e.segment}\t{e.group}\t{e.seed}\t{e.arm}\t{e.scenario}" for e in entries
    ]
    return "\n".join(lines) + "\n"


def segment_summary(
    entries: Sequence[PlanEntry], run_s: float, idle_s: float, overhead_s: float = 0.0
) -> list[dict[str, object]]:
    """Per segment: runs, groups, seeds and the time estimate (runs × run_s + (runs − 1) × idle_s,
    plus runs × overhead_s when given)."""
    segs: dict[int, list[PlanEntry]] = {}
    for e in entries:
        segs.setdefault(e.segment, []).append(e)
    out = []
    for k in sorted(segs):
        es = segs[k]
        n = len(es)
        load = n * run_s + max(0, n - 1) * idle_s
        out.append(
            {
                "segment": k,
                "runs": n,
                "groups": list(dict.fromkeys(e.group for e in es)),
                "seeds": list(dict.fromkeys(e.seed for e in es)),
                "load_idle_s": load,
                "estimate_s": load + n * overhead_s,
            }
        )
    return out
