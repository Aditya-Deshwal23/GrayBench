"""Offline analysis for the P-M5.1 integration tests (AT-I07, AT-I09, AT-I01).

Development host only (D-042): functional evidence, no measured claim.

Subcommands (each prints "check <name>: PASS|FAIL <detail>" lines; exit 0 only if all pass):

  config-dump <dump.json>...            AT-I07 on each Envoy replica's /config_dump
  header-order <dir> <key> <forged>     AT-I09: forged headers absent (ext_proc request, upstream)
  echo <dir> <key> <first_n>            AT-I01: dispatch accuracy over the first N loadgen requests

Join rules (verified by the ITs; the picker never reads x-loadgen-id, W14):
  loadgen record lid --HMAC--> svc header log "x-loadgen-id" --> (svc pod UID, HMAC(x-request-id),
  HMAC(x-gateway-destination-endpoint)) --rid_hash--> picker decision (chosen ip:port, reason).
  The served pod's IP comes from the EndpointSlice snapshots (targetRef.uid -> address), and the
  loadgen record's x-graybench-pod echo must equal the svc log's pod UID (join-path cross-check).
Header values are compared only as HMAC-SHA-256 under the per-run key (T16); no raw value is
written.
"""

from __future__ import annotations

import gzip
import hashlib
import hmac
import json
import pathlib
import sys
from collections import Counter, defaultdict
from typing import Any

DEST = "x-gateway-destination-endpoint"
FORGED_NAMES = (DEST, "x-graybench-class", "x-graybench-feedback", "x-graybench-pod")
EXPECTED_MODE = {
    "request_header_mode": "SEND",
    "response_header_mode": "SKIP",
    "request_trailer_mode": "SKIP",
    "response_trailer_mode": "SKIP",
}
CLASSES = ("read", "list", "search", "export")
EXTPROC_FILTER = (
    "envoy.filters.http.ext_proc/envoyextensionpolicy/graybench/c3cg-pergw-extproc-{c}/extproc/0"
)
ROUTE_CLUSTER = "httproute/graybench/route-{c}/rule/0"


def mac(key: bytes, value: str) -> str:
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def read_key(path: pathlib.Path) -> bytes:
    return path.read_bytes().strip()


def jsonl(paths: list[pathlib.Path]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in paths:
        opener = gzip.open if p.suffix == ".gz" else open
        with opener(p, "rt", encoding="utf-8") as f:
            out.extend(json.loads(line) for line in f if line.strip())
    return out


def check(ok: bool, name: str, detail: str) -> bool:
    print(f"check {name}: {'PASS' if ok else 'FAIL'} {detail}")
    return ok


# --- AT-I07 -------------------------------------------------------------------------------------


def _walk_dump(d: dict[str, Any]) -> dict[str, Any]:
    by = {c["@type"].rsplit(".", 1)[-1]: c for c in d.get("configs", [])}
    filters: dict[str, dict[str, Any]] = {}
    for lis in by.get("ListenersConfigDump", {}).get("dynamic_listeners", []):
        listener = lis.get("active_state", {}).get("listener", {})
        chains = [listener.get("default_filter_chain")] + listener.get("filter_chains", [])
        for fc in chains:
            for f in (fc or {}).get("filters", []):
                for hf in f.get("typed_config", {}).get("http_filters", []):
                    filters[hf["name"]] = hf
    routes: dict[str, dict[str, Any]] = {}
    for rc in by.get("RoutesConfigDump", {}).get("dynamic_route_configs", []):
        for vh in rc.get("route_config", {}).get("virtual_hosts", []):
            for r in vh.get("routes", []):
                routes[r.get("route", {}).get("cluster", "")] = r
    clusters = {
        c["cluster"]["name"]: c["cluster"]
        for c in by.get("ClustersConfigDump", {}).get("dynamic_active_clusters", [])
    }
    return {"filters": filters, "routes": routes, "clusters": clusters}


def config_dump(paths: list[pathlib.Path]) -> bool:
    ok = True
    for p in paths:
        cfg = _walk_dump(json.loads(p.read_text(encoding="utf-8")))
        rep = p.stem
        for c in CLASSES:
            name = EXTPROC_FILTER.format(c=c)
            hf = cfg["filters"].get(name)
            tc = (hf or {}).get("typed_config", {})
            ok &= check(
                hf is not None
                and tc.get("failure_mode_allow") is True
                and tc.get("message_timeout") == "0.010s"
                and tc.get("processing_mode") == EXPECTED_MODE,
                f"{rep}/{c}/ext_proc",
                f"failure_mode_allow={tc.get('failure_mode_allow')} "
                f"message_timeout={tc.get('message_timeout')} "
                f"processing_mode={json.dumps(tc.get('processing_mode'), sort_keys=True)}",
            )
            route = cfg["routes"].get(ROUTE_CLUSTER.format(c=c), {})
            per = sorted(k for k in route.get("typed_per_filter_config", {}) if "ext_proc" in k)
            ok &= check(
                bool(hf) and hf.get("disabled") is True and per == [name],
                f"{rep}/{c}/route_enables_own_filter_only",
                f"listener disabled={(hf or {}).get('disabled')} route enables {per}",
            )
            cl = cfg["clusters"].get(ROUTE_CLUSTER.format(c=c), {})
            pol = cl.get("load_balancing_policy", {}).get("policies", [{}])[0]
            ext = pol.get("typed_extension_config", {})
            tcfg = ext.get("typed_config", {})
            fb = tcfg.get("fallback_policy", {}).get("policies", [{}])[0]
            fb_name = fb.get("typed_extension_config", {}).get("name")
            ok &= check(
                ext.get("name") == "envoy.load_balancing_policies.override_host"
                and tcfg.get("override_host_sources") == [{"header": DEST}]
                and fb_name == "envoy.load_balancing_policies.least_request",
                f"{rep}/{c}/override_host",
                f"policy={ext.get('name')} sources={tcfg.get('override_host_sources')} "
                f"fallback={fb_name}",
            )
    return ok


# --- shared joins -------------------------------------------------------------------------------


def _svc_by_lid(svc: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in svc:
        for h in r["headers"].get("x-loadgen-id", []):
            out[h] = r
    return out


def _decisions_by_rid(dec: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], int]:
    out: dict[str, dict[str, Any]] = {}
    dup = 0
    for r in dec:
        if r["rid_hash"] in out:
            dup += 1
        out[r["rid_hash"]] = r
    return out, dup


def _uid_ip(slices: list[pathlib.Path]) -> tuple[dict[str, str], set[str]]:
    uid_ip: dict[str, str] = {}
    ips: set[str] = set()
    for p in slices:
        for s in json.loads(p.read_text(encoding="utf-8")).get("items", []):
            for e in s.get("endpoints", []):
                ip = e["addresses"][0]
                ips.add(ip)
                uid = e.get("targetRef", {}).get("uid")
                if uid:
                    uid_ip[uid] = ip
    return uid_ip, ips


# --- AT-I09 -------------------------------------------------------------------------------------


def header_order(d: pathlib.Path, key: bytes, forged_dest: str) -> bool:
    client = jsonl([d / "client.jsonl"])
    recv = jsonl(sorted(d.glob("picker-received-headers-*.jsonl")))
    dec, dup = _decisions_by_rid(jsonl(sorted(d.glob("picker-decisions-*.jsonl"))))
    svc_by_lid = _svc_by_lid(jsonl(sorted(d.glob("svc-headers-*.jsonl"))))
    ok = True
    names = Counter(n for r in recv for n in r["headers"])
    print(f"ext_proc request header names seen (counts): {json.dumps(dict(sorted(names.items())))}")
    leaked = {n: c for n, c in names.items() if n == DEST or n.startswith("x-graybench-")}
    ok &= check(
        bool(recv) and not leaked,
        "extproc_request_forged_absent",
        f"{len(recv)} ext_proc request_headers messages; forged names present: {leaked or 'none'}",
    )
    forged_mac = mac(key, forged_dest)
    counts: Counter[str] = Counter()
    for c in client:
        s = svc_by_lid.get(mac(key, c["lid"]))
        if s is None:
            counts["no_upstream_record"] += 1
            continue
        h = s["headers"]
        if any(n.startswith("x-graybench-") for n in h):
            counts["upstream_x_graybench_name"] += 1
        rid = (h.get("x-request-id") or [""])[0]
        decision = dec.get(rid)
        dest = h.get(DEST, [])
        if not dest:
            counts["upstream_no_override(fail-open)"] += 1
            continue
        if len(dest) != 1:
            counts["upstream_multiple_override_values"] += 1
            continue
        if decision is None or decision["reason"] != "override":
            counts["upstream_override_without_picker_decision"] += 1
            continue
        if dest[0] != mac(key, decision["chosen"]):
            counts["upstream_override_not_pickers"] += 1
            continue
        counts["upstream_override_is_pickers"] += 1
        if dest[0] == forged_mac:
            counts["picker_chose_forged_pod_itself"] += 1
    print(f"upstream classification: {json.dumps(dict(sorted(counts.items())))}")
    bad = sum(
        counts[k]
        for k in (
            "no_upstream_record",
            "upstream_x_graybench_name",
            "upstream_multiple_override_values",
            "upstream_override_without_picker_decision",
            "upstream_override_not_pickers",
        )
    )
    ok &= check(
        bool(client) and bad == 0,
        "upstream_forged_absent",
        f"{len(client)} requests; upstream override value = picker's own (HMAC) in "
        f"{counts['upstream_override_is_pickers']}, no override (fail-open) in "
        f"{counts['upstream_no_override(fail-open)']}, violations {bad}",
    )
    ok &= check(dup == 0, "unique_rid_hash", f"{dup} duplicate rid_hash in decisions")
    return ok


# --- AT-I01 -------------------------------------------------------------------------------------


def echo(d: pathlib.Path, key: bytes, first_n: int) -> bool:
    reqs = jsonl([d / "requests.jsonl.gz"])
    reqs.sort(key=lambda r: int(r["lid"].rsplit("-", 1)[1]))
    total_sent = len(reqs)
    reqs = reqs[:first_n]
    dec_list = jsonl(sorted(d.glob("picker-decisions-*.jsonl")))
    dec, dup = _decisions_by_rid(dec_list)
    svc_by_lid = _svc_by_lid(jsonl(sorted(d.glob("svc-headers-*.jsonl"))))
    uid_ip, slice_ips = _uid_ip(sorted(d.glob("endpointslices-*.json")))
    causes: Counter[str] = Counter()
    echo_mismatch = 0
    matches = 0
    for r in reqs:
        s = svc_by_lid.get(mac(key, r["lid"]))
        if s is None:
            causes[
                "no upstream request (status "
                + str(r["status"])
                + (" " + r["err"] if r["err"] else "")
                + ")"
            ] += 1
            continue
        if r["pod"] and r["pod"] != s["pod_uid"]:
            echo_mismatch += 1
        h = s["headers"]
        rid = (h.get("x-request-id") or [""])[0]
        decision = dec.get(rid)
        dest = h.get(DEST, [])
        if decision is None:
            causes["Envoy fail-open: no picker decision for this request"] += 1
            continue
        if decision["reason"] == "budget":
            causes["picker budget overrun"] += 1
            continue
        if decision["reason"] != "override":
            causes[f"picker fail-open: {decision['reason']}"] += 1
            continue
        if not dest:
            causes["Envoy fail-open: picker decided, header not delivered (message timeout)"] += 1
            continue
        if dest != [mac(key, decision["chosen"])]:
            causes["header delivered is not the picker's value"] += 1
            continue
        served_ip = uid_ip.get(s["pod_uid"])
        chosen_ip = decision["chosen"].rsplit(":", 1)[0].strip("[]")
        if served_ip == chosen_ip:
            matches += 1
        elif chosen_ip not in slice_ips:
            causes["invalid endpoint (chosen not in the EndpointSlices)"] += 1
        else:
            causes["TRUE MISROUTE (header delivered, another pod served)"] += 1
    n = len(reqs)
    share = matches / n if n else 0.0
    peers = Counter(x["gateway"] for x in dec_list)
    by_ip: dict[str, set[str]] = defaultdict(set)
    for p in peers:
        by_ip[p.rsplit(":", 1)[0]].add(p)
    print(
        f"requests sent {total_sent}; evaluated first {n} by loadgen sequence; decisions logged "
        f"{len(dec_list)}; matches {matches}"
    )
    print(f"mismatches by cause: {json.dumps(dict(sorted(causes.items())))}")
    print(
        "picker peers (gateway ids): "
        + json.dumps({ip: len(v) for ip, v in sorted(by_ip.items())})
        + " distinct connections per Envoy pod IP"
    )
    ok = check(n == first_n, "enough_requests", f"{n} of {first_n} evaluated ({total_sent} sent)")
    ok &= check(
        echo_mismatch == 0, "join_path_echo", f"{echo_mismatch} loadgen pod echo != svc log pod"
    )
    ok &= check(dup == 0, "unique_rid_hash", f"{dup} duplicate rid_hash in decisions")
    misroutes = causes["TRUE MISROUTE (header delivered, another pod served)"]
    ok &= check(misroutes == 0, "true_misroutes", f"{misroutes}")
    unexplained = causes["header delivered is not the picker's value"]
    ok &= check(unexplained == 0, "foreign_header", f"{unexplained}")
    ok &= check(
        share >= 0.999, "dispatch_accuracy", f"{matches}/{n} = {share:.4%} (criterion ≥ 99.9 %)"
    )
    return ok


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "config-dump":
        return 0 if config_dump([pathlib.Path(a) for a in argv[1:]]) else 1
    if len(argv) == 4 and argv[0] == "header-order":
        return (
            0
            if header_order(pathlib.Path(argv[1]), read_key(pathlib.Path(argv[2])), argv[3])
            else 1
        )
    if len(argv) == 4 and argv[0] == "echo":
        return (
            0 if echo(pathlib.Path(argv[1]), read_key(pathlib.Path(argv[2])), int(argv[3])) else 1
        )
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
