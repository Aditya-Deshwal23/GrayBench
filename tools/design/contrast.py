"""WCAG 2.2 contrast check for the console design tokens (make design-check; D-046).

Reads docs/design/tokens.json (read-only) and prints, per theme, the contrast ratio of every gated
pair: each text token on each background it is used on (>= 4.5:1, SC 1.4.3) and each UI-boundary
token on each background (>= 3:1, SC 1.4.11). Decorative borders and the frozen chart series
colours (ui-context.md section 3) are reported, never gated. Exit 0: every gated pair passes;
1: at least one gated pair fails; 2: the token file is missing or malformed. Stdlib only.

Usage from the repository root: ``python3 -I tools/design/contrast.py [--tokens PATH]``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TOKENS = ROOT / "docs" / "design" / "tokens.json"
_HEX = re.compile(r"#[0-9A-Fa-f]{6}")


class TokenError(ValueError):
    """The token file does not have the expected shape."""


@dataclass(frozen=True)
class Pair:
    theme: str
    foreground: str
    background: str
    ratio: float
    role: str
    required: float | None

    @property
    def gated(self) -> bool:
        return self.required is not None

    @property
    def passes(self) -> bool:
        return self.required is None or self.ratio >= self.required


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_colour: str) -> float:
    """WCAG 2.2 relative luminance of an sRGB colour written #RRGGBB."""
    if not _HEX.fullmatch(hex_colour):
        raise TokenError(f"not a #RRGGBB colour: {hex_colour!r}")
    r, g, b = (int(hex_colour[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(foreground: str, background: str) -> float:
    """WCAG 2.2 contrast ratio (L1 + 0.05) / (L2 + 0.05), L1 the lighter colour."""
    lf, lb = relative_luminance(foreground), relative_luminance(background)
    lighter, darker = max(lf, lb), min(lf, lb)
    return (lighter + 0.05) / (darker + 0.05)


def _object(value: object, where: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TokenError(f"{where}: expected an object")
    return {str(key): item for key, item in value.items()}


def _strings(value: object, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise TokenError(f"{where}: expected a list of strings")
    return [str(item) for item in value]


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TokenError(f"{where}: expected a number")
    return float(value)


def evaluate(tokens: dict[str, object]) -> list[Pair]:
    """Every pair the rules name, for every theme, in a fixed order."""
    colours = _object(tokens.get("color"), "color")
    rules = _object(tokens.get("contrast_rules"), "contrast_rules")
    backgrounds = _strings(rules.get("backgrounds"), "contrast_rules.backgrounds")
    groups: list[tuple[str, list[str], float | None]] = []
    for role in ("text", "ui_boundary", "decorative"):
        rule = _object(rules.get(role), f"contrast_rules.{role}")
        required = (
            None
            if role == "decorative"
            else _number(rule.get("min_ratio"), f"contrast_rules.{role}.min_ratio")
        )
        names = _strings(rule.get("tokens"), f"contrast_rules.{role}.tokens")
        groups.append((role, names, required))
    pairs: list[Pair] = []
    for theme in ("light", "dark"):
        palette = _object(colours.get(theme), f"color.{theme}")

        def value(name: str, theme: str = theme, palette: dict[str, object] = palette) -> str:
            colour = palette.get(name)
            if not isinstance(colour, str):
                raise TokenError(f"color.{theme}: token {name} is missing")
            return colour

        for role, names, required in groups:
            for name in names:
                for background in backgrounds:
                    ratio = contrast_ratio(value(name), value(background))
                    pairs.append(Pair(theme, name, background, ratio, role, required))
    return pairs


def chart_rows(tokens: dict[str, object]) -> list[tuple[str, str, str, float]]:
    """(theme, colour, background, ratio) for the frozen chart series; reported only."""
    series = _object(tokens.get("chart_series"), "chart_series")
    colours = _object(tokens.get("color"), "color")
    rows: list[tuple[str, str, str, float]] = []
    for theme in ("light", "dark"):
        palette = _object(colours.get(theme), f"color.{theme}")
        for colour in _strings(series.get(theme), f"chart_series.{theme}"):
            for background in ("--bg", "--surface"):
                bg = palette.get(background)
                if not isinstance(bg, str):
                    raise TokenError(f"color.{theme}: token {background} is missing")
                rows.append((theme, colour, background, contrast_ratio(colour, bg)))
    return rows


def render(pairs: Sequence[Pair], charts: Sequence[tuple[str, str, str, float]]) -> str:
    """Markdown report: the gated table, then the reported chart colours."""
    lines = [
        "| Theme | Foreground | Background | Ratio | Role | Required | Result |",
        "|---|---|---|---:|---|---:|---|",
    ]
    for p in pairs:
        required = f"{p.required:.1f}:1" if p.required is not None else "—"
        result = ("PASS" if p.passes else "FAIL") if p.gated else "reported (decorative)"
        lines.append(
            f"| {p.theme} | `{p.foreground}` | `{p.background}` | {p.ratio:.2f}:1 | {p.role} | "
            f"{required} | {result} |"
        )
    lines += [
        "",
        "Chart series colours (frozen, ui-context.md §3) — reported, not gated:",
        "",
        "| Theme | Colour | Background | Ratio |",
        "|---|---|---|---:|",
    ]
    lines += [f"| {t} | `{c}` | `{b}` | {r:.2f}:1 |" for t, c, b, r in charts]
    gated = [p for p in pairs if p.gated]
    failed = [p for p in gated if not p.passes]
    lines += [
        "",
        f"gated pairs: {len(gated)}; failed: {len(failed)}; reported only: "
        f"{len(pairs) - len(gated)} decorative + {len(charts)} chart",
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WCAG 2.2 contrast check of the design tokens.")
    parser.add_argument("--tokens", type=Path, default=DEFAULT_TOKENS, help="tokens.json path")
    args = parser.parse_args(argv)
    try:
        tokens = _object(json.loads(args.tokens.read_text(encoding="utf-8")), "tokens")
        pairs = evaluate(tokens)
        charts = chart_rows(tokens)
    except (OSError, json.JSONDecodeError, TokenError) as error:
        print(f"design-check: {error}", file=sys.stderr)
        return 2
    print(render(pairs, charts))
    failed = [p for p in pairs if not p.passes]
    if failed:
        for p in failed:
            print(
                f"design-check: FAIL {p.theme} {p.foreground} on {p.background}: "
                f"{p.ratio:.2f}:1 < {p.required}:1",
                file=sys.stderr,
            )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
