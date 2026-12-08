"""Seed groups, order rules, segments and the plan file (P-M2.3b, D-064)."""

from __future__ import annotations

import random
from pathlib import Path

import pytest
from graybench_runner import groups, orchestrate, spec

REGISTRY = (
    "| Range | Use | Source | Registered |\n"
    "|---|---|---|---|\n"
    "| 90000–90009 | pairs | test | today |\n"
    "| 90100–90109 | aa | test | today |\n"
)
HEAD = """\
id: b0
kind: realism
prereg: prereg.md
classes: deploy/classes.yaml
topology:
  gateways: 1
  envoy_replicas: 1
  svc_replicas: 1
  shares: {gw0: 1.0}
arms:
  baseline: {manifests: null, params: {}}
  fault: {manifests: null, params: {dep: {base_delay_ms: 257}}}
  aa_a: {manifests: null, params: {}}
  aa_b: {manifests: null, params: {}}
scenarios:
  healthy:
    load: {phases: [{start_s: 0, rate_per_s: 55}]}
    faults: []
  f_cpu:
    load: {phases: [{start_s: 0, rate_per_s: 55}]}
    faults:
      - {fault: F-CPU, pod_index: 1, start_s: 60, ramp_ms: 300, duration_s: 180,
         params_ref: dep, lead_s: 1, lag_s: 6}
  f_dep:
    load: {phases: [{start_s: 0, rate_per_s: 55}]}
    faults:
      - {fault: F-DEP, pod_index: 2, start_s: 60, ramp_ms: 300, duration_s: 180,
         params_ref: dep, lead_s: 1, lag_s: 6}
run: {warmup_s: 60, measure_s: 180, cooldown_s: 7, idle_s: 30}
analysis: {script: analyze.py, config: config.json}
"""
GROUPS = """\
order: groups
groups:
  - name: aa
    segment: 1
    seeds: {registry_block: 90100–90109, list: [90100, 90101]}
    order: counterbalanced
    runs:
      - {arm: aa_a, scenario: healthy}
      - {arm: aa_b, scenario: healthy}
  - name: pairs
    segment: 2
    seeds: {registry_block: 90000–90009, list: [90000, 90001]}
    order: b0-paired
    runs:
      - {arm: baseline, scenario: healthy}
      - {arm: fault, scenario: f_cpu}
      - {arm: fault, scenario: f_dep}
"""


def parse(source: str, tmp_path: Path) -> dict[str, object]:
    registry = tmp_path / "SEED_REGISTRY.md"
    registry.write_text(REGISTRY, encoding="utf-8")
    return spec.parse(source, registry)


def test_stable_shuffle_is_a_seeded_fisher_yates_on_random_only() -> None:
    items = ["a", "b", "c", "d", "e", "f"]
    out = groups.stable_shuffle(items, 90000)
    assert sorted(out) == items and out == groups.stable_shuffle(items, 90000)
    # reference: the same algorithm written out
    ref, rng = list(items), random.Random(90000)
    for i in range(5, 0, -1):
        j = int(rng.random() * (i + 1))
        ref[i], ref[j] = ref[j], ref[i]
    assert out == ref
    assert groups.stable_shuffle(items, 90001) != out  # another seed, another order (here)
    assert groups.stable_shuffle([], 1) == [] and groups.stable_shuffle(["x"], 1) == ["x"]


def test_order_rules() -> None:
    runs = [("baseline", "healthy"), ("fault", "f1"), ("fault", "f2"), ("fault", "f3")]
    paired = groups.ordered_runs(runs, "b0-paired", 90003)
    assert paired[0] == ("baseline", "healthy") and sorted(paired[1:]) == sorted(runs[1:])
    assert paired[1:] == groups.stable_shuffle(runs[1:], 90003)
    two = [("aa_a", "healthy"), ("aa_b", "healthy")]
    assert groups.ordered_runs(two, "counterbalanced", 90100) == two
    assert groups.ordered_runs(two, "counterbalanced", 90101) == two[::-1]
    assert groups.ordered_runs(runs, "declared", 5) == runs
    with pytest.raises(groups.GroupError):
        groups.ordered_runs(runs, "random", 1)


def test_plan_entries_tsv_and_segments(tmp_path: Path) -> None:
    parsed = parse(HEAD + GROUPS, tmp_path)
    entries = groups.plan_entries(parsed)
    assert [e.position for e in entries] == list(range(1, 11))
    assert [(e.seed, e.arm) for e in entries[:4]] == [
        (90100, "aa_a"),
        (90100, "aa_b"),
        (90101, "aa_b"),
        (90101, "aa_a"),
    ]
    assert [e.arm for e in entries[4:]].count("baseline") == 2
    assert entries[4].arm == "baseline" and entries[7].arm == "baseline"
    keys = orchestrate.plan(parsed)
    assert keys == tuple(orchestrate.RunKey(e.scenario, e.arm, e.seed) for e in entries)
    text = groups.plan_tsv(entries)
    assert text.splitlines()[0] == "position\tsegment\tgroup\tseed\tarm\tscenario"
    assert text.splitlines()[1] == "1\t1\taa\t90100\taa_a\thealthy" and text.endswith("\n")
    seg = groups.segment_summary(entries, run_s=247, idle_s=30, overhead_s=20)
    assert [(s["segment"], s["runs"]) for s in seg] == [(1, 4), (2, 6)]
    assert seg[0]["load_idle_s"] == 4 * 247 + 3 * 30
    assert seg[1]["estimate_s"] == 6 * 247 + 5 * 30 + 6 * 20
    assert seg[1]["seeds"] == [90000, 90001] and seg[0]["groups"] == ["aa"]


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (("order: groups", "order: declared"), "order: must be 'groups'"),
        (("order: counterbalanced", "order: random"), "order: unknown"),
        (("      - {arm: fault, scenario: f_dep}\n", ""), None),  # still valid: 2 runs
        (("{arm: aa_b, scenario: healthy}", "{arm: aa_c, scenario: healthy}"), "unknown arm"),
        (("{arm: fault, scenario: f_dep}", "{arm: fault, scenario: f_mem}"), "unknown scenario"),
        (("segment: 2", "segment: 3"), "segments"),
        (("segment: 1", "segment: 2"), "segments"),
        (("list: [90000, 90001]", "list: [90100, 90001]"), "outside registered block"),
        (("{arm: fault, scenario: f_dep}", "{arm: fault, scenario: f_cpu}"), "duplicate run"),
        (("name: pairs", "name: aa"), "duplicate group name"),
    ],
)
def test_group_validation(tmp_path: Path, change: tuple[str, str], message: str | None) -> None:
    source = HEAD + GROUPS.replace(*change, 1)
    if message is None:
        parse(source, tmp_path)
        return
    with pytest.raises(spec.ExperimentSpecError, match=message):
        parse(source, tmp_path)


def test_counterbalanced_needs_exactly_two_runs(tmp_path: Path) -> None:
    source = HEAD + GROUPS.replace(
        "      - {arm: aa_b, scenario: healthy}\n",
        "      - {arm: aa_b, scenario: healthy}\n      - {arm: baseline, scenario: healthy}\n",
        1,
    )
    with pytest.raises(spec.ExperimentSpecError, match="exactly two runs"):
        parse(source, tmp_path)


def test_seeds_and_groups_are_exclusive(tmp_path: Path) -> None:
    both = HEAD + GROUPS + "seeds: {registry_block: 90000–90009, list: [90000]}\n"
    with pytest.raises(spec.ExperimentSpecError, match="exactly one of seeds or groups"):
        parse(both, tmp_path)
    neither = HEAD + "order: declared\n"
    with pytest.raises(spec.ExperimentSpecError, match="exactly one of seeds or groups"):
        parse(neither, tmp_path)


def test_idle_s_must_be_non_negative(tmp_path: Path) -> None:
    with pytest.raises(spec.ExperimentSpecError, match="run.idle_s"):
        parse(HEAD.replace("idle_s: 30", "idle_s: -1") + GROUPS, tmp_path)


def test_group_experiments_only_dry_run_until_p_m2_3c(tmp_path: Path) -> None:
    parsed = parse(HEAD + GROUPS, tmp_path)
    assert len(orchestrate.run(parsed, tmp_path, backend=None, dry_run=True)) == 10  # type: ignore[arg-type]
    with pytest.raises(orchestrate.OrchestrationError, match="P-M2.3c"):
        orchestrate.run(parsed, tmp_path, backend=None)  # type: ignore[arg-type]


def test_freeze_requires_and_hashes_the_plan_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import subprocess

    from graybench_runner import freeze

    from tests.test_freeze import FakeKubectl, _repository

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

    repo = _repository(tmp_path)
    exp = repo / "experiments" / "demo"
    (repo / "experiments" / "SEED_REGISTRY.md").write_text(REGISTRY, encoding="utf-8")
    source = (exp / "experiment.yaml").read_text(encoding="utf-8")
    head, _, tail = source.partition("seeds:\n")
    run_line = next(line for line in tail.splitlines(keepends=True) if line.startswith("run:"))
    tail = run_line + tail.split("order: declared\n", 1)[1]
    group = (
        "order: groups\ngroups:\n  - name: aa\n    segment: 1\n"
        "    seeds: {registry_block: 90100–90109, list: [90100, 90101]}\n"
        "    order: counterbalanced\n    runs:\n"
        "      - {arm: baseline, scenario: healthy}\n      - {arm: aa_b, scenario: healthy}\n"
    )
    head = head.replace(
        "    params: {}\n", "    params: {}\n  aa_b:\n    manifests: null\n    params: {}\n", 1
    )
    (exp / "experiment.yaml").write_text(head + group + tail, encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "groups")
    monkeypatch.setattr(freeze, "_tool_versions", lambda _root: ["python 3.13"])
    client = FakeKubectl()
    with pytest.raises(freeze.FreezeError, match="plan"):
        freeze.freeze("experiments/demo", repo_root=repo, kubectl=client)
    parsed = spec.load(exp / "experiment.yaml", repo / "experiments" / "SEED_REGISTRY.md")
    text = groups.plan_tsv(groups.plan_entries(parsed))
    assert text.splitlines()[1:] == [
        "1\t1\taa\t90100\tbaseline\thealthy",
        "2\t1\taa\t90100\taa_b\thealthy",
        "3\t1\taa\t90101\taa_b\thealthy",
        "4\t1\taa\t90101\tbaseline\thealthy",
    ]
    (exp / groups.PLAN_FILE).write_text(text, encoding="utf-8")
    git("add", ".")
    git("commit", "-m", "plan")
    path = freeze.freeze("experiments/demo", repo_root=repo, kubectl=client)
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot["files"]["plan"]["path"] == "experiments/demo/plan.tsv"
    freeze.verify("experiments/demo", repo_root=repo, kubectl=client)
    (exp / groups.PLAN_FILE).write_text(text.replace("aa_b", "aa_c", 1), encoding="utf-8")
    with pytest.raises(freeze.FreezeError):
        freeze.verify("experiments/demo", repo_root=repo, kubectl=client)
