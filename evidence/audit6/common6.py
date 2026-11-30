"""Path setup for the 2026-11-29 refinement audit. Imports the FROZEN simulator (../frozen) and the PREREG5 code (../gb5)
read-only; nothing in either folder is modified (their SHA-256 values are checked by tests/test_frozen_hashes.py)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for p in (os.path.normpath(os.path.join(HERE, "..", "frozen")), os.path.normpath(os.path.join(HERE, "..", "gb5")), HERE):
    if p not in sys.path: sys.path.insert(0, p)
