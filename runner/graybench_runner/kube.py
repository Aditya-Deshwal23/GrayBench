"""Bounded kubectl subprocess wrapper for runner operations."""

from __future__ import annotations

import re
import select
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_KUBECTL = ROOT / ".tools" / "bin" / "kubectl"
DEFAULT_TIMEOUT_S = 60
MAX_READ_ATTEMPTS = 3


class KubectlError(RuntimeError):
    """A kubectl command failed or exceeded its deadline."""


class KubectlStreamError(KubectlError):
    """A kubectl log stream ended or timed out before the requested event."""

    def __init__(self, message: str, *, produced_output: bool) -> None:
        super().__init__(message)
        self.produced_output = produced_output


@dataclass(frozen=True)
class StreamObservation:
    event_line: str
    runner_mono: float


def _drain_output(stream: TextIO) -> None:
    for _line in stream:
        pass


@dataclass
class PortForward:
    process: subprocess.Popen[str]
    port: int
    drain_thread: threading.Thread

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.drain_thread.join(timeout=1)

    def __enter__(self) -> PortForward:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


class Kubectl:
    def __init__(
        self,
        binary: str | Path | None = None,
        timeout_s: int = DEFAULT_TIMEOUT_S,
        context: str | None = None,
    ) -> None:
        if timeout_s <= 0:
            raise ValueError("timeout_s must be positive")
        self.binary = str(binary or (DEFAULT_KUBECTL if DEFAULT_KUBECTL.exists() else "kubectl"))
        self.timeout_s = timeout_s
        self.context = context

    def _command(self, *args: str) -> list[str]:
        command = [self.binary]
        if self.context is not None:
            command.extend(("--context", self.context))
        command.extend(args)
        return command

    def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
        """Run kubectl; only explicitly read-only operations may be retried."""
        timeout = self.timeout_s if timeout_s is None else timeout_s
        if timeout <= 0:
            raise ValueError("timeout_s must be positive")
        command = self._command(*args)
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

    def stream_until(
        self,
        *args: str,
        event: str,
        timeout_s: float = 120,
    ) -> StreamObservation:
        if not event or timeout_s <= 0:
            raise ValueError("event and timeout_s must be valid")
        command = self._command(*args)
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as error:
            raise KubectlStreamError(
                f"{' '.join(command)}: {error}", produced_output=False
            ) from None
        if process.stdout is None:
            process.terminate()
            process.wait()
            raise KubectlStreamError(
                "kubectl log stream did not provide output", produced_output=False
            )

        output: list[str] = []
        deadline = time.monotonic() + timeout_s
        try:
            while time.monotonic() < deadline:
                ready, _, _ = select.select(
                    [process.stdout], [], [], min(0.1, deadline - time.monotonic())
                )
                if ready:
                    line = process.stdout.readline()
                    if not line:
                        if process.poll() is not None:
                            remaining = process.stdout.read()
                            if remaining:
                                output.extend(remaining.splitlines())
                                for buffered_line in reversed(output):
                                    if event in buffered_line:
                                        return StreamObservation(buffered_line, time.monotonic())
                            raise KubectlStreamError(
                                f"{' '.join(command)}: stream ended before {event!r}"
                                + (f": {output[-1]}" if output else ""),
                                produced_output=bool(output),
                            )
                        continue
                    output.append(line.rstrip("\n"))
                    observed = time.monotonic()
                    if event in line:
                        return StreamObservation(line.rstrip("\n"), observed)
                elif process.poll() is not None:
                    remaining = process.stdout.read()
                    if remaining:
                        output.extend(remaining.splitlines())
                        for line in reversed(output):
                            if event in line:
                                return StreamObservation(line, time.monotonic())
                    raise KubectlStreamError(
                        f"{' '.join(command)}: stream ended before {event!r}"
                        + (f": {output[-1]}" if output else ""),
                        produced_output=bool(output),
                    )
            raise KubectlStreamError(
                f"{' '.join(command)}: timed out waiting for {event!r}"
                + (f": {output[-1]}" if output else ""),
                produced_output=bool(output),
            )
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

    def start_port_forward(
        self,
        namespace: str,
        resource: str,
        remote_port: int,
        *,
        timeout_s: float = 10,
    ) -> PortForward:
        if not namespace or not resource or remote_port <= 0 or timeout_s <= 0:
            raise ValueError("namespace, resource, remote_port and timeout_s must be valid")
        command = self._command(
            "--request-timeout=10s",
            "-n",
            namespace,
            "port-forward",
            "--address",
            "127.0.0.1",
            resource,
            f":{remote_port}",
        )
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
        except OSError as error:
            raise KubectlError(f"{' '.join(command)}: {error}") from None
        if process.stdout is None:
            process.terminate()
            process.wait()
            raise KubectlError("kubectl port-forward did not provide startup output")

        deadline = time.monotonic() + timeout_s
        try:
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    detail = process.stdout.readline().strip()
                    raise KubectlError(
                        f"{' '.join(command)}: exited before forwarding became ready"
                        + (f": {detail}" if detail else "")
                    )
                ready, _, _ = select.select(
                    [process.stdout], [], [], min(0.1, deadline - time.monotonic())
                )
                if not ready:
                    continue
                line = process.stdout.readline().strip()
                match = re.search(r"^Forwarding from 127\.0\.0\.1:(\d+) -> \d+$", line)
                if match is not None:
                    drain_thread = threading.Thread(
                        target=_drain_output,
                        args=(process.stdout,),
                        daemon=True,
                    )
                    drain_thread.start()
                    return PortForward(process, int(match.group(1)), drain_thread)
            raise KubectlError(f"{' '.join(command)}: port-forward startup timed out")
        except Exception:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            raise
