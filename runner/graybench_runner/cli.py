"""CLI entry point: `graybench ...` equals `python -m graybench_runner ...` (decision D-025).

Implemented: ``graybench routes render`` (P-M1.3), plus ``freeze``, ``run``, ``report`` and
``seeds check|allocate`` (P-M2.1), ``replay`` (P-M2.3a) and ``arms list|render|apply|rollback``
(P-M5.1; P-M4.1 adds the native arms to the same registry). Other task subcommands remain
skeletons: they print "not implemented (task <ID>)" and exit 2. The task IDs are in the prompt
library (docs/agent/GRAYBENCH_PROMPT_LIBRARY.md). Without a subcommand the skeleton banner is
printed and the exit code is 2, as before the layout migration (R3).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from graybench_runner import (
    arms,
    backend,
    banner,
    classes,
    freeze,
    groups,
    kube,
    orchestrate,
    replay,
    report,
    routes,
    seeds,
    spec,
)

# Subcommand -> the task that implements it.
SUBCOMMANDS: dict[str, str] = {
    "validate": "P-M2.1",
    "freeze": "P-M2.1",
    "run": "P-M2.1",
    "collect": "P-M2.1",
    "report": "P-M2.1",
    "replay": "P-M2.3a",
    "power": "P-M2.2",
    "tune": "P-M10.1",
    "arms": "P-M5.1",
    "mode": "P-M7.2",
    "c0": "P-M5.3",
    "ha": "P-M8.5",
    "scenario": "P-M8.5",
    "seeds": "P-M2.1",
}

NOT_IMPLEMENTED_EXIT = 2
ERROR_EXIT = 1
DEFAULT_CLASSES = Path(__file__).resolve().parents[2] / "deploy" / "classes.yaml"
ROOT = Path(__file__).resolve().parents[2]
IMPLEMENTED = frozenset({"freeze", "run", "report", "seeds", "replay", "arms"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="graybench", description="GrayBench experiment runner.")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for name, task in SUBCOMMANDS.items():
        if name in IMPLEMENTED:
            continue
        p = sub.add_parser(name, help=f"not implemented (task {task})")
        p.add_argument("args", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    fp = sub.add_parser("freeze", help="record experiment inputs and cluster image digests")
    fp.add_argument("experiment", type=Path)
    run = sub.add_parser("run", help="execute or preview an experiment plan")
    run.add_argument("experiment", type=Path)
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--only", metavar="SCENARIO/ARM/SEED")
    run.add_argument("--retry-failed", action="store_true")
    run.add_argument(
        "--overhead-s",
        type=float,
        default=0.0,
        help="dry-run with seed groups: per-run overhead added to the runtime estimate",
    )
    rp_report = sub.add_parser("report", help="render results/report.md from recorded run files")
    rp_report.add_argument("experiment", type=Path)
    rp_replay = sub.add_parser(
        "replay", help="frozen-rule replay of healthy receipt streams (AT-R03/R04 tooling)"
    )
    rp_replay.add_argument("runs", nargs="*", type=Path, help="collected healthy run directories")
    rp_replay.add_argument("--calibration-runs", nargs="+", type=Path, default=[])
    rp_replay.add_argument("--out", type=Path, help="output directory")
    rp_replay.add_argument("--bootstrap-seed", type=int, help="seed of the slow-noise bootstrap")
    rp_replay.add_argument("--selftest", action="store_true", help="SIM validation (P-M2.3a)")
    rp_replay.add_argument("--workers", type=int, default=4, help="selftest worker processes")
    rp_replay.add_argument(
        "--selftest-v2",
        choices=("development", "final"),
        help="AT-R03 v2 SIM validation (D-059) on the development or the final seed block",
    )
    rp_replay.add_argument(
        "--replicates", type=int, default=20, help="selftest-v2 replicate deployments (development)"
    )
    rp_replay.add_argument(
        "--only", help="selftest-v2: comma-separated condition indices (development only)"
    )
    rp_replay.add_argument("--results-dir", type=Path, help="selftest-v2: write the report here")
    seeds_parser = sub.add_parser("seeds", help="check or allocate registered seed blocks")
    seeds_sub = seeds_parser.add_subparsers(dest="seeds_command", required=True)
    seeds_sub.add_parser("check", help="validate and list the seed registry")
    allocate = seeds_sub.add_parser("allocate", help="append the next available seed block")
    allocate.add_argument("use")
    allocate.add_argument("source")
    allocate.add_argument("--confirm", action="store_true")
    ap = sub.add_parser("arms", help="list, render, apply or roll back an experiment arm (P-M5.1)")
    asub = ap.add_subparsers(dest="arms_command", metavar="<arms command>", required=True)
    asub.add_parser("list", help="list the registered arms")
    a_render = asub.add_parser("render", help="print an arm's manifests for deploy/classes.yaml")
    a_render.add_argument("arm")
    a_render.add_argument("--classes", type=Path, default=DEFAULT_CLASSES, help="class table")
    a_apply = asub.add_parser("apply", help="apply an arm and wait until its policies are Accepted")
    a_apply.add_argument("arm")
    a_apply.add_argument("--classes", type=Path, default=DEFAULT_CLASSES, help="class table")
    a_apply.add_argument("--context", default="kind-graybench", help="kubectl context")
    a_rb = asub.add_parser("rollback", help="delete arm objects by label and verify the baseline")
    a_rb.add_argument("arm", nargs="?", help="only this arm (default: every managed arm)")
    a_rb.add_argument("--context", default="kind-graybench", help="kubectl context")
    rp = sub.add_parser("routes", help="render HTTPRoutes and the ClientTrafficPolicy (P-M1.3)")
    rsub = rp.add_subparsers(dest="routes_command", metavar="<routes command>", required=True)
    render = rsub.add_parser("render", help="print the route manifests for deploy/classes.yaml")
    default = routes.RouteTarget()
    render.add_argument("--classes", type=Path, default=DEFAULT_CLASSES, help="class table")
    render.add_argument("--namespace", default=default.namespace)
    render.add_argument("--gateway", default=default.gateway)
    render.add_argument("--service", default=default.service, help="backend Service name")
    render.add_argument("--port", type=int, default=default.port, help="backend Service port")
    return parser


def _routes_render(ns: argparse.Namespace) -> int:
    try:
        table = classes.load(ns.classes)
    except (OSError, classes.ClassTableError) as e:
        print(f"graybench routes render: {e}", file=sys.stderr)
        return ERROR_EXIT
    target = routes.RouteTarget(
        namespace=ns.namespace, gateway=ns.gateway, service=ns.service, port=ns.port
    )
    sys.stdout.write(routes.render(table, target))
    return 0


def _arms(ns: argparse.Namespace) -> int:
    prog = f"graybench arms {ns.arms_command}"
    try:
        if ns.arms_command == "list":
            for name in sorted(arms.REGISTRY):
                print(f"{name}\t{arms.REGISTRY[name].summary}")
            return 0
        if ns.arms_command == "render":
            sys.stdout.write(arms.render(ns.arm, classes.load(ns.classes)))
            return 0
        kubectl = kube.Kubectl(context=ns.context)
        if ns.arms_command == "apply":
            result = arms.apply(ns.arm, classes.load(ns.classes), kubectl)
        else:
            k8s = backend.KubernetesBackend(ROOT, repo_root=ROOT, kubectl=kubectl)
            result = arms.rollback(kubectl, lambda: k8s._baseline_resources([]), name=ns.arm)
    except (
        OSError,
        classes.ClassTableError,
        arms.ArmError,
        kube.KubectlError,
        backend.BackendError,
    ) as e:
        print(f"{prog}: {e}", file=sys.stderr)
        return ERROR_EXIT
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def _experiment_dir(value: Path) -> Path:
    directory = (value if value.is_absolute() else ROOT / value).resolve()
    try:
        directory.relative_to(ROOT)
    except ValueError:
        raise ValueError("experiment path must stay inside the repository") from None
    return directory


def _freeze(ns: argparse.Namespace) -> int:
    try:
        path = freeze.freeze(
            _experiment_dir(ns.experiment),
            repo_root=ROOT,
            kubectl=kube.Kubectl(context="kind-graybench"),
        )
    except (ValueError, freeze.FreezeError) as error:
        print(f"graybench freeze: {error}", file=sys.stderr)
        return ERROR_EXIT
    print(path.relative_to(ROOT))
    return 0


def _run(ns: argparse.Namespace) -> int:
    try:
        directory = _experiment_dir(ns.experiment)
        experiment = spec.load(
            directory / "experiment.yaml", ROOT / "experiments" / "SEED_REGISTRY.md"
        )
        only = orchestrate.parse_only(ns.only) if ns.only else None
        result = orchestrate.run(
            experiment,
            directory,
            backend.KubernetesBackend(
                directory, repo_root=ROOT, kubectl=kube.Kubectl(context="kind-graybench")
            ),
            dry_run=ns.dry_run,
            only=only,
            retry_failed=ns.retry_failed,
        )
    except (
        OSError,
        ValueError,
        backend.BackendError,
        freeze.FreezeError,
        orchestrate.OrchestrationError,
        spec.ExperimentSpecError,
    ) as error:
        print(f"graybench run: {error}", file=sys.stderr)
        return ERROR_EXIT
    if ns.dry_run and "groups" in experiment:
        return _print_group_plan(experiment, directory, ns.overhead_s)
    if ns.dry_run:
        for item in result:
            if not isinstance(item, orchestrate.RunKey):
                raise RuntimeError("dry-run returned an execution result")
            print(f"{item.scenario}/{item.arm}/{item.seed}")
        return 0
    failures = 0
    for item in result:
        if not isinstance(item, orchestrate.RunResult):
            raise RuntimeError("run returned a plan outside dry-run mode")
        print(f"{item.run_id} {item.status}")
        failures += item.status != "ok"
    return ERROR_EXIT if failures else 0


def _hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600} h {s % 3600 // 60:02d} min {s % 60:02d} s"


def _print_group_plan(experiment: dict[str, object], directory: Path, overhead_s: float) -> int:
    """Dry-run of an experiment with seed groups (P-M2.3b, D-064): writes the plan file and prints
    the plan, the run count, the runtime estimate and the segment plan."""
    entries = groups.plan_entries(experiment)
    text = groups.plan_tsv(entries)
    plan_path = directory / groups.PLAN_FILE
    plan_path.write_text(text, encoding="utf-8")
    run = experiment["run"]
    if not isinstance(run, dict):
        raise RuntimeError("validated experiment has an invalid run section")
    run_s = float(run["warmup_s"]) + float(run["measure_s"]) + float(run["cooldown_s"])
    idle_s = float(run.get("idle_s", 0))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print(f"plan file: {plan_path.relative_to(ROOT)} (sha256 {digest}, {len(entries)} runs)")
    print(
        f"run: {run['warmup_s']} s warm-up + {run['measure_s']} s measured + "
        f"{run['cooldown_s']} s cool-down = {run_s:g} s; idle {idle_s:g} s between runs; "
        f"per-run overhead in the estimate {overhead_s:g} s"
    )
    total_load = total_est = 0.0
    for seg in groups.segment_summary(entries, run_s, idle_s, overhead_s):
        load, est = float(str(seg["load_idle_s"])), float(str(seg["estimate_s"]))
        total_load += load
        total_est += est
        seeds_ = seg["seeds"]
        seed_text = f"{seeds_[0]}–{seeds_[-1]}" if isinstance(seeds_, list) and seeds_ else "-"
        names = seg["groups"]
        group_text = ", ".join(str(n) for n in names) if isinstance(names, list) else "-"
        print(
            f"segment {seg['segment']}: {seg['runs']} runs, groups {group_text} "
            f"(seeds {seed_text}); load + idle {_hms(load)}; estimate {_hms(est)}"
        )
    print(
        f"total: {len(entries)} runs; load + idle {_hms(total_load)}; estimate {_hms(total_est)} "
        "(admission, deploys and fault-removal checks not included)"
    )
    for e in entries:
        print(f"{e.position:3d} s{e.segment} {e.group:12s} {e.seed} {e.arm:11s} {e.scenario}")
    return 0


def _report(ns: argparse.Namespace) -> int:
    try:
        output = report.generate(_experiment_dir(ns.experiment))
    except (OSError, ValueError, report.ReportError) as error:
        print(f"graybench report: {error}", file=sys.stderr)
        return ERROR_EXIT
    print(output.relative_to(ROOT))
    return 0


def _replay(ns: argparse.Namespace) -> int:
    if ns.selftest:
        from graybench_runner import replay_selftest

        return replay_selftest.selftest(ns.workers)
    if ns.selftest_v2:
        from graybench_runner import noise_v2_selftest

        only = [int(v) for v in ns.only.split(",")] if ns.only else None
        try:
            return noise_v2_selftest.selftest_v2(
                ns.selftest_v2, ns.replicates, ns.workers, ns.results_dir, only
            )
        except ValueError as error:
            print(f"graybench replay: {error}", file=sys.stderr)
            return ERROR_EXIT
    if not ns.runs or not ns.calibration_runs or ns.out is None or ns.bootstrap_seed is None:
        print(
            "graybench replay: needs RUN_DIR..., --calibration-runs, --out and --bootstrap-seed",
            file=sys.stderr,
        )
        return ERROR_EXIT
    try:
        paths = replay.run_replay(ns.runs, ns.calibration_runs, ns.out, ns.bootstrap_seed)
    except (OSError, ValueError) as error:
        print(f"graybench replay: {error}", file=sys.stderr)
        return ERROR_EXIT
    for path in paths:
        print(path)
    return 0


def _seeds(ns: argparse.Namespace) -> int:
    try:
        if ns.seeds_command == "check":
            blocks = seeds.check(ROOT / "experiments" / "SEED_REGISTRY.md")
            for block in blocks:
                print(block)
            return 0
        block = seeds.allocate(
            ns.use,
            ns.source,
            confirm=ns.confirm,
            path=ROOT / "experiments" / "SEED_REGISTRY.md",
        )
    except (OSError, ValueError, seeds.SeedRegistryError) as error:
        print(f"graybench seeds {ns.seeds_command}: {error}", file=sys.stderr)
        return ERROR_EXIT
    print(block)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    if ns.command is None:
        print(banner(), file=sys.stderr)
        return NOT_IMPLEMENTED_EXIT
    if ns.command == "routes":
        return _routes_render(ns)
    if ns.command == "arms":
        return _arms(ns)
    if ns.command == "freeze":
        return _freeze(ns)
    if ns.command == "run":
        return _run(ns)
    if ns.command == "report":
        return _report(ns)
    if ns.command == "seeds":
        return _seeds(ns)
    if ns.command == "replay":
        return _replay(ns)
    task = SUBCOMMANDS[ns.command]
    print(f"graybench {ns.command}: not implemented (task {task})", file=sys.stderr)
    return NOT_IMPLEMENTED_EXIT
