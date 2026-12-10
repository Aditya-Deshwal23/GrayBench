"""The console's testbed run (D-067 (4); ui-context.md Amendment 2026-12-10-UI-A3).

The only module of the console API that starts a process or writes a file. It runs exactly one
allow-listed profile: ``tools/it/test_svc_healthy.sh`` unchanged, with an environment fixed here
(mode it, seed 69011, 50 req/s, 60 s, no warm-up, sampler on). Nothing from a request reaches the
command line or the environment: the request names the profile and confirms, nothing else.

Everything written stays under ``.graybench-data/console-demo/`` (git-ignored): per run
``record.json`` (this module's record), ``output.log`` (the script's stdout and stderr) and
``it/<script run id>/`` (the script's own outputs); ``requests.jsonl`` logs every start request
(started, refused, conflict); ``active.json`` marks the one active run. The preflight and the
cleanup check read the cluster with ``kubectl get`` only (``console.api.testbed.kubectl_get``).
The console never runs a mutating kubectl command and never reads Secrets or ConfigMaps: the
script's own exit trap deletes its loadgen Job and ConfigMap (also when the console stops an
overlong run with SIGTERM), and anything left is reported with the commands that remove it.

A run is a development-machine functional check, never a measurement (D-042) and never
experiment, B0, pilot, A/A, calibration or admission data.
"""

from __future__ import annotations

import json
import os
import platform
import re
import signal
import socket
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final, Protocol

from console.api.core import api_time, evidence_info, iso_utc, redact, wall_now
from console.api.models import (
    DemoCheck,
    DemoClassResult,
    DemoCleanup,
    DemoPreflight,
    DemoProfile,
    DemoRecovery,
    DemoResults,
    DemoRun,
    DemoRunList,
    DemoRunView,
    DemoScriptCheck,
    DemoStatus,
    DemoStep,
    DemoStepState,
    LineRef,
    Source,
    TimeStamp,
)
from console.api.repo import Repo
from console.api.testbed import KubectlError, kubectl_get

# ---------------------------------------------------------------- the one profile (D-067 (4))

PROFILE_ID: Final = "healthy-functional-check"
SCRIPT = "tools/it/test_svc_healthy.sh"
SEED = 69011
RATE_PER_S = 50.0
DURATION_S = 60.0
WARMUP_S = 0.0
HARD_LIMIT_S = 900.0
TERM_GRACE_S = 180.0
DATA_SUBDIR = "console-demo"
NAMESPACE = "graybench"
EG_NAMESPACE = "envoy-gateway-system"
REQUIRED_PROFILE = "m4"
REQUIRED_HOST = "mac-m5"
DEPLOY_COMMAND = "make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5"
LABEL = "Testbed run — development machine, functional check, not a measurement"
EVIDENCE: Final = "K8S-dev"
DECISION_ROW = "| D-067 |"
TRACKER = "progress-tracker.md"
# The script's environment: these fixed values plus SVC_IT_OUT_SUBDIR (the run's own folder).
FIXED_ENV: Mapping[str, str] = {
    "SVC_IT_MODE": "it",
    "SVC_IT_SEED": str(SEED),
    "SVC_IT_RATE": "50",
    "SVC_IT_DURATION_S": "60",
    "SVC_IT_WARMUP_S": "0",
    "SVC_IT_SAMPLER": "on",
}
# Inherited from the API process only so that the script finds its tools (kubectl, docker, kind,
# python3, caffeinate) and the user's kube config; nothing else is passed through.
INHERITED_ENV = (
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "TMPDIR",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "KUBECONFIG",
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_CONFIG",
)
PMSET = ("pmset", "-g", "batt")
RUN_ID = re.compile(r"console-\d{8}t\d{6}z-[0-9a-f]{6}")
POLL_S = 0.5
LOG_TAIL = 200
LINE_MAX = 400
LIST_MAX = 50
ELAPSED_NOTE = "API host wall clock: time since the console started the script"

ENVOY_LABELS = {
    "gateway.envoyproxy.io/owning-gateway-name": "graybench",
    "gateway.envoyproxy.io/owning-gateway-namespace": "graybench",
}
STEP_TITLES = {
    "preflight": "Preflight",
    "pods": "Pod check",
    "load": "Load (50 req/s for 60 s)",
    "checks": "Result checks",
    "cleanup": "Cleanup",
}

# The script's own output lines (tools/it/test_svc_healthy.sh).
_RUN_LINE = re.compile(r"^run (it-svc-healthy-\d{8}t\d{6}z) \(it\): ")
_CHECK_LINE = re.compile(r"^check (\w+): (PASS|FAIL) ?(.*)$")
_FINAL_LINE = re.compile(r"^IT svc_healthy(?: \(it\))?: (PASS|FAIL)\b ?(.*)$")


class DemoError(RuntimeError):
    """A start request that cannot be served (conflict or refused preflight)."""

    def __init__(self, kind: str, message: str, preflight: DemoPreflight | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.preflight = preflight


# ------------------------------------------------------------------------- system access


class Probe(Protocol):
    def system(self) -> str: ...

    def ac_power(self) -> tuple[bool | None, str]: ...

    def kube(self, kinds: tuple[str, ...], namespace: str) -> list[dict[str, object]]: ...

    def alive(self, pid: int) -> bool: ...


class Process(Protocol):
    pid: int

    def running(self) -> bool: ...

    def exit_code(self) -> int | None: ...

    def group_alive(self) -> bool: ...

    def terminate(self) -> None: ...

    def kill(self) -> None: ...


class Launcher(Protocol):
    def start(self, argv: list[str], env: dict[str, str], cwd: Path, log: Path) -> Process: ...


@dataclass
class SystemProbe:
    """The real host: platform, pmset (read-only), kubectl get, process liveness."""

    repo: Repo

    def system(self) -> str:
        return platform.system()

    def ac_power(self) -> tuple[bool | None, str]:
        try:
            done = subprocess.run(list(PMSET), capture_output=True, timeout=3, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            return None, f"pmset could not run ({type(error).__name__})"
        first = (done.stdout.decode("utf-8", "replace").strip().splitlines() or [""])[0].strip()
        if done.returncode != 0 or not first:
            return None, "pmset gave no power source"
        return "AC Power" in first, first

    def kube(self, kinds: tuple[str, ...], namespace: str) -> list[dict[str, object]]:
        data = json.loads(kubectl_get(self.repo.settings, kinds, namespace))
        items = data.get("items") if isinstance(data, dict) else None
        return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []

    def alive(self, pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True


class ChildProcess:
    """A run this API process started: its own session, so the whole group can be signalled."""

    def __init__(self, popen: subprocess.Popen[bytes]) -> None:
        self._popen = popen
        self.pid = popen.pid

    def running(self) -> bool:
        return self._popen.poll() is None

    def exit_code(self) -> int | None:
        return self._popen.poll()

    def group_alive(self) -> bool:
        """Any process left in the run's session (on macOS the script re-runs itself under
        caffeinate, so its exit trap can still be deleting the Job after the first pid ended)."""
        try:
            os.killpg(self.pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def _signal(self, sig: signal.Signals) -> None:
        try:
            os.killpg(self.pid, sig)
        except ProcessLookupError:
            pass

    def terminate(self) -> None:
        self._signal(signal.SIGTERM)

    def kill(self) -> None:
        self._signal(signal.SIGKILL)


class AttachedProcess:
    """A run started by an earlier API process: only its pid is known. It is never signalled
    (the pid could belong to another program by now); the exit code is unknown."""

    def __init__(self, pid: int, probe: Probe) -> None:
        self.pid = pid
        self._probe = probe

    def running(self) -> bool:
        return self._probe.alive(self.pid)

    def exit_code(self) -> int | None:
        return None

    def group_alive(self) -> bool:
        return False

    def terminate(self) -> None:
        return None

    def kill(self) -> None:
        return None


class PopenLauncher:
    def start(self, argv: list[str], env: dict[str, str], cwd: Path, log: Path) -> Process:
        with log.open("ab") as out:
            popen = subprocess.Popen(
                argv,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                close_fds=True,
            )
        return ChildProcess(popen)


# ------------------------------------------------------------------------------- helpers


def _dict(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _num(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _ready(pod: Mapping[str, object]) -> bool:
    status = _dict(pod.get("status"))
    return any(
        _dict(c).get("type") == "Ready" and _dict(c).get("status") == "True"
        for c in _list(status.get("conditions"))
    )


def _labels(item: Mapping[str, object]) -> dict[str, object]:
    return _dict(_dict(item.get("metadata")).get("labels"))


def _name(item: Mapping[str, object]) -> str:
    return str(_dict(item.get("metadata")).get("name", ""))


def _live(items: list[dict[str, object]]) -> list[dict[str, object]]:
    return [i for i in items if not _dict(i.get("metadata")).get("deletionTimestamp")]


@dataclass(frozen=True)
class LogMarks:
    """Markers of the script's progress in its output: its run id, check lines and final line."""

    script_run_id: str | None
    checks: list[DemoScriptCheck]
    final: tuple[bool, str] | None

    def check(self, name: str) -> DemoScriptCheck | None:
        return next((c for c in self.checks if c.name == name), None)


def parse_log(lines: list[str]) -> LogMarks:
    script_run_id: str | None = None
    checks: list[DemoScriptCheck] = []
    final: tuple[bool, str] | None = None
    for line in lines:
        if script_run_id is None and (m := _RUN_LINE.match(line)):
            script_run_id = m.group(1)
        elif m := _CHECK_LINE.match(line):
            checks.append(
                DemoScriptCheck(name=m.group(1), passed=m.group(2) == "PASS", detail=m.group(3))
            )
        elif m := _FINAL_LINE.match(line):
            final = (m.group(1) == "PASS", f"{m.group(1)} {m.group(2)}".strip())
    return LogMarks(script_run_id, checks, final)


# ------------------------------------------------------------------------------- manager


@dataclass
class _Active:
    run_id: str
    process: Process


class DemoManager:
    """Preflight, start, watch and report console testbed runs (one at a time)."""

    def __init__(
        self,
        repo: Repo,
        current_run_state: Callable[[], str],
        *,
        probe: Probe | None = None,
        launcher: Launcher | None = None,
        clock: Callable[[], datetime] = wall_now,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        hard_limit_s: float = HARD_LIMIT_S,
        term_grace_s: float = TERM_GRACE_S,
        poll_s: float = POLL_S,
    ) -> None:
        self.repo = repo
        self.root = repo.settings.root
        self.data_dir = repo.settings.run_data_dir / DATA_SUBDIR
        self._current_run_state = current_run_state
        self.probe: Probe = probe or SystemProbe(repo)
        self.launcher: Launcher = launcher or PopenLauncher()
        self.clock = clock
        self.monotonic = monotonic
        self.sleep = sleep
        self.hard_limit_s = hard_limit_s
        self.term_grace_s = term_grace_s
        self.poll_s = poll_s
        self._lock = threading.Lock()
        self._active: _Active | None = None
        self._threads: list[threading.Thread] = []
        self._reattach()

    # -- paths and records ------------------------------------------------------------------

    def _run_dir(self, run_id: str) -> Path:
        if not RUN_ID.fullmatch(run_id):
            raise ValueError(f"not a console run id: {run_id!r}")
        return self.data_dir / run_id

    def _rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def _write_json(self, path: Path, value: object) -> None:
        path.relative_to(self.data_dir)  # writes stay inside .graybench-data/console-demo/
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.tmp")
        tmp.write_text(json.dumps(value, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def _read_record(self, run_id: str) -> dict[str, object] | None:
        try:
            value = json.loads((self._run_dir(run_id) / "record.json").read_text("utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) else None

    def _update_record(self, run_id: str, **fields: object) -> dict[str, object]:
        record = self._read_record(run_id) or {}
        record.update(fields)
        self._write_json(self._run_dir(run_id) / "record.json", record)
        return record

    def _audit(self, outcome: str, **fields: object) -> None:
        row = {"at": iso_utc(self.clock()), "outcome": outcome, "profile": PROFILE_ID, **fields}
        self.data_dir.mkdir(parents=True, exist_ok=True)
        with (self.data_dir / "requests.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, sort_keys=True) + "\n")

    def _log_lines(self, run_id: str) -> list[str]:
        try:
            text = (self._run_dir(run_id) / "output.log").read_text("utf-8", errors="replace")
        except OSError:
            return []
        return text.splitlines()

    def _clean(self, line: str) -> str:
        out = redact(line, self.root)
        host = socket.gethostname()
        if host and len(host) > 3:
            out = out.replace(host, "<host>")
        return out if len(out) <= LINE_MAX else out[: LINE_MAX - 1] + "…"

    # -- facts ---------------------------------------------------------------------------------

    def _deploy_record(self) -> dict[str, object] | None:
        path = self.repo.settings.run_data_dir / "deploy-records" / "latest.json"
        try:
            value = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return None
        return value if isinstance(value, dict) else None

    def _machine(self) -> str:
        record = self._deploy_record() or {}
        facts = _dict(record.get("host_facts"))
        cpu, ncpu = facts.get("cpu_model"), _int(facts.get("docker_ncpu"))
        if isinstance(cpu, str) and ncpu:
            return f"this Mac ({cpu}; kind on Docker with {ncpu} CPUs, profile M4)"
        return "this Mac (development machine)"

    def _decision(self) -> LineRef:
        try:
            lines = (self.root / TRACKER).read_text("utf-8").splitlines()
        except OSError:
            return LineRef(path=TRACKER)
        line = next((i for i, text in enumerate(lines, 1) if text.startswith(DECISION_ROW)), None)
        return LineRef(path=TRACKER, line=line)

    def profile(self) -> DemoProfile:
        return DemoProfile(
            id=PROFILE_ID,
            title="Healthy functional check",
            description=(
                "Sends load through both Envoy gateways to the five service pods with every "
                "request class, then checks that all pods are Ready, every request was sent, "
                "each class's p99 is within its target, no request failed and every response "
                "names a current pod. No fault, no picker, no routing change."
            ),
            target_context=self.repo.settings.kube_context,
            namespace=NAMESPACE,
            machine=self._machine(),
            script=SCRIPT,
            mode=FIXED_ENV["SVC_IT_MODE"],
            seed=SEED,
            rate_per_s=RATE_PER_S,
            duration_s=DURATION_S,
            warmup_s=WARMUP_S,
            fault="none",
            routing="Envoy's own balancing (Envoy Gateway default); no picker in the path",
            output_dir=f".graybench-data/{DATA_SUBDIR}/<run id>/",
            creates=[
                f"one loadgen Job and its ConfigMap in namespace {NAMESPACE}, deleted by the "
                "script when it ends",
            ],
            hard_limit_s=self.hard_limit_s,
            label=LABEL,
            evidence=evidence_info(EVIDENCE),
            decision=self._decision(),
        )

    # -- preflight -----------------------------------------------------------------------------

    def preflight(self) -> DemoPreflight:
        checks = self._checks()
        refused = [c for c in checks if c.passed is not True]
        active = self._active.run_id if self._active else None
        refusal = None
        if refused:
            first = refused[0]
            refusal = f"{first.title}: {first.detail}"
        return DemoPreflight(
            generated_at=self.repo.now(),
            sources=self._preflight_sources(),
            profile=self.profile(),
            ready=not refused,
            refusal=refusal,
            checks=checks,
            active_run=active,
        )

    def _preflight_sources(self) -> list[Source]:
        out: list[Source] = []
        for rel in (
            ".graybench-data/deploy-records/latest.json",
            "bin/image/svc.ref",
            "bin/image/loadgen.ref",
            SCRIPT,
        ):
            snap = self.repo.files.snapshot(rel)
            if snap is not None:
                out.append(
                    Source(
                        kind="file",
                        path=rel,
                        sha256=snap.sha256,
                        evidence=None,
                        observed_at=snap.observed_at,
                    )
                )
        out.append(
            Source(
                kind="kubectl",
                path=f"{self.repo.settings.kube_context}: pods, jobs, routing policies (get only)",
                evidence=EVIDENCE,
                observed_at=self.repo.now(),
            )
        )
        return out

    def _checks(self) -> list[DemoCheck]:
        deploy_fix = DemoRecovery(
            text="Deploy the testbed with the Mac's profile M4, then check again.",
            command=DEPLOY_COMMAND,
        )
        checks: list[DemoCheck] = []

        system = self.probe.system()
        checks.append(
            DemoCheck(
                id="host",
                title="Mac development machine",
                passed=system == "Darwin",
                detail=(
                    "macOS host"
                    if system == "Darwin"
                    else f"this host runs {system or 'an unknown system'}; console testbed runs "
                    "are allowed on the Mac development machine only"
                ),
                recovery=None
                if system == "Darwin"
                else DemoRecovery(text="Use the Mac development machine.", command=None),
            )
        )

        if system == "Darwin":
            on_ac, power = self.probe.ac_power()
            checks.append(
                DemoCheck(
                    id="power",
                    title="On the charger",
                    passed=on_ac,
                    detail=(
                        f"{power} (the check refuses to run on battery)"
                        if on_ac is not True
                        else power
                    ),
                    recovery=None
                    if on_ac
                    else DemoRecovery(text="Connect the charger, then check again.", command=None),
                )
            )

        kubectl = self.repo.settings.kubectl
        script = self.root / SCRIPT
        tools_ok = kubectl.is_file() and script.is_file() and os.access(script, os.X_OK)
        checks.append(
            DemoCheck(
                id="tools",
                title="Tools installed",
                passed=tools_ok,
                detail=(
                    f"pinned kubectl and {SCRIPT} present"
                    if tools_ok
                    else "the pinned kubectl (.tools/bin/kubectl) or the check script is missing"
                ),
                recovery=None
                if tools_ok
                else DemoRecovery(text="Install the pinned tools.", command="make tools"),
            )
        )

        record = self._deploy_record()
        deploy_ok, deploy_detail = self._deploy_check(record)
        checks.append(
            DemoCheck(
                id="deploy",
                title="Testbed deployed for this Mac",
                passed=deploy_ok,
                detail=deploy_detail,
                recovery=None if deploy_ok else deploy_fix,
            )
        )

        svc_ref = self._ref("svc")
        loadgen_ref = self._ref("loadgen")
        deployed_svc = _dict(_dict(_dict(record).get("images")).get("svc")).get("ref")
        images_ok = bool(svc_ref and loadgen_ref and svc_ref == deployed_svc)
        if not (svc_ref and loadgen_ref):
            images_detail = "bin/image/svc.ref or bin/image/loadgen.ref is missing"
        elif svc_ref != deployed_svc:
            images_detail = f"images were rebuilt after the last deploy ({svc_ref} is not deployed)"
        else:
            images_detail = f"svc image {svc_ref} is the deployed one; loadgen image {loadgen_ref}"
        checks.append(
            DemoCheck(
                id="images",
                title="Images built and deployed",
                passed=images_ok,
                detail=images_detail,
                recovery=None if images_ok else deploy_fix,
            )
        )

        checks.extend(self._cluster_checks(svc_ref, deploy_fix))
        return checks

    def _deploy_check(self, record: dict[str, object] | None) -> tuple[bool, str]:
        if record is None:
            return False, "no deploy record (.graybench-data/deploy-records/latest.json)"
        problems = []
        if record.get("profile") != REQUIRED_PROFILE:
            problems.append(f"profile {record.get('profile')!r}, needs {REQUIRED_PROFILE!r}")
        if record.get("host") != REQUIRED_HOST:
            problems.append(f"host {record.get('host')!r}, needs {REQUIRED_HOST!r}")
        if record.get("experiment"):
            problems.append(f"experiment overlay {record.get('experiment')!r} is deployed")
        if record.get("calibration_only"):
            problems.append("a calibration-only deploy")
        if record.get("env_overrides"):
            problems.append("deployed with environment overrides")
        if problems:
            return False, "; ".join(problems)
        git = _dict(record.get("git"))
        head = str(git.get("head") or "")[:7] or "unknown"
        state = "clean" if git.get("dirty") is False else "with local changes"
        return True, (
            f"profile {REQUIRED_PROFILE}, host {REQUIRED_HOST}, no experiment overlay; deployed "
            f"{record.get('time_utc', 'at an unknown time')} from commit {head} ({state})"
        )

    def _ref(self, name: str) -> str | None:
        try:
            first = (self.root / "bin" / "image" / f"{name}.ref").read_text("utf-8").split()
        except OSError:
            return None
        return first[0] if first else None

    def _cluster_checks(self, svc_ref: str | None, deploy_fix: DemoRecovery) -> list[DemoCheck]:
        try:
            pods = _live(self.probe.kube(("pods",), NAMESPACE))
            envoy = _live(self.probe.kube(("pods",), EG_NAMESPACE))
            jobs = self.probe.kube(("jobs.batch",), NAMESPACE)
            policies = self.probe.kube(
                (
                    "envoyextensionpolicies.gateway.envoyproxy.io",
                    "backendtrafficpolicies.gateway.envoyproxy.io",
                ),
                NAMESPACE,
            )
        except (KubectlError, ValueError) as error:
            reason = str(error) or type(error).__name__
            not_checked = "not checked: the cluster did not answer"
            return [
                DemoCheck(
                    id="cluster",
                    title="Cluster answers",
                    passed=False,
                    detail=f"{self.repo.settings.kube_context}: {reason}",
                    recovery=DemoRecovery(
                        text="Start Docker Desktop, then bring the kind cluster up.",
                        command="make kind-up",
                    ),
                ),
                DemoCheck(
                    id="workloads",
                    title="Workloads Ready",
                    passed=None,
                    detail=not_checked,
                    recovery=None,
                ),
                DemoCheck(
                    id="routing",
                    title="Baseline routing",
                    passed=None,
                    detail=not_checked,
                    recovery=None,
                ),
                self._idle_check(None),
            ]
        checks = [
            DemoCheck(
                id="cluster",
                title="Cluster answers",
                passed=True,
                detail=f"{self.repo.settings.kube_context} answered kubectl get",
                recovery=None,
            )
        ]

        def app(pod: dict[str, object]) -> object:
            return _labels(pod).get("app.kubernetes.io/name")

        svc = [p for p in pods if app(p) == "svc"]
        svc_ready = [p for p in svc if _ready(p)]
        wrong_image = [
            _name(p)
            for p in svc
            for c in _list(_dict(p.get("spec")).get("containers"))
            if _dict(c).get("name") == "svc" and _dict(c).get("image") != svc_ref
        ]
        others = {
            name: any(app(p) == name and _ready(p) for p in pods)
            for name in ("depstub", "postgres")
        }
        gateways = [
            p for p in envoy if all(_labels(p).get(k) == v for k, v in ENVOY_LABELS.items())
        ]
        gw_ready = [p for p in gateways if _ready(p)]
        problems = []
        if len(svc) != 5 or len(svc_ready) != 5:
            problems.append(f"{len(svc_ready)} of {len(svc)} svc pods Ready (needs 5 of 5)")
        if wrong_image:
            problems.append(f"svc pods not on {svc_ref}: {', '.join(sorted(wrong_image))}")
        problems += [f"{name} not Ready" for name, ok in others.items() if not ok]
        if len(gw_ready) != 2:
            problems.append(f"{len(gw_ready)} Envoy gateway pods Ready (needs 2)")
        checks.append(
            DemoCheck(
                id="workloads",
                title="Workloads Ready",
                passed=not problems,
                detail="; ".join(problems)
                if problems
                else "5 of 5 svc pods Ready on the deployed image; depstub, Postgres and "
                "2 Envoy gateway pods Ready",
                recovery=deploy_fix if problems else None,
            )
        )
        arm_objects = sorted(f"{i.get('kind', 'policy')} {_name(i)}" for i in policies)
        checks.append(
            DemoCheck(
                id="routing",
                title="Baseline routing",
                passed=not arm_objects,
                detail=f"routing arm applied: {', '.join(arm_objects)}"
                if arm_objects
                else "no EnvoyExtensionPolicy or BackendTrafficPolicy: Envoy's own balancing",
                recovery=DemoRecovery(
                    text="Roll the arm back to baseline routing, then check again.",
                    command=".venv/bin/graybench arms rollback",
                )
                if arm_objects
                else None,
            )
        )
        loadgen = sorted(
            _name(j) for j in _live(jobs) if _labels(j).get("app.kubernetes.io/name") == "loadgen"
        )
        checks.append(self._idle_check(loadgen))
        return checks

    def _idle_check(self, loadgen_jobs: list[str] | None) -> DemoCheck:
        problems = []
        if self._active is not None:
            problems.append(f"console run {self._active.run_id} is still running")
        if self._current_run_state() == "running":
            problems.append("a runner experiment run is in progress")
        if loadgen_jobs:
            problems.append(f"loadgen Job present: {', '.join(loadgen_jobs)}")
        if problems:
            return DemoCheck(
                id="idle",
                title="Nothing else running",
                passed=False,
                detail="; ".join(problems),
                recovery=DemoRecovery(
                    text="Wait for the other run to finish; the console never stops it.",
                    command=None,
                ),
            )
        if loadgen_jobs is None:
            return DemoCheck(
                id="idle",
                title="Nothing else running",
                passed=None,
                detail="not checked in the cluster: the cluster did not answer",
                recovery=None,
            )
        return DemoCheck(
            id="idle",
            title="Nothing else running",
            passed=True,
            detail="no console run, no runner run, no loadgen Job",
            recovery=None,
        )

    # -- start ---------------------------------------------------------------------------------

    def start(self) -> DemoRunView:
        if not self._lock.acquire(blocking=False):
            self._audit("conflict", reason="another start request is being handled")
            raise DemoError("conflict", "another start request is being handled")
        try:
            if self._active is not None or (self.data_dir / "active.json").exists():
                active = self._active.run_id if self._active else self._active_file_run()
                self._audit("conflict", active_run=active)
                raise DemoError("conflict", f"console run {active} is still running")
            preflight = self.preflight()
            if not preflight.ready:
                self._audit("refused", refusal=preflight.refusal)
                raise DemoError("refused", preflight.refusal or "preflight refused", preflight)
            run_id = self._new_run_id()
            run_dir = self._run_dir(run_id)
            run_dir.mkdir(parents=True, exist_ok=False)
            started = self.clock()
            record: dict[str, object] = {
                "format": "graybench-console-run v1",
                "run_id": run_id,
                "profile_id": PROFILE_ID,
                "status": "running",
                "started_at": iso_utc(started),
                "machine": self._machine(),
                "seed": SEED,
                "rate_per_s": RATE_PER_S,
                "duration_s": DURATION_S,
                "script": SCRIPT,
                "environment": {**FIXED_ENV, "SVC_IT_OUT_SUBDIR": f"{DATA_SUBDIR}/{run_id}/it"},
                "preflight": [c.model_dump() for c in preflight.checks],
                "markers": {},
            }
            self._write_json(run_dir / "record.json", record)
            try:
                process = self.launcher.start(
                    [str(self.root / SCRIPT)],
                    self._environment(run_id),
                    self.root,
                    run_dir / "output.log",
                )
            except OSError as error:
                self._update_record(
                    run_id,
                    status="failed",
                    ended_at=iso_utc(self.clock()),
                    failure=f"the script could not start ({type(error).__name__})",
                    cleanup={
                        "state": "confirmed",
                        "detail": "nothing was started",
                        "leftovers": [],
                        "commands": [],
                    },
                )
                self._audit("failed_to_start", run_id=run_id)
                return DemoRunView(generated_at=self.repo.now(), sources=[], run=self._run(run_id))
            self._update_record(run_id, pid=process.pid)
            self._write_json(self.data_dir / "active.json", {"run_id": run_id, "pid": process.pid})
            self._active = _Active(run_id, process)
            self._audit("started", run_id=run_id, pid=process.pid)
            self._watch(run_id, process, attached=False)
            return self.run_view(run_id)
        finally:
            self._lock.release()

    def _new_run_id(self) -> str:
        stamp = self.clock().strftime("%Y%m%dt%H%M%Sz")
        return f"console-{stamp}-{uuid.uuid4().hex[:6]}"

    def _environment(self, run_id: str) -> dict[str, str]:
        env = {k: os.environ[k] for k in INHERITED_ENV if k in os.environ}
        env.update(FIXED_ENV)
        env["SVC_IT_OUT_SUBDIR"] = f"{DATA_SUBDIR}/{run_id}/it"
        return env

    def _active_file_run(self) -> str | None:
        try:
            value = json.loads((self.data_dir / "active.json").read_text("utf-8"))
        except (OSError, ValueError):
            return None
        run_id = value.get("run_id") if isinstance(value, dict) else None
        return run_id if isinstance(run_id, str) else None

    # -- watching ------------------------------------------------------------------------------

    def _watch(self, run_id: str, process: Process, *, attached: bool) -> None:
        thread = threading.Thread(
            target=self._monitor,
            args=(run_id, process, attached),
            name=f"console-run-{run_id}",
            daemon=True,
        )
        self._threads.append(thread)
        thread.start()

    def _monitor(self, run_id: str, process: Process, attached: bool) -> None:
        started_mono = self.monotonic()
        stopped = killed = lost = False
        term_at = 0.0
        while process.running():
            self._observe(run_id)
            now = self.monotonic()
            if attached:
                # Never signal a pid this process did not start; give up watching after the limit.
                if self._wall_elapsed(run_id) > self.hard_limit_s + self.term_grace_s:
                    lost = True
                    break
            elif not stopped and now - started_mono > self.hard_limit_s:
                stopped = True
                term_at = now
                process.terminate()
            elif stopped and not killed and now - term_at > self.term_grace_s:
                killed = True
                process.kill()
            self.sleep(self.poll_s)
        # The first pid has ended; wait until the whole session is gone (the exit trap may still
        # be deleting the Job), at most the grace period; a run the console stopped is then killed.
        drain_until = self.monotonic() + self.term_grace_s
        while not lost and process.group_alive() and self.monotonic() < drain_until:
            self._observe(run_id)
            self.sleep(self.poll_s)
        if stopped and not killed and process.group_alive():
            killed = True
            process.kill()
        self._observe(run_id)
        self._finalize(
            run_id,
            process.exit_code(),
            stopped=stopped,
            killed=killed,
            lost=lost,
            attached=attached,
        )

    def _wall_elapsed(self, run_id: str) -> float:
        record = self._read_record(run_id) or {}
        try:
            started = datetime.fromisoformat(str(record.get("started_at")).replace("Z", "+00:00"))
        except ValueError:
            return float("inf")
        return (self.clock() - started).total_seconds()

    def _observe(self, run_id: str) -> None:
        """First-seen API wall times of the script's progress markers (for the step display)."""
        record = self._read_record(run_id)
        if record is None:
            return
        markers = dict(_dict(record.get("markers")))
        marks = parse_log(self._log_lines(run_id))
        seen = {
            "pods_done": marks.check("svc_pods") is not None,
            "load_started": marks.script_run_id is not None,
            "load_done": marks.check("job") is not None,
            "final": marks.final is not None,
        }
        changed = False
        for key, value in seen.items():
            if value and key not in markers:
                markers[key] = iso_utc(self.clock())
                changed = True
        if changed:
            self._update_record(run_id, markers=markers)

    def _finalize(
        self,
        run_id: str,
        exit_code: int | None,
        *,
        stopped: bool,
        killed: bool,
        lost: bool,
        attached: bool,
    ) -> None:
        marks = parse_log(self._log_lines(run_id))
        final = marks.final
        status: DemoStatus
        failure: str | None = None
        summary = final[1] if final else None
        if stopped:
            status = "stopped"
            failure = f"stopped by the console after {self.hard_limit_s:g} s (hard limit); " + (
                "the script did not end after SIGTERM and was killed"
                if killed
                else "SIGTERM let the script's exit trap run its cleanup"
            )
        elif lost:
            status = "interrupted"
            failure = "the console API restarted during the run and lost track of it"
        elif final is not None and final[0] and exit_code in (0, None):
            status = "passed"
        elif final is not None and final[0]:
            status = "failed"
            failure = f"the check printed {final[1]} but the script exited with code {exit_code}"
        elif final is not None:
            status = "failed"
            failure = f"the check reported {final[1]}"
        elif attached:
            status = "interrupted"
            failure = (
                "the console API restarted during the run; the script ended without its final line"
            )
        else:
            status = "failed"
            failure = f"the script ended with exit code {exit_code} before reporting a result"
        cleanup = self._cleanup_check()
        self._update_record(
            run_id,
            status=status,
            ended_at=iso_utc(self.clock()),
            exit_code=exit_code,
            summary=summary,
            failure=failure,
            script_run_id=marks.script_run_id,
            cleanup=cleanup.model_dump(),
        )
        try:
            (self.data_dir / "active.json").unlink()
        except FileNotFoundError:
            pass
        if self._active is not None and self._active.run_id == run_id:
            self._active = None

    def _cleanup_check(self) -> DemoCleanup:
        kubectl = f".tools/bin/kubectl --context {self.repo.settings.kube_context} -n {NAMESPACE}"
        try:
            jobs = _live(self.probe.kube(("jobs.batch",), NAMESPACE))
        except (KubectlError, ValueError) as error:
            return DemoCleanup(
                state="not_checked",
                detail=f"the cluster did not answer ({error}); the script's exit trap deletes "
                "its loadgen Job and ConfigMap, but the console could not confirm it",
                leftovers=[],
                commands=[f"{kubectl} get jobs -l app.kubernetes.io/name=loadgen"],
            )
        left = sorted(
            _name(j) for j in jobs if _labels(j).get("app.kubernetes.io/name") == "loadgen"
        )
        if not left:
            return DemoCleanup(
                state="confirmed",
                detail=f"no loadgen Job remains in namespace {NAMESPACE} (kubectl get); the "
                "script deletes its ConfigMap in the same step (the console does not read "
                "ConfigMaps)",
                leftovers=[],
                commands=[],
            )
        commands = []
        for name in left:
            commands.append(f"{kubectl} delete job {name} --ignore-not-found")
            commands.append(f"{kubectl} delete configmap {name} --ignore-not-found")
        return DemoCleanup(
            state="leftovers",
            detail=f"loadgen Job still present after the run: {', '.join(left)}; the console "
            "does not delete it — run the commands below",
            leftovers=left,
            commands=commands,
        )

    def _reattach(self) -> None:
        run_id = self._active_file_run()
        if run_id is None or not RUN_ID.fullmatch(run_id):
            return
        record = self._read_record(run_id) or {}
        pid = _int(record.get("pid"))
        if pid is None:
            return
        process = AttachedProcess(pid, self.probe)
        self._active = _Active(run_id, process)
        self._watch(run_id, process, attached=True)

    # -- views ---------------------------------------------------------------------------------

    def run_ids(self) -> list[str]:
        if not self.data_dir.is_dir():
            return []
        ids = [p.name for p in self.data_dir.iterdir() if RUN_ID.fullmatch(p.name)]
        return sorted(ids, reverse=True)[:LIST_MAX]

    def exists(self, run_id: str) -> bool:
        return bool(RUN_ID.fullmatch(run_id)) and (self._run_dir(run_id) / "record.json").is_file()

    def run_view(self, run_id: str) -> DemoRunView:
        run = self._run(run_id, with_log=True)
        return DemoRunView(
            generated_at=self.repo.now(), sources=self._run_sources(run_id, run), run=run
        )

    def runs(self) -> DemoRunList:
        runs = [self._run(r, with_log=False) for r in self.run_ids()]
        return DemoRunList(
            generated_at=self.repo.now(),
            sources=[
                Source(
                    kind="file",
                    path=f".graybench-data/{DATA_SUBDIR}/",
                    evidence=EVIDENCE,
                    observed_at=self.repo.now(),
                    note="console testbed runs on this machine (git-ignored)",
                )
            ],
            runs=runs,
            active_run=self._active.run_id if self._active else None,
        )

    def _run_sources(self, run_id: str, run: DemoRun) -> list[Source]:
        rels = [
            f"{self._rel(self._run_dir(run_id))}/record.json",
            f"{self._rel(self._run_dir(run_id))}/output.log",
        ]
        if run.script_run_id:
            it = f"{self._rel(self._run_dir(run_id))}/it/{run.script_run_id}"
            rels += [f"{it}/svc_report.json", f"{it}/loadgen_summary.json"]
        out = []
        for rel in rels:
            snap = self.repo.files.snapshot(rel)
            if snap is not None:
                out.append(
                    Source(
                        kind="file",
                        path=rel,
                        sha256=snap.sha256,
                        evidence=EVIDENCE,
                        observed_at=snap.observed_at,
                    )
                )
        return out

    def _stamp(self, value: object) -> TimeStamp | None:
        return (
            TimeStamp(value=value, clock="api_host_wall")
            if isinstance(value, str) and value
            else None
        )

    def _run(self, run_id: str, *, with_log: bool = True) -> DemoRun:
        record = self._read_record(run_id) or {}
        lines = self._log_lines(run_id)
        marks = parse_log(lines)
        markers = _dict(record.get("markers"))
        status_value = record.get("status")
        status: DemoStatus = "interrupted"
        for known in ("running", "passed", "failed", "stopped", "interrupted"):
            if status_value == known:
                status = known
        started = self._stamp(record.get("started_at")) or api_time(self.clock())
        ended = self._stamp(record.get("ended_at"))
        try:
            t0 = datetime.fromisoformat(started.value.replace("Z", "+00:00"))
            t1 = (
                datetime.fromisoformat(ended.value.replace("Z", "+00:00"))
                if ended
                else self.clock()
            )
            elapsed: float | None = round((t1 - t0).total_seconds(), 1)
        except ValueError:
            elapsed = None
        cleanup_value = _dict(record.get("cleanup"))
        cleanup = (
            DemoCleanup.model_validate(cleanup_value)
            if cleanup_value
            else DemoCleanup(
                state="pending",
                detail="checked when the script has ended",
                leftovers=[],
                commands=[],
            )
        )
        results = None
        if marks.script_run_id:
            results = self._results(self._run_dir(run_id) / "it" / marks.script_run_id)
        failure = record.get("failure")
        return DemoRun(
            run_id=run_id,
            profile_id=str(record.get("profile_id", PROFILE_ID)),
            status=status,
            label=LABEL,
            evidence=evidence_info(EVIDENCE),
            machine=str(record.get("machine", "this Mac (development machine)")),
            seed=_int(record.get("seed")) or SEED,
            rate_per_s=_num(record.get("rate_per_s")) or RATE_PER_S,
            planned_load_s=_num(record.get("duration_s")) or DURATION_S,
            started_at=started,
            ended_at=ended,
            elapsed_s=elapsed,
            elapsed_note=ELAPSED_NOTE,
            load_started_at=self._stamp(markers.get("load_started")),
            script_run_id=marks.script_run_id,
            exit_code=_int(record.get("exit_code")),
            summary=marks.final[1] if marks.final else None,
            failure=failure if isinstance(failure, str) else None,
            steps=self._steps(status, marks, markers, cleanup, started),
            checks=marks.checks,
            results=results,
            cleanup=cleanup,
            output_dir=f"{self._rel(self._run_dir(run_id))}/",
            log_tail=[self._clean(line) for line in lines[-LOG_TAIL:]] if with_log else [],
        )

    def _steps(
        self,
        status: DemoStatus,
        marks: LogMarks,
        markers: Mapping[str, object],
        cleanup: DemoCleanup,
        started: TimeStamp,
    ) -> list[DemoStep]:
        """Step states from the script's own lines; nothing is inferred beyond what it printed."""
        running = status == "running"
        pods, job = marks.check("svc_pods"), marks.check("job")
        load_began = marks.script_run_id is not None

        def verdict(check: DemoScriptCheck) -> DemoStepState:
            return "done" if check.passed else "failed"

        pods_state: DemoStepState = verdict(pods) if pods else ("active" if running else "failed")
        if job:
            load_state = verdict(job)
        elif load_began:
            load_state = "active" if running else "failed"
        else:
            load_state = "pending" if running else "skipped"
        if job and job.passed and marks.final:
            checks_state: DemoStepState = "done" if marks.final[0] else "failed"
        elif job and job.passed:
            checks_state = "active" if running else "failed"
        else:
            checks_state = "pending" if running else "skipped"
        cleanup_state: DemoStepState
        if running:
            cleanup_state = "pending"
        else:
            cleanup_state = "done" if cleanup.state == "confirmed" else "failed"
        return [
            DemoStep(
                id="preflight",
                title=STEP_TITLES["preflight"],
                state="done",
                started_at=started,
                detail="every preflight check passed before the start",
            ),
            DemoStep(
                id="pods",
                title=STEP_TITLES["pods"],
                state=pods_state,
                started_at=started,
                detail=pods.detail if pods else None,
            ),
            DemoStep(
                id="load",
                title=STEP_TITLES["load"],
                state=load_state,
                started_at=self._stamp(markers.get("load_started")),
                detail=job.detail if job else None,
            ),
            DemoStep(
                id="checks",
                title=STEP_TITLES["checks"],
                state=checks_state,
                started_at=self._stamp(markers.get("load_done")),
                detail=marks.final[1] if marks.final and checks_state != "skipped" else None,
            ),
            DemoStep(
                id="cleanup",
                title=STEP_TITLES["cleanup"],
                state=cleanup_state,
                started_at=self._stamp(markers.get("final")),
                detail=None if running else cleanup.detail,
            ),
        ]

    def _results(self, it_dir: Path) -> DemoResults | None:
        def load(name: str) -> dict[str, object]:
            try:
                value = json.loads((it_dir / name).read_text("utf-8"))
            except (OSError, ValueError):
                return {}
            return value if isinstance(value, dict) else {}

        report, summary = load("svc_report.json"), load("loadgen_summary.json")
        if not report and not summary:
            return None
        window = _dict(summary.get("measured_window"))
        span = [
            v for v in (_num(window.get("start_s")), _num(window.get("end_s"))) if v is not None
        ]
        if len(span) != 2:
            span = [
                v
                for v in (_num(x) for x in _list(report.get("measured_window_s")))
                if v is not None
            ]
        classes = []
        for row in _list(report.get("classes")):
            item = _dict(row)
            p99, target = _num(item.get("p99_ms")), _int(item.get("slo_ms"))
            classes.append(
                DemoClassResult(
                    name=str(item.get("class", "?")),
                    requests=_int(item.get("n")) or 0,
                    non2xx=_int(item.get("non2xx")) or 0,
                    p50_ms=_num(item.get("p50_ms")),
                    p99_ms=p99,
                    mean_ms=_num(item.get("mean_ms")),
                    max_ms=_num(item.get("max_ms")),
                    target_ms=target,
                    p99_within_target=None if p99 is None or target is None else p99 <= target,
                )
            )
        statuses = {
            str(k): v for k, v in _dict(report.get("statuses")).items() if isinstance(v, int)
        }
        return DemoResults(
            window_s=span,
            window_clock="loadgen_mono_us",
            rate_per_s=_num(report.get("rate_per_s")),
            achieved_rate_per_s=_num(window.get("achieved_rate_per_s")),
            scheduled=_int(summary.get("scheduled")),
            sent=_int(summary.get("sent")),
            requests=_int(report.get("requests")),
            statuses=statuses,
            classes=classes,
        )

    def join(self, timeout_s: float) -> None:
        """Tests: wait for the watch threads."""
        for thread in list(self._threads):
            thread.join(timeout_s)
