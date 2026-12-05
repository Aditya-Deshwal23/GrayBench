"""Bounded kubectl subprocess wrapper for runner operations."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KUBECTL = ROOT / ".tools" / "bin" / "kubectl"
DEFAULT_TIMEOUT_S = 60
MAX_READ_ATTEMPTS = 3


class KubectlError(RuntimeError):
    """A kubectl command failed or exceeded its deadline."""


class Kubectl:
    def __init__(
        self, binary: str | Path | None = None, timeout_s: int = DEFAULT_TIMEOUT_S
    ) -> None:
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        self.binary = str(binary or (DEFAULT_KUBECTL if DEFAULT_KUBECTL.exists() else "kubectl"))
        self.timeout_s = timeout_s

    def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
        """Run kubectl; only explicitly read-only operations may be retried."""
        timeout = self.timeout_s if timeout_s is None else timeout_s
        if timeout <= 0:
            raise ValueError("timeout_s must be positive")
        command = [self.binary, *args]
        attempts = MAX_READ_ATTEMPTS if read_only else 1
        for attempt in range(attempts):
            try:
                result = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired:
                detail = f"timed out after {timeout}s"
            except OSError as error:
                raise KubectlError(f"{' '.join(command)}: {error}") from None
            else:
                if result.returncode == 0:
                    return result.stdout
                detail = f"exit {result.returncode}: {result.stderr.strip()}"
            if attempt + 1 == attempts:
                raise KubectlError(f"{' '.join(command)}: {detail}")
        raise AssertionError("unreachable")
