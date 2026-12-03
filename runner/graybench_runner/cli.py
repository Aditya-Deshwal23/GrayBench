"""CLI entry point: `graybench ...` equals `python -m graybench_runner ...` (decision D-025).

Implemented: ``graybench routes render`` (P-M1.3): HTTPRoutes and the early-header-removal
ClientTrafficPolicy from deploy/classes.yaml, as YAML on stdout (graybench_runner.routes).

Every other subcommand is still a skeleton: it prints "not implemented (task <ID>)" and exits 2.
The task IDs are the prompt-library tasks that build each command
(docs/agent/GRAYBENCH_PROMPT_LIBRARY.md). Without a subcommand the skeleton banner is printed and
the exit code is 2, as before the layout migration (R3).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from graybench_runner import banner, classes, routes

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
    "arms": "P-M4.1",
    "mode": "P-M7.2",
    "c0": "P-M5.3",
    "ha": "P-M8.5",
    "scenario": "P-M8.5",
    "seeds": "P-M2.1",
}

NOT_IMPLEMENTED_EXIT = 2
ERROR_EXIT = 1
DEFAULT_CLASSES = Path(__file__).resolve().parents[2] / "deploy" / "classes.yaml"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="graybench", description="GrayBench runner (skeleton).")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for name, task in SUBCOMMANDS.items():
        p = sub.add_parser(name, help=f"not implemented (task {task})")
        p.add_argument("args", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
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


def main(argv: Sequence[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    if ns.command is None:
        print(banner(), file=sys.stderr)
        return NOT_IMPLEMENTED_EXIT
    if ns.command == "routes":
        return _routes_render(ns)
    task = SUBCOMMANDS[ns.command]
    print(f"graybench {ns.command}: not implemented (task {task})", file=sys.stderr)
    return NOT_IMPLEMENTED_EXIT
