from pathlib import Path

import pytest
from graybench_runner import spec

REGISTRY = (
    "| Range | Use | Source | Registered |\n"
    "|---|---|---|---|\n"
    "| 91200–91299 | smoke | test | today |\n"
)
VALID = """\
id: smoke
kind: smoke
classes: deploy/classes.yaml
topology:
  gateways: 1
  envoy_replicas: 1
  svc_replicas: 1
  shares: {gw0: 1.0}
arms:
  baseline:
    manifests: null
    params: {}
scenarios:
  healthy:
    load:
      phases:
        - {start_s: 0, rate_per_s: 1}
    faults: []
seeds:
  registry_block: 91200–91299
  list: [91200]
run: {warmup_s: 0, measure_s: 1, cooldown_s: 0}
order: declared
analysis: {script: analyze.py, config: config.json}
"""


def parse(source: str, tmp_path: Path) -> dict[str, object]:
    registry = tmp_path / "SEED_REGISTRY.md"
    registry.write_text(REGISTRY, encoding="utf-8")
    return spec.parse(source, registry)


def test_smoke_spec_is_valid_without_prereg(tmp_path: Path) -> None:
    parsed = parse(VALID, tmp_path)
    assert parsed["kind"] == "smoke"


def test_load_reads_and_validates_a_spec_file(tmp_path: Path) -> None:
    experiment = tmp_path / "experiment.yaml"
    experiment.write_text(VALID, encoding="utf-8")
    registry = tmp_path / "SEED_REGISTRY.md"
    registry.write_text(REGISTRY, encoding="utf-8")
    assert spec.load(experiment, registry)["id"] == "smoke"


def test_load_surfaces_missing_spec_file(tmp_path: Path) -> None:
    with pytest.raises(spec.ExperimentSpecError, match="missing.yaml"):
        spec.load(tmp_path / "missing.yaml")


def test_non_smoke_requires_prereg(tmp_path: Path) -> None:
    with pytest.raises(spec.ExperimentSpecError, match="required unless kind is smoke"):
        parse(VALID.replace("kind: smoke", "kind: realism"), tmp_path)


def test_unknown_nested_key_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(spec.ExperimentSpecError, match="topology.extra: unknown key"):
        parse(VALID.replace("  gateways: 1", "  gateways: 1\n  extra: true"), tmp_path)


def test_fault_requires_one_pod_selector_and_known_type(tmp_path: Path) -> None:
    fault = (
        "      - {fault: F-CPU, pod_index: 0, start_s: 0, "
        "ramp_ms: 0, duration_s: 1, params_ref: cpu}\n"
    )
    source = VALID.replace("    faults: []", "    faults:\n" + fault.rstrip())
    assert parse(source, tmp_path)["kind"] == "smoke"
    ambiguous = source.replace("pod_index: 0", "pod_index: 0, pod_index_seed: 91200")
    with pytest.raises(spec.ExperimentSpecError, match="exactly one"):
        parse(ambiguous, tmp_path)
    unknown = source.replace("F-CPU", "F-UNKNOWN")
    with pytest.raises(spec.ExperimentSpecError, match="unknown fault type"):
        parse(unknown, tmp_path)


def test_fault_lead_and_lag_are_optional_nonnegative_seconds(tmp_path: Path) -> None:
    fault = (
        "      - {fault: F-CPU, pod_index: 0, start_s: 20, ramp_ms: 0, "
        "duration_s: 20, params_ref: cpu}\n"
    )
    source = VALID.replace("    faults: []", "    faults:\n" + fault.rstrip())
    parsed = parse(source, tmp_path)
    scenario = parsed["scenarios"]["healthy"]
    assert scenario["faults"][0]["start_s"] == 20
    with pytest.raises(
        spec.ExperimentSpecError, match="faults\\[0\\]\\.lead_s: must be non-negative"
    ):
        parse(source.replace("params_ref: cpu", "params_ref: cpu, lead_s: -0.1"), tmp_path)
    with pytest.raises(
        spec.ExperimentSpecError, match="faults\\[0\\]\\.lag_s: must be non-negative"
    ):
        parse(source.replace("params_ref: cpu", "params_ref: cpu, lag_s: -0.1"), tmp_path)


def test_seed_block_must_be_registered_and_contain_each_seed(tmp_path: Path) -> None:
    with pytest.raises(spec.ExperimentSpecError, match="is not registered"):
        parse(VALID.replace("91200–91299", "91300–91399"), tmp_path)
    with pytest.raises(spec.ExperimentSpecError, match="outside registered block"):
        parse(VALID.replace("list: [91200]", "list: [91299, 91300]"), tmp_path)
