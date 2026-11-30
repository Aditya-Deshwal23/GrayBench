# experiments/

- `prereg/` — pre-registrations for real-testbed experiments (Gate B0 and later). Each is written, and its SHA-256
  recorded, **before** the first run it covers, following the AUDIT6 practice (`evidence/audit6/AUDIT6_STAMP.json`).
- `results/` — raw and summary results. Everything here is ignored by git **except** `README.md` and every
  `manifest.json` (see `/.gitignore`). Proposed convention: one directory per run set, each with a `manifest.json`
  listing its files and their SHA-256. The manifest format is not decided yet.

Rules (`CLAUDE.md`): never invent results; label every result `SIM`, `UNIT` or real-testbed (`SEP`/`PROXY`/`K8S`/`RFAULT`);
new seed sets start at 80000 (decision log, deviation 4); frozen research inputs in `evidence/` are never edited.
