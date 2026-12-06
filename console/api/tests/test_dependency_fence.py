"""OpenTelemetry fence (task C2 Phase 1 d; D-046; brief §F2 rejects the OTel collector stack).

fastapi 0.165.2 requires ``opentelemetry-api`` as a core dependency (an API-only package: no SDK,
no exporter, no collector). This test records that this is the only reason it is installed, and
fails if any OpenTelemetry SDK, exporter or instrumentation distribution is installed or
importable.
"""

from __future__ import annotations

import importlib.metadata as metadata
import importlib.util
import re

ALLOWED = {"opentelemetry-api"}
FORBIDDEN_MODULES = (
    "opentelemetry.sdk",
    "opentelemetry.exporter",
    "opentelemetry.instrumentation",
    "opentelemetry.distro",
)


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _requirement_name(requirement: str) -> str:
    match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
    return _norm(match.group(1)) if match else ""


def test_no_opentelemetry_sdk_or_exporter_is_installed() -> None:
    installed = {_norm(d.metadata["Name"]) for d in metadata.distributions()}
    otel = {name for name in installed if name.startswith("opentelemetry")}
    assert otel <= ALLOWED, f"OpenTelemetry beyond the API is installed: {sorted(otel - ALLOWED)}"


def test_no_opentelemetry_sdk_or_exporter_is_importable() -> None:
    for module in FORBIDDEN_MODULES:
        try:
            spec = importlib.util.find_spec(module)
        except ModuleNotFoundError:
            spec = None
        assert spec is None, f"{module} is importable"


def test_opentelemetry_api_is_present_only_because_fastapi_requires_it() -> None:
    installed = {_norm(d.metadata["Name"]): d for d in metadata.distributions()}
    if "opentelemetry-api" not in installed:
        return  # a future fastapi may drop it; nothing to fence then
    requirers = sorted(
        name
        for name, dist in installed.items()
        if any(
            _requirement_name(r) == "opentelemetry-api" and "extra ==" not in r
            for r in (dist.requires or [])
        )
    )
    assert requirers == ["fastapi"], requirers
    fastapi_core = [
        r
        for r in metadata.requires("fastapi") or []
        if _requirement_name(r).startswith("opentelemetry")
    ]
    # Only the API is a core (non-extra) requirement; the SDK and exporters sit behind extras.
    assert [r for r in fastapi_core if "extra ==" not in r] == [
        r
        for r in fastapi_core
        if _requirement_name(r) == "opentelemetry-api" and "extra ==" not in r
    ]
