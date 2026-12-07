"""Unit tests for tools/it/picker_it_report.py (P-M5.1) on SYNTHETIC data (no cluster)."""

from __future__ import annotations

import gzip
import json
import pathlib
import sys
from typing import Any

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import picker_it_report as r  # noqa: E402

LEAST_REQUEST = "envoy.load_balancing_policies.least_request"
KEY = b"0123456789abcdef0123456789abcdef"


def _dump(ok: bool = True) -> dict[str, Any]:
    filters, routes, clusters = [], [], []
    for c in r.CLASSES:
        name = r.EXTPROC_FILTER.format(c=c)
        filters.append(
            {
                "name": name,
                "disabled": True,
                "typed_config": {
                    "failure_mode_allow": ok,
                    "message_timeout": "0.010s",
                    "processing_mode": dict(r.EXPECTED_MODE),
                },
            }
        )
        routes.append(
            {
                "route": {"cluster": r.ROUTE_CLUSTER.format(c=c)},
                "typed_per_filter_config": {name: {}},
            }
        )
        clusters.append(
            {
                "cluster": {
                    "name": r.ROUTE_CLUSTER.format(c=c),
                    "load_balancing_policy": {
                        "policies": [
                            {
                                "typed_extension_config": {
                                    "name": "envoy.load_balancing_policies.override_host",
                                    "typed_config": {
                                        "override_host_sources": [{"header": r.DEST}],
                                        "fallback_policy": {
                                            "policies": [
                                                {"typed_extension_config": {"name": LEAST_REQUEST}}
                                            ]
                                        },
                                    },
                                }
                            }
                        ]
                    },
                }
            }
        )
    return {
        "configs": [
            {
                "@type": "type.googleapis.com/envoy.admin.v3.ListenersConfigDump",
                "dynamic_listeners": [
                    {
                        "active_state": {
                            "listener": {
                                "default_filter_chain": {
                                    "filters": [{"typed_config": {"http_filters": filters}}]
                                }
                            }
                        }
                    }
                ],
            },
            {
                "@type": "type.googleapis.com/envoy.admin.v3.RoutesConfigDump",
                "dynamic_route_configs": [
                    {"route_config": {"virtual_hosts": [{"routes": routes}]}}
                ],
            },
            {
                "@type": "type.googleapis.com/envoy.admin.v3.ClustersConfigDump",
                "dynamic_active_clusters": clusters,
            },
        ]
    }


def test_config_dump(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    good, bad = tmp_path / "a.json", tmp_path / "b.json"
    good.write_text(json.dumps(_dump(True)))
    bad.write_text(json.dumps(_dump(False)))
    assert r.config_dump([good])
    assert capsys.readouterr().out.count(": PASS") == 12
    assert not r.config_dump([bad])


def _write(p: pathlib.Path, rows: list[dict[str, Any]]) -> None:
    p.write_text("".join(json.dumps(x) + "\n" for x in rows))


def _svc(
    uid: str, lid: str, rid: str, dest: str | None, extra: dict[str, list[str]] | None = None
) -> dict[str, Any]:
    h = {"x-loadgen-id": [r.mac(KEY, lid)], "x-request-id": [r.mac(KEY, rid)]}
    if dest is not None:
        h[r.DEST] = [r.mac(KEY, dest)]
    h.update(extra or {})
    return {"pod_uid": uid, "headers": h}


def _dec(rid: str, chosen: str, reason: str = "override") -> dict[str, Any]:
    return {
        "picker_mono_ns": 1,
        "rid_hash": r.mac(KEY, rid),
        "gateway": "10.0.0.9:4000",
        "class": "read",
        "chosen": chosen,
        "reason": reason,
    }


def test_header_order(tmp_path: pathlib.Path) -> None:
    _write(tmp_path / "client.jsonl", [{"lid": "a"}, {"lid": "b"}])
    _write(
        tmp_path / "picker-received-headers-p.jsonl",
        [{"headers": {":path": ["x"], "x-request-id": ["y"]}}, {"headers": {":path": ["x"]}}],
    )
    _write(tmp_path / "picker-decisions-p.jsonl", [_dec("r1", "10.0.0.1:8080")])
    _write(
        tmp_path / "svc-headers-u.jsonl",
        [_svc("u", "a", "r1", "10.0.0.1:8080"), _svc("u", "b", "r2", None)],
    )
    assert r.header_order(tmp_path, KEY, "10.0.0.2:8080")
    # A forged override that reached upstream (value is not the picker's) fails.
    _write(
        tmp_path / "svc-headers-u.jsonl",
        [_svc("u", "a", "r1", "10.0.0.2:8080"), _svc("u", "b", "r2", None)],
    )
    assert not r.header_order(tmp_path, KEY, "10.0.0.2:8080")
    # A forged name in the ext_proc request fails.
    _write(
        tmp_path / "svc-headers-u.jsonl",
        [_svc("u", "a", "r1", "10.0.0.1:8080"), _svc("u", "b", "r2", None)],
    )
    _write(
        tmp_path / "picker-received-headers-p.jsonl", [{"headers": {"x-graybench-class": ["z"]}}]
    )
    assert not r.header_order(tmp_path, KEY, "10.0.0.2:8080")


def _echo_dir(tmp_path: pathlib.Path, served_b: str) -> pathlib.Path:
    reqs = [
        {"lid": f"1-{i}", "status": 200, "err": "", "pod": u}
        for i, u in enumerate(["ua", "ub", "ua"])
    ]
    with gzip.open(tmp_path / "requests.jsonl.gz", "wt") as f:
        f.write("".join(json.dumps(x) + "\n" for x in reqs))
    slices = {
        "items": [
            {
                "endpoints": [
                    {"addresses": ["10.0.0.1"], "targetRef": {"uid": "ua"}},
                    {"addresses": ["10.0.0.2"], "targetRef": {"uid": "ub"}},
                ]
            }
        ]
    }
    (tmp_path / "endpointslices-before.json").write_text(json.dumps(slices))
    _write(
        tmp_path / "picker-decisions-p.jsonl",
        [_dec("r0", "10.0.0.1:8080"), _dec("r1", "10.0.0.2:8080"), _dec("r2", "10.0.0.2:8080")],
    )
    _write(
        tmp_path / "svc-headers-u.jsonl",
        [
            _svc("ua", "1-0", "r0", "10.0.0.1:8080"),  # match
            _svc(served_b, "1-1", "r1", "10.0.0.2:8080"),  # match, or a misroute if served by ua
            _svc("ua", "1-2", "r2", None),  # Envoy fail-open (message timeout)
        ],
    )
    return tmp_path


def test_echo_counts_and_causes(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    d = _echo_dir(tmp_path, "ub")
    assert not r.echo(d, KEY, 3)  # 2/3 < 99.9 %
    out = capsys.readouterr().out
    assert "matches 2" in out and "message timeout" in out
    assert "check true_misroutes: PASS 0" in out
    assert r.echo(d, KEY, 2)  # first 2 by sequence: 2/2


def test_echo_true_misroute(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    d = _echo_dir(tmp_path, "ua")
    assert not r.echo(d, KEY, 2)
    out = capsys.readouterr().out
    assert "check true_misroutes: FAIL 1" in out
    assert "check join_path_echo: FAIL 1" in out  # loadgen echo ub != svc log ua
