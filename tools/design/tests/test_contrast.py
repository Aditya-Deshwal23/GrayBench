"""Tests for tools/design/contrast.py (WCAG 2.2 arithmetic and the gate; make test)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "contrast.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("design_contrast", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


contrast = _load()


def test_wcag_reference_values() -> None:
    # WCAG 2.2 definition: black on white is 21:1, identical colours 1:1.
    assert contrast.contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast.contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0)
    assert contrast.contrast_ratio("#777777", "#777777") == pytest.approx(1.0)
    # #767676 on white is the usual 4.5:1 boundary example (4.54:1).
    assert contrast.contrast_ratio("#767676", "#FFFFFF") == pytest.approx(4.54, abs=0.01)


def test_rejects_malformed_colour() -> None:
    with pytest.raises(contrast.TokenError):
        contrast.relative_luminance("#12345")


def _tokens(text_colour: str) -> dict[str, object]:
    theme = {
        "--bg": "#FFFFFF",
        "--surface": "#FFFFFF",
        "--surface-2": "#FFFFFF",
        "--border": "#EEEEEE",
        "--border-control": "#767676",
        "--text-1": text_colour,
    }
    return {
        "color": {"light": theme, "dark": theme},
        "chart_series": {"light": ["#257de0"], "dark": ["#338ced"]},
        "contrast_rules": {
            "backgrounds": ["--bg", "--surface", "--surface-2"],
            "text": {"tokens": ["--text-1"], "min_ratio": 4.5},
            "ui_boundary": {"tokens": ["--border-control"], "min_ratio": 3.0},
            "decorative": {"tokens": ["--border"]},
        },
    }


def test_gate_fails_on_low_text_contrast_and_ignores_decorative() -> None:
    pairs = contrast.evaluate(_tokens("#AAAAAA"))
    failed = [p for p in pairs if not p.passes]
    assert failed and all(p.foreground == "--text-1" for p in failed)
    decorative = [p for p in pairs if p.role == "decorative"]
    assert decorative and all(p.passes and not p.gated for p in decorative)


def test_main_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    good, bad = tmp_path / "good.json", tmp_path / "bad.json"
    good.write_text(json.dumps(_tokens("#111111")), encoding="utf-8")
    bad.write_text(json.dumps(_tokens("#AAAAAA")), encoding="utf-8")
    assert contrast.main(["--tokens", str(good)]) == 0
    assert contrast.main(["--tokens", str(bad)]) == 1
    assert contrast.main(["--tokens", str(tmp_path / "missing.json")]) == 2
    assert "FAIL" in capsys.readouterr().err


def test_repository_tokens_pass() -> None:
    assert contrast.main([]) == 0
