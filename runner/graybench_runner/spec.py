"""Strict validation for experiment.yaml files."""

from __future__ import annotations

import math
import re
from pathlib import Path

from graybench_runner import groups, seeds
from graybench_runner.strict_yaml import StrictYAMLError, parse_tree

KINDS = frozenset(
    {"smoke", "realism", "aa", "calibration", "validation", "confirmatory", "c0", "ha", "other"}
)
FAULT_TYPES = frozenset({"F-CPU", "F-POOL", "F-LOCK", "F-DEP", "F-CACHE", "F-MEM"})
_RANGE = re.compile(r"([0-9]+)\s*[-–—]\s*([0-9]+)")


class ExperimentSpecError(ValueError):
    """The experiment specification is invalid."""


def _object(
    value: object,
    where: str,
    required: set[str],
    optional: set[str] | frozenset[str] = frozenset(),
) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ExperimentSpecError(f"{where}: expected a mapping")
    out: dict[str, object] = {}
    allowed = required | optional
    for key, item in value.items():
        if not isinstance(key, str):
            raise ExperimentSpecError(f"{where}: keys must be strings")
        if key not in allowed:
            raise ExperimentSpecError(f"{where}.{key}: unknown key")
        out[key] = item
    missing = required - out.keys()
    if missing:
        raise ExperimentSpecError(f"{where}: missing required key(s): {', '.join(sorted(missing))}")
    return out


def _string(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ExperimentSpecError(f"{where}: expected a non-empty string")
    return value


def _number(value: object, where: str, *, integer: bool = False) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExperimentSpecError(f"{where}: expected {'an integer' if integer else 'a number'}")
    if not math.isfinite(value) or (integer and not isinstance(value, int)):
        raise ExperimentSpecError(
            f"{where}: expected a finite {'integer' if integer else 'number'}"
        )
    return value


def _integer(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ExperimentSpecError(f"{where}: expected an integer")
    return value


def _sequence(value: object, where: str) -> list[object]:
    if not isinstance(value, list):
        raise ExperimentSpecError(f"{where}: expected a list")
    return value


def _mapping(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ExperimentSpecError(f"{where}: expected a mapping")
    if not all(isinstance(key, str) for key in value):
        raise ExperimentSpecError(f"{where}: keys must be strings")
    return {key: item for key, item in value.items()}


def _nonnegative(value: object, where: str, *, integer: bool = False) -> int | float:
    number = _number(value, where, integer=integer)
    if number < 0:
        raise ExperimentSpecError(f"{where}: must be non-negative")
    return number


def _validate_load(value: object, where: str) -> None:
    load = _object(value, where, {"phases"})
    phases = _sequence(load["phases"], f"{where}.phases")
    if not phases:
        raise ExperimentSpecError(f"{where}.phases: must not be empty")
    for index, phase in enumerate(phases):
        at = f"{where}.phases[{index}]"
        item = _object(phase, at, {"start_s", "rate_per_s"})
        _nonnegative(item["start_s"], f"{at}.start_s")
        _nonnegative(item["rate_per_s"], f"{at}.rate_per_s")


def _validate_faults(value: object, where: str) -> None:
    for index, fault in enumerate(_sequence(value, where)):
        at = f"{where}[{index}]"
        item = _object(
            fault,
            at,
            {"fault", "start_s", "ramp_ms", "duration_s", "params_ref"},
            {"pod_index", "pod_index_seed", "lead_s", "lag_s"},
        )
        if ("pod_index" in item) == ("pod_index_seed" in item):
            raise ExperimentSpecError(f"{at}: specify exactly one of pod_index or pod_index_seed")
        fault_type = _string(item["fault"], f"{at}.fault")
        if fault_type not in FAULT_TYPES:
            raise ExperimentSpecError(f"{at}.fault: unknown fault type {fault_type!r}")
        if "pod_index" in item:
            _nonnegative(item["pod_index"], f"{at}.pod_index", integer=True)
        if "pod_index_seed" in item:
            _nonnegative(item["pod_index_seed"], f"{at}.pod_index_seed", integer=True)
        _nonnegative(item["start_s"], f"{at}.start_s")
        for key in ("lead_s", "lag_s"):
            if key in item:
                _nonnegative(item[key], f"{at}.{key}")
        _nonnegative(item["ramp_ms"], f"{at}.ramp_ms", integer=True)
        if _number(item["duration_s"], f"{at}.duration_s") <= 0:
            raise ExperimentSpecError(f"{at}.duration_s: must be positive")
        _string(item["params_ref"], f"{at}.params_ref")


def _validate_fault_windows(scenarios: dict[str, object], load_duration_s: float) -> None:
    """Validate fault windows against total run duration.

    A window is [start_s - lead_s, start_s + duration_s + lag_s]. The only declared
    load end is warmup_s + measure_s + cooldown_s.
    """
    for scenario_name, scenario in scenarios.items():
        if not isinstance(scenario, dict) or not isinstance(scenario.get("faults"), list):
            raise ExperimentSpecError(f"scenarios.{scenario_name}: invalid validated faults")
        previous_start_s: float | None = None
        previous_end_s: float | None = None
        for index, fault in enumerate(scenario["faults"]):
            if not isinstance(fault, dict):
                raise ExperimentSpecError(
                    f"scenarios.{scenario_name}.faults[{index}]: invalid validated fault"
                )
            at = f"scenarios.{scenario_name}.faults[{index}]"
            start_s = float(fault["start_s"]) - float(fault.get("lead_s", 0))
            end_s = (
                float(fault["start_s"]) + float(fault["duration_s"]) + float(fault.get("lag_s", 0))
            )
            if start_s < 0:
                raise ExperimentSpecError(f"{at}: fault window starts before load")
            if previous_start_s is not None and start_s < previous_start_s:
                raise ExperimentSpecError(f"{at}: fault windows are unordered")
            if previous_end_s is not None and start_s < previous_end_s:
                raise ExperimentSpecError(f"{at}: fault window overlaps the preceding fault")
            if end_s > load_duration_s:
                raise ExperimentSpecError(f"{at}: fault window ends after the run load duration")
            previous_start_s, previous_end_s = start_s, end_s


def _registered_block(value: object, blocks: tuple[seeds.SeedBlock, ...]) -> seeds.SeedBlock:
    text = _string(value, "seeds.registry_block")
    match = _RANGE.fullmatch(text)
    if match is None:
        raise ExperimentSpecError("seeds.registry_block: expected a registered start-end range")
    block = seeds.SeedBlock(int(match[1]), int(match[2]))
    if block not in blocks:
        raise ExperimentSpecError(f"seeds.registry_block: {block} is not registered")
    return block


def _seed_list(value: object, where: str, registered: tuple[seeds.SeedBlock, ...]) -> list[int]:
    seed_spec = _object(value, where, {"registry_block", "list"})
    block = _registered_block(seed_spec["registry_block"], registered)
    seed_list = _sequence(seed_spec["list"], f"{where}.list")
    if not seed_list:
        raise ExperimentSpecError(f"{where}.list: must not be empty")
    seen: set[int] = set()
    for index, value_ in enumerate(seed_list):
        seed = _integer(value_, f"{where}.list[{index}]")
        if not block.contains(seed):
            raise ExperimentSpecError(
                f"{where}.list[{index}]: {seed} is outside registered block {block}"
            )
        if seed in seen:
            raise ExperimentSpecError(f"{where}.list[{index}]: duplicate seed {seed}")
        seen.add(seed)
    return [int(x) for x in seed_list if isinstance(x, int)]


def _validate_groups(
    value: object,
    arms: dict[str, object],
    scenarios: dict[str, object],
    registered: tuple[seeds.SeedBlock, ...],
) -> None:
    """Seed groups (P-M2.3b, D-064; graybench_runner.groups)."""
    items = _sequence(value, "groups")
    if not items:
        raise ExperimentSpecError("groups: must not be empty")
    names: set[str] = set()
    keys: set[tuple[str, str, int]] = set()
    previous_segment = 0
    for index, group in enumerate(items):
        at = f"groups[{index}]"
        item = _object(group, at, {"name", "segment", "seeds", "order", "runs"})
        name = _string(item["name"], f"{at}.name")
        if name in names:
            raise ExperimentSpecError(f"{at}.name: duplicate group name {name!r}")
        names.add(name)
        segment = _integer(item["segment"], f"{at}.segment")
        if segment not in {previous_segment, previous_segment + 1} or segment < 1:
            raise ExperimentSpecError(
                f"{at}.segment: segments start at 1, never decrease and have no gaps "
                f"(previous {previous_segment}, got {segment})"
            )
        previous_segment = segment
        order = _string(item["order"], f"{at}.order")
        if order not in groups.ORDERS:
            raise ExperimentSpecError(
                f"{at}.order: unknown order rule {order!r} (one of {sorted(groups.ORDERS)})"
            )
        runs = _sequence(item["runs"], f"{at}.runs")
        if not runs:
            raise ExperimentSpecError(f"{at}.runs: must not be empty")
        if order == "counterbalanced" and len(runs) != 2:
            raise ExperimentSpecError(f"{at}: order counterbalanced needs exactly two runs")
        if order == "b0-paired" and len(runs) < 2:
            raise ExperimentSpecError(f"{at}: order b0-paired needs at least two runs")
        pairs: list[tuple[str, str]] = []
        for run_index, run in enumerate(runs):
            r_at = f"{at}.runs[{run_index}]"
            r = _object(run, r_at, {"arm", "scenario"})
            arm = _string(r["arm"], f"{r_at}.arm")
            scenario = _string(r["scenario"], f"{r_at}.scenario")
            if arm not in arms:
                raise ExperimentSpecError(f"{r_at}.arm: unknown arm {arm!r}")
            if scenario not in scenarios:
                raise ExperimentSpecError(f"{r_at}.scenario: unknown scenario {scenario!r}")
            pairs.append((arm, scenario))
        for seed in _seed_list(item["seeds"], f"{at}.seeds", registered):
            for arm, scenario in pairs:
                key = (scenario, arm, seed)
                if key in keys:
                    raise ExperimentSpecError(f"{at}: duplicate run {scenario}/{arm}/{seed}")
                keys.add(key)


def parse(
    data: bytes | str, registry_path: str | Path = seeds.DEFAULT_REGISTRY
) -> dict[str, object]:
    """Parse and validate one experiment specification, including its registered seed block."""
    try:
        tree = parse_tree(data)
    except StrictYAMLError as error:
        raise ExperimentSpecError(str(error)) from None
    spec = _object(
        tree,
        "experiment",
        {
            "id",
            "kind",
            "classes",
            "topology",
            "arms",
            "scenarios",
            "run",
            "order",
            "analysis",
        },
        frozenset({"prereg", "seeds", "groups"}),
    )
    if ("seeds" in spec) == ("groups" in spec):
        raise ExperimentSpecError("experiment: specify exactly one of seeds or groups")
    _string(spec["id"], "id")
    kind = _string(spec["kind"], "kind")
    if kind not in KINDS:
        raise ExperimentSpecError(f"kind: unsupported value {kind!r}")
    if kind != "smoke" and "prereg" not in spec:
        raise ExperimentSpecError("prereg: required unless kind is smoke")
    if "prereg" in spec:
        _string(spec["prereg"], "prereg")
    _string(spec["classes"], "classes")

    topology = _object(
        spec["topology"], "topology", {"gateways", "envoy_replicas", "svc_replicas", "shares"}
    )
    gateways = _number(topology["gateways"], "topology.gateways", integer=True)
    if gateways <= 0:
        raise ExperimentSpecError("topology.gateways: must be positive")
    for key in ("envoy_replicas", "svc_replicas"):
        if _number(topology[key], f"topology.{key}", integer=True) <= 0:
            raise ExperimentSpecError(f"topology.{key}: must be positive")
    shares = _mapping(topology["shares"], "topology.shares")
    if len(shares) != gateways:
        raise ExperimentSpecError("topology.shares: entry count must equal topology.gateways")
    share_total = 0.0
    for name, share in shares.items():
        _string(name, "topology.shares key")
        number = _nonnegative(share, f"topology.shares.{name}")
        share_total += number
    if not math.isclose(share_total, 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ExperimentSpecError(
            f"topology.shares: values must sum to 1 ± 1e-9, got {share_total}"
        )

    arms = _mapping(spec["arms"], "arms")
    if not arms:
        raise ExperimentSpecError("arms: must not be empty")
    for name, arm in arms.items():
        _string(name, "arm name")
        item = _object(arm, f"arms.{name}", {"manifests", "params"})
        if item["manifests"] is not None:
            _string(item["manifests"], f"arms.{name}.manifests")
        _mapping(item["params"], f"arms.{name}.params")

    scenarios = _mapping(spec["scenarios"], "scenarios")
    if not scenarios:
        raise ExperimentSpecError("scenarios: must not be empty")
    for name, scenario in scenarios.items():
        _string(name, "scenario name")
        item = _object(scenario, f"scenarios.{name}", {"load", "faults"})
        _validate_load(item["load"], f"scenarios.{name}.load")
        _validate_faults(item["faults"], f"scenarios.{name}.faults")

    try:
        registered = seeds.load_registry(registry_path)
    except seeds.SeedRegistryError as error:
        raise ExperimentSpecError(str(error)) from None
    if "seeds" in spec:
        _seed_list(spec["seeds"], "seeds", registered)
    else:
        _validate_groups(spec["groups"], arms, scenarios, registered)

    run = _object(spec["run"], "run", {"warmup_s", "measure_s", "cooldown_s"}, {"idle_s"})
    if "idle_s" in run:
        _nonnegative(run["idle_s"], "run.idle_s")
    load_duration_s = 0.0
    for key in ("warmup_s", "measure_s", "cooldown_s"):
        number = _nonnegative(run[key], f"run.{key}")
        if key == "measure_s" and number <= 0:
            raise ExperimentSpecError("run.measure_s: must be positive")
        load_duration_s += number
    _validate_fault_windows(scenarios, load_duration_s)
    order = _string(spec["order"], "order")
    if "groups" in spec and order != "groups":
        raise ExperimentSpecError("order: must be 'groups' when groups are declared")
    analysis = _object(spec["analysis"], "analysis", {"script", "config"})
    for key in ("script", "config"):
        _string(analysis[key], f"analysis.{key}")
    return spec


def load(path: str | Path, registry_path: str | Path = seeds.DEFAULT_REGISTRY) -> dict[str, object]:
    """Read, parse and validate an experiment specification."""
    spec_path = Path(path)
    try:
        content = spec_path.read_bytes()
    except OSError as error:
        raise ExperimentSpecError(f"{spec_path}: {error}") from None
    try:
        return parse(content, registry_path)
    except (ExperimentSpecError, seeds.SeedRegistryError) as error:
        raise ExperimentSpecError(f"{spec_path}: {error}") from None
