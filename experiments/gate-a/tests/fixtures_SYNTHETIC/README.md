# SYNTHETIC fixtures — fake notes, NOT interview data

These eight files are invented test inputs for `tally.py` (P-M3). No interview was held; no person, company or answer
behind them exists. Every file is marked `data: SYNTHETIC`, which `tally.py` refuses unless `--allow-synthetic` (used
only by `tests/test_tally.py`). Designed outcome: P01–P05 pass; P06 (not class-specific, family not named), P07 (no
manual action, no workaround named) and P08 (`last_12_months: unclear`) do not; 5 of 8 → PASS. The tests derive the
failing, disagreement, missing-field and malformed variants from these files in a temporary folder.
