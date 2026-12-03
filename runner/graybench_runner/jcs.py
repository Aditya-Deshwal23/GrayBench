"""RFC 8785 JSON Canonicalization Scheme, same function as internal/classes/jcs.go.

Object members sorted by the UTF-16 code units of their names, no whitespace, minimal string
escaping, numbers in the ECMAScript ``Number.prototype.toString`` form of the IEEE double (RFC 8785
§3.2.2.3).
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Any

MAX_EXACT_INT = 2**53

_ESCAPES = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\f": "\\f",
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
}


class CanonicalJSONError(ValueError):
    """Not canonicalisable: non-finite number, inexact integer, bad string or unknown type."""


def format_number(x: float) -> str:
    """ECMAScript Number::toString of a finite double."""
    if not math.isfinite(x):
        raise CanonicalJSONError("jcs: non-finite number")
    if x == 0:
        return "0"  # also -0
    if x < 0:
        return "-" + format_number(-x)
    # repr() gives the shortest round-trip digits.
    _, digit_tuple, exp = Decimal(repr(x)).as_tuple()
    assert isinstance(exp, int)
    digits = "".join(map(str, digit_tuple)).lstrip("0")
    stripped = digits.rstrip("0")
    exp += len(digits) - len(stripped)
    digits = stripped
    k = len(digits)
    n = k + exp  # value = 0.digits × 10^n
    if k <= n <= 21:
        return digits + "0" * (n - k)
    if 0 < n <= 21:
        return digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return "0." + "0" * (-n) + digits
    e = n - 1
    sign = "+" if e >= 0 else "-"
    mant = digits if k == 1 else digits[0] + "." + digits[1:]
    return f"{mant}e{sign}{abs(e)}"


def _string(s: str) -> str:
    try:
        s.encode("utf-8")
    except UnicodeEncodeError:
        raise CanonicalJSONError("jcs: string is not valid UTF-8") from None
    out = ['"']
    for ch in s:
        esc = _ESCAPES.get(ch)
        if esc is not None:
            out.append(esc)
        elif ord(ch) < 0x20:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _utf16_key(s: str) -> bytes:
    return s.encode("utf-16-be", "surrogatepass")


def _write(v: Any, out: list[str]) -> None:
    if v is None:
        out.append("null")
    elif v is True:
        out.append("true")
    elif v is False:
        out.append("false")
    elif isinstance(v, int):
        if abs(v) > MAX_EXACT_INT:
            raise CanonicalJSONError(f"jcs: integer {v} not exact as a double")
        out.append(format_number(float(v)))
    elif isinstance(v, float):
        out.append(format_number(v))
    elif isinstance(v, str):
        out.append(_string(v))
    elif isinstance(v, list):
        out.append("[")
        for i, e in enumerate(v):
            if i:
                out.append(",")
            _write(e, out)
        out.append("]")
    elif isinstance(v, dict):
        if not all(isinstance(k, str) for k in v):
            raise CanonicalJSONError("jcs: object keys must be strings")
        out.append("{")
        for i, k in enumerate(sorted(v, key=_utf16_key)):
            if i:
                out.append(",")
            out.append(_string(k))
            out.append(":")
            _write(v[k], out)
        out.append("}")
    else:
        raise CanonicalJSONError(f"jcs: unsupported type {type(v).__name__}")


def canonical_json(v: Any) -> bytes:
    """Serialise a tree of None, bool, int, float, str, list and dict as RFC 8785 UTF-8 bytes."""
    out: list[str] = []
    _write(v, out)
    return "".join(out).encode("utf-8")
