"""Checks of the stage-1 design explorations (task C3, D-056; docs/design/EXPLORATIONS.md).

Per direction: its tokens pass the WCAG check of tools/design/contrast.py; style.css carries
exactly the token values of tokens.json in both themes; the frozen chart series colours are
unchanged. For the folder: the embedded data equals a fresh bundle of console/demo-data/v1; no
evidence, decision, gate or task codes in page text; the "Coming later" pages carry no numbers
and no controls; no external URLs, no Inter; the folder stays under about 10 MB.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
EXPL = ROOT / "docs" / "design" / "explorations" / "2026-12-08"
DIRECTIONS = ("switchyard", "ledger", "plotter")


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


contrast = _load("design_contrast_x", ROOT / "tools" / "design" / "contrast.py")
demo = _load("demo_data_x", ROOT / "tools" / "console" / "demo_data.py")


def _tokens(direction: str) -> dict[str, object]:
    data = json.loads((EXPL / direction / "tokens.json").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_tokens_pass_contrast(direction: str) -> None:
    pairs = contrast.evaluate(_tokens(direction))
    failed = [p for p in pairs if not p.passes]
    assert len([p for p in pairs if p.gated]) == 60
    assert failed == []


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_css_matches_tokens_and_frozen_series(direction: str) -> None:
    tokens = _tokens(direction)
    css = (EXPL / direction / "style.css").read_text(encoding="utf-8")
    base = json.loads((ROOT / "docs" / "design" / "tokens.json").read_text(encoding="utf-8"))
    assert tokens["chart_series"]["light"] == base["chart_series"]["light"]  # type: ignore[index]
    assert tokens["chart_series"]["dark"] == base["chart_series"]["dark"]  # type: ignore[index]
    colours = tokens["color"]
    assert isinstance(colours, dict)
    for theme, palette in colours.items():
        block = re.search(r':root\[data-theme="' + theme + r'"\]\s*\{(.*?)\}', css, re.S)
        assert block, f"{direction}: no {theme} block"
        declared = dict(re.findall(r"(--[\w-]+):\s*(#[0-9A-Fa-f]{6})", block.group(1)))
        for name, value in palette.items():
            assert declared.get(name, "").upper() == value.upper(), f"{direction} {theme} {name}"
        series = [declared[f"--class-{i}"].lower() for i in range(4)]
        assert series == base["chart_series"][theme][:4]


def test_embedded_data_equals_fixture_bundle(tmp_path: Path) -> None:
    fresh = tmp_path / "demo-data.js"
    demo.bundle(ROOT / "console" / "demo-data" / "v1", fresh)
    assert (EXPL / "data" / "demo-data.js").read_bytes() == fresh.read_bytes()


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.tags: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text.append(data)


def _parse(path: Path) -> _Text:
    parser = _Text()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def _pages() -> list[Path]:
    return sorted(EXPL.glob("*/*.html")) + [EXPL / "index.html"]


def test_no_codes_in_page_text() -> None:
    for page in _pages():
        text = " ".join(_parse(page).text)
        assert not demo._CODES.search(text), f"{page}: {demo._CODES.search(text)}"


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_coming_later_pages_have_no_numbers_and_no_controls(direction: str) -> None:
    page = _parse(EXPL / direction / "fault-lab.html")
    text = " ".join(page.text)
    assert "Coming later" in text
    assert not re.search(r"\d", text), "a Coming later page carries no numbers"
    controls = [t for t in page.tags if t in ("input", "select", "textarea")]
    assert controls == []
    # the only button is the theme switch
    assert page.tags.count("button") == 1


def test_no_external_urls_or_default_fonts() -> None:
    for path in EXPL.rglob("*"):
        if path.suffix not in (".html", ".css", ".js") or path.name == "demo-data.js":
            continue
        text = path.read_text(encoding="utf-8")
        urls = [u for u in re.findall(r"https?://[^\s\"')]+", text) if "w3.org" not in u]
        assert urls == [], f"{path}: {urls}"
        assert not re.search(r"\bInter\b", text), f"{path}: uses Inter"


def test_folder_size_budget() -> None:
    total = sum(p.stat().st_size for p in EXPL.rglob("*") if p.is_file())
    assert total < 10 * 1024 * 1024


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_screenshots_present(direction: str) -> None:
    names = {p.name for p in (EXPL / direction / "screens").glob("*.png")}
    assert names == {
        "replay-light.png",
        "replay-dark.png",
        "fault-lab-light.png",
        "fault-lab-dark.png",
        "replay-390.png",
    }
