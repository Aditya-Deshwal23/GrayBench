"""Deterministic OpenAPI export of the console API (sorted keys, 2-space indent, final newline).

``python -m console.api.openapi_export`` prints the document to stdout (``make console-openapi``
redirects it into console/api/openapi.json); ``--check PATH`` compares PATH with the current
document and exits 1 on drift. This module never writes a file.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from console.api.app import create_app


def document() -> str:
    spec = create_app().openapi()
    return json.dumps(spec, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="committed openapi.json to compare with")
    args = parser.parse_args(argv)
    text = document()
    if args.check is None:
        print(text, end="")
        return 0
    try:
        committed = args.check.read_text(encoding="utf-8")
    except OSError as error:
        print(f"console-openapi: {args.check}: {error}", file=sys.stderr)
        return 1
    if committed != text:
        print(
            f"console-openapi: {args.check} differs from the app (run make console-openapi)",
            file=sys.stderr,
        )
        return 1
    print(f"console-openapi: {args.check} matches the app")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
