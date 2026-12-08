from pathlib import Path

import pytest
from graybench_runner import seeds

ROOT = Path(__file__).resolve().parents[2]


def test_registry_ranges_are_parsed_from_markdown_tables() -> None:
    blocks = seeds.load_registry(ROOT / "experiments" / "SEED_REGISTRY.md")
    assert seeds.SeedBlock(91200, 91299) in blocks
    assert seeds.SeedBlock(76000, 76011) in blocks
    assert seeds.SeedBlock(69999, 69999) in blocks
    assert seeds.is_registered(91200, ROOT / "experiments" / "SEED_REGISTRY.md")
    # 91500–91599 registered in P-M2.3a, 91600–91699 in P-M5.1, 91700–91799 in P-M1.7c,
    # 91800–91899 in P-OPS1a, 91900–91999 and 92000–92099 in AT-R03 v2 (D-059); the next block is
    # still free.
    assert seeds.SeedBlock(91500, 91599) in blocks
    assert seeds.SeedBlock(91600, 91699) in blocks
    assert seeds.SeedBlock(91700, 91799) in blocks
    assert seeds.SeedBlock(91800, 91899) in blocks
    assert seeds.SeedBlock(91900, 91999) in blocks
    assert seeds.SeedBlock(92000, 92099) in blocks
    assert not seeds.is_registered(92100, ROOT / "experiments" / "SEED_REGISTRY.md")


def test_registry_rejects_malformed_table_range() -> None:
    registry = (
        "| Range | Use | Source | Registered |\n|---|---|---|---|\n| 12-x | test | test | today |\n"
    )
    with pytest.raises(seeds.SeedRegistryError, match="expected a non-negative decimal seed"):
        seeds.parse_registry(registry)


def test_registry_open_ended_policy_is_not_an_allocated_range() -> None:
    registry = (
        "| Range | Use | Source | Registered |\n"
        "|---|---|---|---|\n"
        "| 91000+ | next allocations in blocks of 100 | policy | today |\n"
        "| 91000–91099 | registered block | test | today |\n"
    )
    assert seeds.parse_registry(registry) == (seeds.SeedBlock(91000, 91099),)


def test_allocate_requires_confirmation_and_appends_next_free_block(tmp_path: Path) -> None:
    registry = tmp_path / "SEED_REGISTRY.md"
    registry.write_text(
        "| Range | Use | Source | Registered |\n"
        "|---|---|---|---|\n"
        "| 91000–91499 | reserved | test | today |\n",
        encoding="utf-8",
    )
    before = registry.read_text(encoding="utf-8")
    with pytest.raises(seeds.SeedRegistryError, match="pass --confirm"):
        seeds.allocate("smoke", "test", path=registry)
    assert registry.read_text(encoding="utf-8") == before

    block = seeds.allocate("smoke", "test", confirm=True, path=registry, registered_on="2026-12-05")
    assert block == seeds.SeedBlock(91500, 91599)
    assert block in seeds.load_registry(registry)
    assert "smoke" in registry.read_text(encoding="utf-8")
