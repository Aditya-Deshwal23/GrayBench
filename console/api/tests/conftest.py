"""Shared fixtures: an app over the real repository and helpers for SYNTHETIC trees in tmp_path."""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

# Starlette 1.x announces a future test-client dependency change at import time; httpx is the
# pinned test client (D-046), so the notice is silenced here, before the import below.
warnings.filterwarnings(
    "ignore", message="Using `httpx` with `starlette.testclient`", category=UserWarning
)

from fastapi.testclient import TestClient  # noqa: E402 - after the warning filter

from console.api.app import create_app  # noqa: E402
from console.api.core import ROOT, Settings  # noqa: E402

BASE_URL = "http://127.0.0.1:8787"


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "filterwarnings", "ignore:Using `httpx` with `starlette.testclient`:UserWarning"
    )


def client_for(settings: Settings) -> TestClient:
    return TestClient(create_app(settings), base_url=BASE_URL)


@pytest.fixture(scope="session")
def client() -> TestClient:
    """The API over the real repository (records are committed; raw run data may be absent)."""
    return client_for(Settings(root=ROOT))


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return ROOT


def raw_data_present() -> bool:
    return (ROOT / "experiments" / "smoke" / "raw" / "state.jsonl").is_file()
