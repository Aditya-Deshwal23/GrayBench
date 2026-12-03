"""Path setup: the frozen simulator is imported read-only from ../frozen (byte-identical to the research package, see FREEZE5)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.normpath(os.path.join(HERE, "..", "frozen"))
for p in (FROZEN, HERE):
    if p not in sys.path: sys.path.insert(0, p)
