"""Experiment arms on the live testbed (P-M5.1; CLI ``graybench arms list|render|apply|rollback``).

An arm is a set of Envoy Gateway policies rendered from deploy/classes.yaml by code (never hand-
written per class), attached to the per-class HTTPRoutes of ``graybench routes render``. Arms are
mutually exclusive: ``apply`` refuses while objects of another managed arm exist. Every arm object
carries the labels ``app.kubernetes.io/managed-by=graybench`` and ``arm=<name>`` plus the class-
table hash annotation, so ``rollback`` deletes by label and then verifies the baseline (no arm
objects; Gateway Accepted/Programmed; every HTTPRoute Accepted/ResolvedRefs — the runner's own
baseline check, ``KubernetesBackend._baseline_resources``).

One registry (``REGISTRY``): P-M4.1 adds the native arms (LeastRequest, outlier detection,
BackendUtilization) as new entries with their own render function and object kinds; nothing here
needs rewriting.

Arm ``c3cg_pergw`` (P2, architecture amendment A6; brief §S6): per class HTTPRoute one
EnvoyExtensionPolicy (ext_proc → the picker Service in graybench-system; ``failOpen: true``;
``messageTimeout: 10ms``; ``processingMode.request: {}`` only) and one BackendTrafficPolicy
(Endpoint Override from the header ``x-gateway-destination-endpoint``; fallback LB
``LeastRequest``). Field names: EG v1.9 API reference and the installed v1.9.4 CRDs
(deploy/EG_V1_9_4_DOC_CHECK.md §4). Where each value comes from: deploy/arms/c3cg_pergw/README.md.
"""

from __future__ import annotations

import json
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

from graybench_runner import kube
from graybench_runner.classes import ClassTable
from graybench_runner.headers import HEADER_DESTINATION_ENDPOINT
from graybench_runner.routes import CLASS_LABEL, GATEWAY_API_GROUP, HASH_ANNOTATION, RouteTarget

ARM_LABEL = "arm"
MANAGED_BY = "app.kubernetes.io/managed-by"
EG_GROUP = "gateway.envoyproxy.io"
EG_VERSION = f"{EG_GROUP}/v1alpha1"
GENERATED_BY = "graybench arms render"

# c3cg_pergw settings (sources: deploy/arms/c3cg_pergw/README.md).
PICKER_NAMESPACE = "graybench-system"
PICKER_SERVICE = "picker"
PICKER_PORT = 9002
MESSAGE_TIMEOUT = (
    "10ms"  # brief §S6 / report §9 P2-2: start value; final value from C0 data (FREEZE-R)
)
FALLBACK_LB = "LeastRequest"  # report §9 P2-5

# Every kind any arm may create (plural resource names for kubectl). Rollback and the
# exclusivity check scan all of them.
ARM_KINDS: tuple[str, ...] = (
    f"envoyextensionpolicies.{EG_GROUP}",
    f"backendtrafficpolicies.{EG_GROUP}",
)


class ArmError(RuntimeError):
    """An arm operation was refused or failed."""


@dataclass(frozen=True)
class Arm:
    name: str
    summary: str
    render: Callable[[ClassTable, RouteTarget], list[dict[str, Any]]]
    needs_picker: bool


def _metadata(table: ClassTable, arm: str, name: str, ns: str, cls: str) -> dict[str, Any]:
    return {
        "name": name,
        "namespace": ns,
        "labels": {
            "app.kubernetes.io/part-of": "graybench",
            MANAGED_BY: "graybench",
            ARM_LABEL: arm,
            CLASS_LABEL: cls,
        },
        "annotations": {HASH_ANNOTATION: table.hash, "graybench.io/generated-by": GENERATED_BY},
    }


def _route_ref(cls: str) -> dict[str, str]:
    return {"group": GATEWAY_API_GROUP, "kind": "HTTPRoute", "name": f"route-{cls}"}


def _render_c3cg_pergw(table: ClassTable, target: RouteTarget) -> list[dict[str, Any]]:
    arm = "c3cg_pergw"
    objs: list[dict[str, Any]] = []
    for c in table.classes:
        objs.append(
            {
                "apiVersion": EG_VERSION,
                "kind": "EnvoyExtensionPolicy",
                "metadata": _metadata(
                    table, arm, f"c3cg-pergw-extproc-{c.name}", target.namespace, c.name
                ),
                "spec": {
                    "targetRefs": [_route_ref(c.name)],
                    "extProc": [
                        {
                            "backendRefs": [
                                {
                                    "group": "",
                                    "kind": "Service",
                                    "name": PICKER_SERVICE,
                                    "namespace": PICKER_NAMESPACE,
                                    "port": PICKER_PORT,
                                }
                            ],
                            "failOpen": True,
                            "messageTimeout": MESSAGE_TIMEOUT,
                            "processingMode": {"request": {}},
                        }
                    ],
                },
            }
        )
        objs.append(
            {
                "apiVersion": EG_VERSION,
                "kind": "BackendTrafficPolicy",
                "metadata": _metadata(
                    table, arm, f"c3cg-pergw-lb-{c.name}", target.namespace, c.name
                ),
                "spec": {
                    "targetRefs": [_route_ref(c.name)],
                    "loadBalancer": {
                        "type": FALLBACK_LB,
                        "endpointOverride": {
                            "extractFrom": [{"header": HEADER_DESTINATION_ENDPOINT}]
                        },
                    },
                },
            }
        )
    return objs


REGISTRY: dict[str, Arm] = {
    "c3cg_pergw": Arm(
        name="c3cg_pergw",
        summary="P2: picker via ext_proc (failOpen, 10ms, request headers) + Endpoint Override, "
        "LeastRequest fallback, per class route",
        render=_render_c3cg_pergw,
        needs_picker=True,
    ),
}


def get(name: str) -> Arm:
    try:
        return REGISTRY[name]
    except KeyError:
        raise ArmError(f"unknown arm {name!r}; known: {', '.join(sorted(REGISTRY))}") from None


def render(name: str, table: ClassTable, target: RouteTarget | None = None) -> str:
    """The arm's manifests as one multi-document YAML text (deterministic)."""
    arm = get(name)
    header = (
        f"# Generated by `{GENERATED_BY} {name}` from deploy/classes.yaml "
        f"(class-table hash {table.hash}). Do not edit.\n"
    )
    docs = [
        yaml.safe_dump(o, sort_keys=False, default_flow_style=False, width=1000)
        for o in arm.render(table, target or RouteTarget())
    ]
    return header + "---\n" + "---\n".join(docs)


# --- live operations ----------------------------------------------------------------------------


def _items(text: str) -> list[dict[str, Any]]:
    data = json.loads(text)
    items = data.get("items", []) if isinstance(data, dict) else []
    return [i for i in items if isinstance(i, dict)]


def managed_objects(kubectl: kube.Kubectl, namespace: str) -> list[dict[str, str]]:
    """Every arm object present: kind, name and arm label."""
    found: list[dict[str, str]] = []
    for kind in ARM_KINDS:
        out = kubectl.run(
            "-n",
            namespace,
            "get",
            kind,
            "-l",
            f"{MANAGED_BY}=graybench,{ARM_LABEL}",
            "-o",
            "json",
            read_only=True,
            timeout_s=15,
        )
        for item in _items(out):
            meta = item.get("metadata", {})
            found.append(
                {
                    "kind": str(item.get("kind")),
                    "name": str(meta.get("name")),
                    "arm": str(meta.get("labels", {}).get(ARM_LABEL)),
                }
            )
    return sorted(found, key=lambda o: (o["arm"], o["kind"], o["name"]))


def _accepted(obj: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    """A policy is accepted when every ancestor reports Accepted=True for its current generation."""
    generation = obj.get("metadata", {}).get("generation")
    ancestors = obj.get("status", {}).get("ancestors", []) or []
    conds = [
        c for a in ancestors for c in (a.get("conditions") or []) if c.get("type") == "Accepted"
    ]
    ok = (
        bool(ancestors)
        and len(conds) == len(ancestors)
        and all(
            c.get("status") == "True" and c.get("observedGeneration") == generation for c in conds
        )
    )
    return ok, conds


def _picker_ready(kubectl: kube.Kubectl) -> None:
    out = kubectl.run(
        "-n",
        PICKER_NAMESPACE,
        "get",
        "deployment",
        PICKER_SERVICE,
        "-o",
        "json",
        read_only=True,
        timeout_s=15,
    )
    dep = json.loads(out)
    want = dep.get("spec", {}).get("replicas", 1)
    ready = dep.get("status", {}).get("readyReplicas", 0) or 0
    if ready < want or want < 1:
        raise ArmError(f"picker {PICKER_NAMESPACE}/{PICKER_SERVICE}: {ready}/{want} replicas Ready")


def apply(
    name: str,
    table: ClassTable,
    kubectl: kube.Kubectl,
    *,
    target: RouteTarget | None = None,
    timeout_s: float = 120.0,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Apply an arm and wait until every object is Accepted.

    Refuses if another managed arm exists or the picker is not Ready.
    """
    arm = get(name)
    t = target or RouteTarget()
    others = [o for o in managed_objects(kubectl, t.namespace) if o["arm"] != name]
    if others:
        raise ArmError(
            "another managed arm is applied (roll it back first): "
            + ", ".join(f"{o['arm']}:{o['kind']}/{o['name']}" for o in others)
        )
    if arm.needs_picker:
        _picker_ready(kubectl)
    objs = arm.render(table, t)
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", encoding="utf-8", delete=False) as f:
        f.write(render(name, table, t))
        path = Path(f.name)
    try:
        kubectl.run("apply", "-f", str(path), timeout_s=60)
    finally:
        path.unlink(missing_ok=True)
    deadline = monotonic() + timeout_s
    pending = {(o["kind"], o["metadata"]["name"]) for o in objs}
    status: dict[str, Any] = {}
    while True:
        for kind, obj_name in sorted(pending):
            out = kubectl.run(
                "-n",
                t.namespace,
                "get",
                f"{kind.lower()}.{EG_GROUP}",
                obj_name,
                "-o",
                "json",
                read_only=True,
                timeout_s=15,
            )
            ok, conds = _accepted(json.loads(out))
            status[f"{kind}/{obj_name}"] = conds
            if ok:
                pending.discard((kind, obj_name))
        if not pending:
            break
        if monotonic() >= deadline:
            raise ArmError(
                "not Accepted within "
                f"{timeout_s:g} s: {sorted(f'{k}/{n}' for k, n in pending)}; conditions: "
                + json.dumps(
                    {k: status[k] for k in sorted(status) if any(k.endswith(n) for _, n in pending)}
                )
            )
        sleep(1.0)
    return {
        "arm": name,
        "applied": sorted(f"{o['kind']}/{o['metadata']['name']}" for o in objs),
        "accepted": True,
        "conditions": status,
    }


def rollback(
    kubectl: kube.Kubectl,
    baseline_check: Callable[[], dict[str, Any]],
    *,
    name: str | None = None,
    namespace: str = "graybench",
    timeout_s: float = 120.0,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Delete every managed arm object (or those of ``name``) by label and verify the baseline.

    Waits until no object remains, then runs the baseline check. Idempotent: rolling back with
    nothing applied only verifies the baseline.
    """
    if name is not None:
        get(name)
    selector = f"{MANAGED_BY}=graybench," + (f"{ARM_LABEL}={name}" if name else ARM_LABEL)
    before = managed_objects(kubectl, namespace)
    for kind in ARM_KINDS:
        kubectl.run(
            "-n",
            namespace,
            "delete",
            kind,
            "-l",
            selector,
            "--ignore-not-found",
            "--wait=true",
            "--timeout=60s",
            timeout_s=90,
        )
    deadline = monotonic() + timeout_s
    while True:
        left = [o for o in managed_objects(kubectl, namespace) if name is None or o["arm"] == name]
        if not left:
            break
        if monotonic() >= deadline:
            raise ArmError(f"arm objects still present after {timeout_s:g} s: {left}")
        sleep(1.0)
    remaining_any = managed_objects(kubectl, namespace)
    if remaining_any:
        raise ArmError(f"baseline not restored: other arm objects present: {remaining_any}")
    baseline = baseline_check()
    return {"deleted": before, "arm_objects_left": 0, "baseline": baseline}
