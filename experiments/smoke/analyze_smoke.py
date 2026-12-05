"""Validate and copy the recorded per-run summary for a functional smoke report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _read_object(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def _analyze(config_path: Path, requests_path: Path) -> dict[str, object]:
    config = _read_object(config_path)
    if config != {"format": "graybench-smoke-summary-v1"}:
        raise ValueError(f"{config_path}: unsupported smoke analysis config")
    if not requests_path.is_file():
        raise ValueError(f"{requests_path}: request data is missing")
    summary = _read_object(requests_path.parent / "summary.json")
    required = ("run_id", "complete", "records", "non_2xx", "dropped_client_overload")
    if any(field not in summary for field in required):
        raise ValueError(f"{requests_path.parent}: collection summary is incomplete")
    if (
        not isinstance(summary["run_id"], str)
        or not isinstance(summary["complete"], bool)
        or any(
            isinstance(summary[field], bool) or not isinstance(summary[field], int)
            for field in required[2:]
        )
        or not isinstance(summary.get("counts_by_class"), dict)
    ):
        raise ValueError(f"{requests_path.parent}: collection summary has invalid fields")
    return {field: summary[field] for field in (*required, "counts_by_class")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--requests", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = _analyze(args.config, args.requests)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
