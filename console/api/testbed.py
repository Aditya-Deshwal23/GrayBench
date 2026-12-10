"""GET /v1/testbed: the live kind topology (kubectl get only) plus static versions and records.

Live part: ``kubectl --context kind-graybench --request-timeout 3s get <kinds> -o json``
(subprocess timeout 5 s) in the GrayBench and Envoy Gateway namespaces. The projection copies only
named fields — names, phase, readiness, restarts, node, image and digest, app labels, Gateway and
HTTPRoute conditions with observedGeneration — never env, args, command, volumes, annotations or
managedFields. Secrets and ConfigMaps are not in the allow-list. Cluster down → the live part is
"unavailable" with the reason; the static parts are still served.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime

from graybench_runner import classes as runner_classes

from console.api.core import Settings, TTLCache, api_time, evidence_info, redact, wall_now
from console.api.experiments import (
    as_dict,
    as_int,
    as_list,
    as_str,
    attempts,
    load_runner,
    runner_ids,
)
from console.api.mdparse import sections, tables
from console.api.models import (
    Condition,
    ContainerInfo,
    DeploymentInfo,
    EGVersion,
    EndpointSliceInfo,
    GatewayClassInfo,
    GatewayInfo,
    HTTPRouteInfo,
    LineRef,
    ListenerInfo,
    LiveTopology,
    NodeInfo,
    PodInfo,
    RecordSection,
    RouteClass,
    RouteParent,
    RouteRule,
    ServiceInfo,
    ServicePort,
    Source,
    Testbed,
    VerbatimRow,
    VersionTable,
)
from console.api.overview import hosts_view
from console.api.planned import planned
from console.api.repo import Repo, SourceLog

VERSIONS = "deploy/VERSIONS.md"
TESTBED_RECORD = "deploy/TESTBED.md"
CLASSES = "deploy/classes.yaml"

CLUSTER_KINDS = ("nodes", "gatewayclasses.gateway.networking.k8s.io")
NAMESPACED_KINDS = (
    "pods",
    "services",
    "deployments.apps",
    "endpointslices.discovery.k8s.io",
    "gateways.gateway.networking.k8s.io",
    "httproutes.gateway.networking.k8s.io",
)
# Read by the console testbed run's preflight and cleanup check only (D-067 (4)): is a loadgen Job
# present, is a routing arm applied. Still `kubectl get -o json`; never Secrets or ConfigMaps.
PREFLIGHT_KINDS = (
    "jobs.batch",
    "envoyextensionpolicies.gateway.envoyproxy.io",
    "backendtrafficpolicies.gateway.envoyproxy.io",
)
ALLOWED_KINDS = frozenset(CLUSTER_KINDS + NAMESPACED_KINDS + PREFLIGHT_KINDS)


class KubectlError(RuntimeError):
    """kubectl is missing, failed or timed out."""


def kubectl_args(settings: Settings, kinds: tuple[str, ...], namespace: str | None) -> list[str]:
    """The only kubectl command line the console builds: get <allow-listed kinds> -o json."""
    if not kinds or any(kind not in ALLOWED_KINDS for kind in kinds):
        raise ValueError(f"kind not allowed: {kinds}")
    if namespace is not None and namespace not in settings.namespaces:
        raise ValueError(f"namespace not allowed: {namespace}")
    args = [
        str(settings.kubectl),
        "--context",
        settings.kube_context,
        "--request-timeout",
        f"{settings.kubectl_request_timeout_s}s",
        "get",
        ",".join(kinds),
        "-o",
        "json",
    ]
    return args + (["-n", namespace] if namespace else [])


def kubectl_get(settings: Settings, kinds: tuple[str, ...], namespace: str | None) -> bytes:
    args = kubectl_args(settings, kinds, namespace)
    if not settings.kubectl.is_file():
        raise KubectlError("kubectl not installed at .tools/bin/kubectl (make tools)")
    try:
        completed = subprocess.run(
            args, capture_output=True, timeout=settings.kubectl_process_timeout_s, check=False
        )
    except subprocess.TimeoutExpired:
        raise KubectlError(
            f"kubectl get timed out after {settings.kubectl_process_timeout_s} s"
        ) from None
    except OSError as error:
        raise KubectlError(f"kubectl could not run: {type(error).__name__}") from None
    if completed.returncode != 0:
        first = (completed.stderr.decode("utf-8", "replace").strip().splitlines() or ["no output"])[
            0
        ]
        raise KubectlError(
            f"kubectl get exited {completed.returncode}: {redact(first, settings.root)}"
        )
    return completed.stdout


@dataclass(frozen=True)
class KubeFetch:
    items: list[dict[str, object]]
    raw: list[tuple[str, bytes]]
    observed_at: datetime
    error: str | None


def fetch(settings: Settings) -> KubeFetch:
    """Three kubectl get calls in parallel: cluster-scoped kinds, then each namespace."""
    observed = wall_now()
    jobs: list[tuple[str, tuple[str, ...], str | None]] = [("cluster", CLUSTER_KINDS, None)]
    jobs += [(ns, NAMESPACED_KINDS, ns) for ns in settings.namespaces]
    try:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            outputs = list(pool.map(lambda job: kubectl_get(settings, job[1], job[2]), jobs))
    except KubectlError as error:
        return KubeFetch([], [], observed, str(error))
    items: list[dict[str, object]] = []
    raw: list[tuple[str, bytes]] = []
    for (label, _, _), output in zip(jobs, outputs, strict=True):
        raw.append((label, output))
        try:
            parsed = as_dict(json.loads(output))
        except json.JSONDecodeError:
            return KubeFetch([], [], observed, f"kubectl get ({label}) returned invalid JSON")
        items += [as_dict(item) for item in as_list(parsed.get("items"))]
    return KubeFetch(items, raw, observed, None)


# ------------------------------------------------------------------------------- pure projection


def _labels(meta: dict[str, object]) -> dict[str, str]:
    labels = as_dict(meta.get("labels"))
    return {
        k: str(v)
        for k, v in sorted(labels.items())
        if (k == "app" or k.startswith("app.kubernetes.io/")) and isinstance(v, str)
    }


def _conditions(status: dict[str, object]) -> list[Condition]:
    out: list[Condition] = []
    for item in (as_dict(c) for c in as_list(status.get("conditions"))):
        kind, state = as_str(item.get("type")), as_str(item.get("status"))
        if kind is None or state is None:
            continue
        out.append(
            Condition(
                type=kind,
                status=state,
                reason=as_str(item.get("reason")),
                observed_generation=as_int(item.get("observedGeneration")),
                last_transition_time=as_str(item.get("lastTransitionTime")),
            )
        )
    return out


def _container_state(status: dict[str, object]) -> str | None:
    state = as_dict(status.get("state"))
    for key in ("running", "waiting", "terminated"):
        if key in state:
            reason = as_str(as_dict(state[key]).get("reason"))
            return f"{key} ({reason})" if reason else key
    return None


def _pod(item: dict[str, object]) -> PodInfo:
    meta, spec, status = (
        as_dict(item.get("metadata")),
        as_dict(item.get("spec")),
        as_dict(item.get("status")),
    )
    # Native sidecars are init containers with restartPolicy Always (Toxiproxy, P-M1.3).
    declared = [as_dict(c) for c in as_list(spec.get("containers"))]
    declared += [
        c
        for c in (as_dict(x) for x in as_list(spec.get("initContainers")))
        if c.get("restartPolicy") == "Always"
    ]
    statuses = {
        as_str(s.get("name")): s
        for s in (
            as_dict(x)
            for x in as_list(status.get("containerStatuses"))
            + as_list(status.get("initContainerStatuses"))
        )
    }
    containers: list[ContainerInfo] = []
    for c in declared:
        name = as_str(c.get("name")) or ""
        st = statuses.get(name, {})
        ready = st.get("ready")
        containers.append(
            ContainerInfo(
                name=name,
                image=as_str(c.get("image")),
                image_id=as_str(st.get("imageID")),
                ready=ready if isinstance(ready, bool) else None,
                restart_count=as_int(st.get("restartCount")),
                state=_container_state(st) if st else None,
            )
        )
    return PodInfo(
        namespace=as_str(meta.get("namespace")) or "",
        name=as_str(meta.get("name")) or "",
        uid=as_str(meta.get("uid")),
        phase=as_str(status.get("phase")),
        ready=f"{sum(1 for c in containers if c.ready)}/{len(containers)}",
        restarts=sum(c.restart_count or 0 for c in containers),
        node=as_str(spec.get("nodeName")),
        containers=containers,
        app_labels=_labels(meta),
    )


def _route(item: dict[str, object], table: runner_classes.ClassTable | None) -> HTTPRouteInfo:
    meta, spec, status = (
        as_dict(item.get("metadata")),
        as_dict(item.get("spec")),
        as_dict(item.get("status")),
    )
    rules: list[RouteRule] = []
    class_name: str | None = None
    for rule in (as_dict(r) for r in as_list(spec.get("rules"))):
        matches: list[str] = []
        for match in (as_dict(m) for m in as_list(rule.get("matches"))):
            path = as_dict(match.get("path"))
            method = as_str(match.get("method"))
            value = as_str(path.get("value"))
            matches.append(
                f"{method or '*'} {as_str(path.get('type')) or ''} {value or ''}".strip()
            )
            if (
                table is not None
                and method
                and value
                and path.get("type") == "Exact"
                and class_name is None
            ):
                class_name = table.classify(method, value)
        backends = [
            f"{as_str(b.get('name'))}:{as_int(b.get('port'))}"
            for b in (as_dict(x) for x in as_list(rule.get("backendRefs")))
        ]
        rules.append(
            RouteRule(
                matches=matches,
                backends=backends,
                timeout_request=as_str(as_dict(rule.get("timeouts")).get("request")),
            )
        )
    parents = []
    for parent in (as_dict(p) for p in as_list(status.get("parents"))):
        ref = as_dict(parent.get("parentRef"))
        parent_ns = as_str(ref.get("namespace")) or as_str(meta.get("namespace"))
        parents.append(
            RouteParent(
                parent=f"{parent_ns}/{as_str(ref.get('name'))}",
                controller=as_str(parent.get("controllerName")),
                conditions=_conditions(parent),
            )
        )
    return HTTPRouteInfo(
        namespace=as_str(meta.get("namespace")) or "",
        name=as_str(meta.get("name")) or "",
        generation=as_int(meta.get("generation")),
        class_name=class_name,
        parents=parents,
        rules=rules,
    )


def project(
    fetched: KubeFetch, settings: Settings, table: runner_classes.ClassTable | None
) -> LiveTopology:
    by_kind: dict[str, list[dict[str, object]]] = {}
    for item in fetched.items:
        by_kind.setdefault(as_str(item.get("kind")) or "", []).append(item)

    def meta(item: dict[str, object]) -> dict[str, object]:
        return as_dict(item.get("metadata"))

    nodes = []
    for item in by_kind.get("Node", []):
        status = as_dict(item.get("status"))
        ready = next((c.status == "True" for c in _conditions(status) if c.type == "Ready"), None)
        roles = sorted(
            k.split("/", 1)[1]
            for k in as_dict(meta(item).get("labels"))
            if k.startswith("node-role.kubernetes.io/")
        )
        nodes.append(
            NodeInfo(
                name=as_str(meta(item).get("name")) or "",
                ready=ready,
                kubelet_version=as_str(as_dict(status.get("nodeInfo")).get("kubeletVersion")),
                roles=roles,
            )
        )
    classes = [
        GatewayClassInfo(
            name=as_str(meta(i).get("name")) or "",
            controller=as_str(as_dict(i.get("spec")).get("controllerName")),
            generation=as_int(meta(i).get("generation")),
            conditions=_conditions(as_dict(i.get("status"))),
        )
        for i in by_kind.get("GatewayClass", [])
    ]
    gateways = []
    for i in by_kind.get("Gateway", []):
        spec, status = as_dict(i.get("spec")), as_dict(i.get("status"))
        gateways.append(
            GatewayInfo(
                namespace=as_str(meta(i).get("namespace")) or "",
                name=as_str(meta(i).get("name")) or "",
                class_name=as_str(spec.get("gatewayClassName")),
                generation=as_int(meta(i).get("generation")),
                addresses=[
                    as_str(as_dict(a).get("value")) or "" for a in as_list(status.get("addresses"))
                ],
                listeners=[
                    ListenerInfo(
                        name=as_str(as_dict(x).get("name")),
                        port=as_int(as_dict(x).get("port")),
                        protocol=as_str(as_dict(x).get("protocol")),
                    )
                    for x in as_list(spec.get("listeners"))
                ],
                conditions=_conditions(status),
            )
        )
    deployments = []
    for i in by_kind.get("Deployment", []):
        spec, status = as_dict(i.get("spec")), as_dict(i.get("status"))
        deployments.append(
            DeploymentInfo(
                namespace=as_str(meta(i).get("namespace")) or "",
                name=as_str(meta(i).get("name")) or "",
                replicas=as_int(spec.get("replicas")),
                ready_replicas=as_int(status.get("readyReplicas")),
                updated_replicas=as_int(status.get("updatedReplicas")),
                available_replicas=as_int(status.get("availableReplicas")),
                generation=as_int(meta(i).get("generation")),
                observed_generation=as_int(status.get("observedGeneration")),
                app_labels=_labels(meta(i)),
            )
        )
    services = []
    for i in by_kind.get("Service", []):
        spec = as_dict(i.get("spec"))
        services.append(
            ServiceInfo(
                namespace=as_str(meta(i).get("namespace")) or "",
                name=as_str(meta(i).get("name")) or "",
                type=as_str(spec.get("type")),
                ports=[
                    ServicePort(
                        name=as_str(as_dict(p).get("name")),
                        port=as_int(as_dict(p).get("port")),
                        target_port=str(as_dict(p).get("targetPort"))
                        if as_dict(p).get("targetPort") is not None
                        else None,
                        protocol=as_str(as_dict(p).get("protocol")),
                    )
                    for p in as_list(spec.get("ports"))
                ],
                app_labels=_labels(meta(i)),
            )
        )
    slices = []
    for i in by_kind.get("EndpointSlice", []):
        endpoints = [as_dict(e) for e in as_list(i.get("endpoints"))]
        slices.append(
            EndpointSliceInfo(
                namespace=as_str(meta(i).get("namespace")) or "",
                name=as_str(meta(i).get("name")) or "",
                service=as_str(as_dict(meta(i).get("labels")).get("kubernetes.io/service-name")),
                endpoints=len(endpoints),
                ready_endpoints=sum(
                    1 for e in endpoints if as_dict(e.get("conditions")).get("ready") is True
                ),
            )
        )

    def by_ns_name(
        x: GatewayInfo | HTTPRouteInfo | PodInfo | DeploymentInfo | ServiceInfo | EndpointSliceInfo,
    ) -> tuple[str, str]:
        return x.namespace, x.name

    # Stable order, independent of kubectl call order: namespace, then name.
    return LiveTopology(
        availability="available" if fetched.error is None else "unavailable",
        reason=fetched.error,
        context=settings.kube_context,
        namespaces=list(settings.namespaces),
        evidence=evidence_info("K8S-dev"),
        observed_at=api_time(fetched.observed_at),
        nodes=sorted(nodes, key=lambda n: n.name),
        gateway_classes=sorted(classes, key=lambda c: c.name),
        gateways=sorted(gateways, key=by_ns_name),
        httproutes=sorted((_route(i, table) for i in by_kind.get("HTTPRoute", [])), key=by_ns_name),
        pods=sorted((_pod(i) for i in by_kind.get("Pod", [])), key=by_ns_name),
        deployments=sorted(deployments, key=by_ns_name),
        services=sorted(services, key=by_ns_name),
        endpointslices=sorted(slices, key=by_ns_name),
    )


# Fields stripped from raw kubectl JSON before it is saved as a fixture (task C1 Phase 4).
STRIP_KEYS = frozenset(
    {"env", "envFrom", "args", "command", "volumes", "volumeMounts", "annotations", "managedFields"}
)


def strip(value: object) -> object:
    """A copy of kubectl JSON without env, args, command, volumes, annotations or managedFields."""
    if isinstance(value, dict):
        return {k: strip(v) for k, v in value.items() if k not in STRIP_KEYS}
    if isinstance(value, list):
        return [strip(v) for v in value]
    return value


# ------------------------------------------------------------------------------------ the endpoint


@dataclass
class TestbedView:
    repo: Repo

    def __post_init__(self) -> None:
        self.cache = TTLCache(self.repo.settings.testbed_ttl_s)

    def class_table(self, log: SourceLog) -> runner_classes.ClassTable | None:
        snap = self.repo.files.snapshot(CLASSES)
        if snap is None:
            return None
        schema = self.repo.files.path("deploy/classes.schema.json")
        try:
            table = runner_classes.parse(
                snap.data, schema if schema.is_file() else runner_classes.DEFAULT_SCHEMA_PATH
            )
        except runner_classes.ClassTableError:
            return None
        log.file(snap, "SRC", f"class table {table.hash[:12]}…")
        return table

    def live(self, table: runner_classes.ClassTable | None) -> tuple[LiveTopology, Source | None]:
        settings = self.repo.settings

        def compute() -> tuple[LiveTopology, Source | None]:
            fetched = fetch(settings)
            source = None
            if fetched.error is None:
                digest = hashlib.sha256(b"".join(raw for _, raw in fetched.raw)).hexdigest()
                namespaces = ", ".join(settings.namespaces)
                source = Source(
                    kind="kubectl",
                    path=(
                        f"kubectl --context {settings.kube_context} get (nodes, gatewayclasses; "
                        f"{namespaces}: {', '.join(k.split('.')[0] for k in NAMESPACED_KINDS)}) "
                        "-o json"
                    ),
                    sha256=digest,
                    evidence="K8S-dev",
                    observed_at=api_time(fetched.observed_at),
                    note="SHA-256 of the raw kubectl output; the projection keeps named fields",
                )
            return project(fetched, settings, table), source

        return self.cache.get(compute)

    def get(self) -> Testbed:
        repo = self.repo
        log = SourceLog()
        table = self.class_table(log)
        live, source = self.live(table)
        if source is not None:
            log.add(source)
        versions: list[VersionTable] = []
        pinned: str | None = None
        pinned_source: LineRef | None = None
        loaded = repo.text(VERSIONS)
        if loaded is not None:
            text, snap = loaded
            log.file(snap, "SRC")
            for t in tables(text):
                versions.append(
                    VersionTable(
                        heading=t.heading,
                        header=list(t.header),
                        rows=[
                            VerbatimRow(
                                header=list(t.header),
                                cells=[redact(c, repo.settings.root) for c in r.cells],
                                source=LineRef(path=VERSIONS, line=r.line),
                            )
                            for r in t.rows
                        ],
                        source=LineRef(path=VERSIONS, line=t.header_line),
                    )
                )
                for r in t.rows:
                    if (
                        pinned is None
                        and r.cells
                        and r.cells[0] == "Envoy Gateway"
                        and len(r.cells) > 1
                    ):
                        match = re.search(r"v\d+\.\d+\.\d+", r.cells[1])
                        if match:
                            pinned, pinned_source = (
                                match.group(0),
                                LineRef(path=VERSIONS, line=r.line),
                            )
        records: list[RecordSection] = []
        record = repo.text(TESTBED_RECORD)
        if record is not None:
            text, snap = record
            log.file(snap, "SRC", "testbed record; its sections carry their own evidence levels")
            records = [
                RecordSection(
                    title=s.title,
                    level=s.level,
                    markdown=redact(s.body, repo.settings.root),
                    source=LineRef(path=TESTBED_RECORD, line=s.line, line_end=s.line_end),
                )
                for s in sections(text, max_level=3)
            ]
        live_image = next(
            (
                c.image
                for p in live.pods
                for c in p.containers
                if c.image and "envoyproxy/gateway:" in c.image
            ),
            None,
        )
        runs = []
        for exp_id in runner_ids(repo):
            runs += [
                a for a in attempts(repo, load_runner(repo, log, exp_id)) if a.start is not None
            ]
        runs.sort(key=lambda a: a.start.value if a.start else "", reverse=True)
        hosts = hosts_view(repo, log, runs)
        arms = planned(repo, log, "arms")
        return Testbed(
            generated_at=repo.now(),
            sources=log.list(),
            live=live,
            eg_version=EGVersion(
                pinned=pinned,
                pinned_source=pinned_source,
                live_controller_image=live_image,
                live_reason=None
                if live_image
                else (live.reason or "no Envoy Gateway controller pod found"),
            ),
            classes=[
                RouteClass(
                    name=c.name,
                    method=c.method,
                    path=c.path,
                    slo_ms=c.slo_ms,
                    route_timeout_ms=c.route_timeout_ms,
                )
                for c in (table.classes if table else ())
            ],
            classes_hash=table.hash if table else None,
            versions=versions,
            records=records,
            hosts=hosts,
            arms=arms,
        )
