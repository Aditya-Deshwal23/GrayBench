"""GET /v1/demo-data/{name}: the committed demo fixtures of console/demo-data/v1, verbatim.

Contract: ``console/demo-data/CONTRACT.md`` (``graybench.console.demo-data/1``). The fixtures are
extracted from real recorded runs and the frozen simulator results by
``tools/console/demo_data.py``;
this endpoint only reads them and reports each file's SHA-256 next to the manifest's. Labels come
from the manifest ("Recorded run", "Simulation"); nothing here adds or changes a value.
"""

from __future__ import annotations

from typing import cast

from pydantic import JsonValue

from console.api.models import DemoFixture, DemoFixtureName, Evidence
from console.api.repo import Repo, SourceLog

FIXTURE_DIR = "console/demo-data/v1"
CONTRACT = "console/demo-data/CONTRACT.md"
FILES: dict[str, str] = {
    "manifest": "manifest.json",
    "recorded-run": "recorded-run.json",
    "routing-proof": "routing-proof.json",
    "simulation": "simulation.json",
}
# Evidence level of each fixture's content (repository vocabulary; the UI shows the label only).
EVIDENCE: dict[str, Evidence | None] = {
    "manifest": None,
    "recorded-run": "K8S",
    "routing-proof": "K8S-dev",
    "simulation": "SIM",
}


class FixtureMissing(LookupError):
    """The fixture file is not in this checkout."""


def fixture(repo: Repo, name: DemoFixtureName) -> DemoFixture:
    rel = f"{FIXTURE_DIR}/{FILES[name]}"
    loaded = repo.json(rel)
    if loaded is None:
        raise FixtureMissing(rel)
    value, snap = loaded
    log = SourceLog()
    log.file(snap, EVIDENCE[name])
    manifest = repo.json(f"{FIXTURE_DIR}/{FILES['manifest']}")
    contract = "unknown"
    label: str | None = None
    expected: str | None = None
    if manifest is not None:
        data = manifest[0] if isinstance(manifest[0], dict) else {}
        contract = str(data.get("contract", "unknown"))
        log.file(manifest[1], None)
        for entry in data.get("fixtures", []) if isinstance(data.get("fixtures"), list) else []:
            if isinstance(entry, dict) and entry.get("file") == FILES[name]:
                expected = entry.get("sha256") if isinstance(entry.get("sha256"), str) else None
                label = entry.get("label") if isinstance(entry.get("label"), str) else None
    contract_snap = repo.files.snapshot(CONTRACT)
    if contract_snap is not None:
        log.file(contract_snap, None)
    return DemoFixture(
        generated_at=repo.now(),
        sources=log.list(),
        name=name,
        contract=contract,
        label=label,
        sha256=snap.sha256,
        manifest_sha256=expected,
        matches_manifest=None if expected is None else expected == snap.sha256,
        fixture=cast(JsonValue, value),
    )
