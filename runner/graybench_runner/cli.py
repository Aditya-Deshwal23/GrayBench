"""CLI entry point: `graybench ...` equals `python -m graybench_runner ...` (decision D-025).

Status: skeleton only. Every subcommand prints "not implemented (task <ID>)" and exits 2. The task
IDs are the prompt-library tasks that build each command (docs/agent/GRAYBENCH_PROMPT_LIBRARY.md).
Without a subcommand the skeleton banner is printed and the exit code is 2, as before the layout
migration (R3).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from graybench_runner import banner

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="graybench", description="GrayBench runner (skeleton).")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    for name, task in SUBCOMMANDS.items():
        p = sub.add_parser(name, help=f"not implemented (task {task})")
        p.add_argument("args", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    ns = build_parser().parse_args(argv)
    if ns.command is None:
        print(banner(), file=sys.stderr)
        return NOT_IMPLEMENTED_EXIT
    task = SUBCOMMANDS[ns.command]
    print(f"graybench {ns.command}: not implemented (task {task})", file=sys.stderr)
    return NOT_IMPLEMENTED_EXIT
