"""Arms (P-M5.1): golden render, fields, exclusivity, apply waits for Accepted, rollback."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]
from graybench_runner import arms, classes, cli, headers

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "testdata" / "arms_c3cg_pergw_golden.yaml"


def table() -> classes.ClassTable:
    return classes.load(ROOT / "deploy" / "classes.yaml")


def test_render_matches_golden() -> None:
    # Regenerate on an intended change: python -m graybench_runner arms render c3cg_pergw > <golden>
    assert arms.render("c3cg_pergw", table()) == GOLDEN.read_text(encoding="utf-8")


def test_c3cg_pergw_fields() -> None:
    t = table()
    docs = list(yaml.safe_load_all(arms.render("c3cg_pergw", t)))
    assert len(docs) == 2 * len(t.classes)
    for c in t.classes:
        eep = next(d for d in docs if d["metadata"]["name"] == f"c3cg-pergw-extproc-{c.name}")
        btp = next(d for d in docs if d["metadata"]["name"] == f"c3cg-pergw-lb-{c.name}")
        for d in (eep, btp):
            assert d["metadata"]["namespace"] == "graybench"
            assert d["metadata"]["labels"][arms.ARM_LABEL] == "c3cg_pergw"
            assert d["metadata"]["labels"][arms.MANAGED_BY] == "graybench"
            assert d["metadata"]["annotations"]["graybench.io/classes-hash"] == t.hash
            assert d["spec"]["targetRefs"] == [
                {
                    "group": "gateway.networking.k8s.io",
                    "kind": "HTTPRoute",
                    "name": f"route-{c.name}",
                }
            ]
        (ext,) = eep["spec"]["extProc"]
        assert ext["failOpen"] is True
        assert ext["messageTimeout"] == "10ms"
        assert ext["processingMode"] == {
            "request": {}
        }  # request headers only; no response, no body
        assert ext["backendRefs"] == [
            {
                "group": "",
                "kind": "Service",
                "name": "picker",
                "namespace": "graybench-system",
                "port": 9002,
            }
        ]
        lb = btp["spec"]["loadBalancer"]
        assert lb == {
            "type": "LeastRequest",
            "endpointOverride": {"extractFrom": [{"header": headers.HEADER_DESTINATION_ENDPOINT}]},
        }


def test_unknown_arm() -> None:
    with pytest.raises(arms.ArmError, match="unknown arm"):
        arms.render("nope", table())


class FakeKubectl:
    """Answers the calls arms.py makes; objects are kept per (kind, name)."""

    def __init__(self, existing: list[dict[str, Any]] | None = None, accept_after: int = 0) -> None:
        self.objects: dict[tuple[str, str], dict[str, Any]] = {}
        for o in existing or []:
            self.objects[(o["kind"], o["metadata"]["name"])] = o
        self.calls: list[tuple[str, ...]] = []
        self.accept_after = accept_after
        self.gets: dict[str, int] = {}
        self.picker_ready = 1

    def run(self, *args: str, read_only: bool = False, timeout_s: int | None = None) -> str:
        self.calls.append(args)
        if args[:2] == ("apply", "-f"):
            for d in yaml.safe_load_all(Path(args[2]).read_text(encoding="utf-8")):
                if d:
                    d["metadata"]["generation"] = 1
                    self.objects[(d["kind"], d["metadata"]["name"])] = d
            return ""
        if "deployment" in args:
            return json.dumps(
                {"spec": {"replicas": 1}, "status": {"readyReplicas": self.picker_ready}}
            )
        verb = args[2]
        kind = args[3]
        if verb == "get" and "-l" in args:
            plural = {
                "envoyextensionpolicies": "EnvoyExtensionPolicy",
                "backendtrafficpolicies": "BackendTrafficPolicy",
            }
            k = plural[kind.split(".")[0]]
            return json.dumps({"items": [o for (kk, _), o in self.objects.items() if kk == k]})
        if verb == "get":
            name = args[4]
            k = {
                "envoyextensionpolicy": "EnvoyExtensionPolicy",
                "backendtrafficpolicy": "BackendTrafficPolicy",
            }[kind.split(".")[0]]
            n = self.gets[name] = self.gets.get(name, 0) + 1
            o = dict(self.objects[(k, name)])
            status = "True" if n > self.accept_after else "False"
            o["status"] = {
                "ancestors": [
                    {
                        "conditions": [
                            {
                                "type": "Accepted",
                                "status": status,
                                "observedGeneration": 1,
                                "reason": "Accepted",
                            }
                        ]
                    }
                ]
            }
            return json.dumps(o)
        if verb == "delete":
            sel = args[args.index("-l") + 1]
            want = sel.split(",")[1]
            k = (
                "EnvoyExtensionPolicy"
                if kind.startswith("envoyextension")
                else "BackendTrafficPolicy"
            )
            for key in [key for key, o in self.objects.items() if key[0] == k]:
                arm = self.objects[key]["metadata"]["labels"].get("arm")
                if want == "arm" or want == f"arm={arm}":
                    del self.objects[key]
            return ""
        raise AssertionError(args)


def _other_arm_object() -> dict[str, Any]:
    return {
        "kind": "BackendTrafficPolicy",
        "metadata": {
            "name": "lr-read",
            "labels": {"arm": "least_request", arms.MANAGED_BY: "graybench"},
        },
    }


def test_apply_refuses_when_another_arm_exists() -> None:
    k = FakeKubectl(existing=[_other_arm_object()])
    with pytest.raises(arms.ArmError, match="another managed arm"):
        arms.apply("c3cg_pergw", table(), k)  # type: ignore[arg-type]
    assert not any(c[:1] == ("apply",) for c in k.calls)


def test_apply_refuses_without_a_ready_picker() -> None:
    k = FakeKubectl()
    k.picker_ready = 0
    with pytest.raises(arms.ArmError, match="Ready"):
        arms.apply("c3cg_pergw", table(), k)  # type: ignore[arg-type]


def test_apply_waits_for_accepted() -> None:
    k = FakeKubectl(accept_after=2)
    slept: list[float] = []
    out = arms.apply("c3cg_pergw", table(), k, sleep=slept.append)  # type: ignore[arg-type]
    assert out["accepted"] is True and len(out["applied"]) == 8
    assert len(slept) == 2


def test_apply_times_out_with_conditions() -> None:
    k = FakeKubectl(accept_after=10**6)
    clock = iter(range(0, 1000, 50))
    with pytest.raises(arms.ArmError, match="not Accepted"):
        arms.apply(
            "c3cg_pergw",
            table(),
            k,
            timeout_s=100,
            sleep=lambda _s: None,  # type: ignore[arg-type]
            monotonic=lambda: float(next(clock)),
        )


def test_rollback_deletes_by_label_and_checks_baseline() -> None:
    k = FakeKubectl()
    arms.apply("c3cg_pergw", table(), k, sleep=lambda _s: None)  # type: ignore[arg-type]
    checked: list[int] = []
    out = arms.rollback(k, lambda: checked.append(1) or {"ok": True}, sleep=lambda _s: None)  # type: ignore[arg-type]
    assert not k.objects and checked == [1]
    assert (
        len(out["deleted"]) == 8
        and out["arm_objects_left"] == 0
        and out["baseline"] == {"ok": True}
    )
    deletes = [c for c in k.calls if c[2] == "delete"]
    assert {c[3] for c in deletes} == set(arms.ARM_KINDS)
    assert all(
        c[c.index("-l") + 1] == "app.kubernetes.io/managed-by=graybench,arm" for c in deletes
    )


def test_rollback_of_one_arm_refuses_if_another_remains() -> None:
    k = FakeKubectl(existing=[_other_arm_object()])
    with pytest.raises(arms.ArmError, match="baseline not restored"):
        arms.rollback(k, lambda: {}, name="c3cg_pergw", sleep=lambda _s: None)  # type: ignore[arg-type]


def test_cli_list_and_render(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["arms", "list"]) == 0
    assert capsys.readouterr().out.startswith("c3cg_pergw\t")
    assert cli.main(["arms", "render", "c3cg_pergw"]) == 0
    assert capsys.readouterr().out == GOLDEN.read_text(encoding="utf-8")
    assert cli.main(["arms", "render", "nope"]) == 1
