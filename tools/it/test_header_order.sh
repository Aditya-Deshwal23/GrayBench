#!/usr/bin/env bash
# IT header_order (AT-I09, P-M5.1): the client forges x-gateway-destination-endpoint (naming a real svc pod) and the
# x-graybench-* headers. They must be absent from the ext_proc request message (picker testbed received-header log:
# names, values as HMACs) and, upstream (svc testbed header log), the only x-gateway-destination-endpoint may be the
# picker's own value for that request — compared by HMAC under a per-run key, never by name alone.
# Fixed before any run: 25 requests per class per Envoy replica (200 in all), sequential, picker seed 91603.
# Development host: functional evidence only (PROXY + K8S-dev, D-042). Raw data stays under .graybench-data (ignored).
set -euo pipefail
NAME=header_order
# shellcheck source=tools/it/picker_it_lib.sh
source "$(dirname "$0")/picker_it_lib.sh"
trap on_exit EXIT

PICKER_SEED=91603
PER_CLASS_PER_REPLICA=25
RUN_ID="it-header-order-$(date -u +%Y%m%dt%H%M%Sz)"
OUT="$DATA_DIR/it/$NAME/$RUN_ID"
preflight
mkdir -p "$OUT"
echo "run $RUN_ID: picker seed $PICKER_SEED; $PER_CLASS_PER_REPLICA requests per class per Envoy replica; output $OUT"
make_key
HELM_CHANGED=1
helm_testbed --set picker.decisionLog=true --set picker.debugReceivedHeaders=true --set-string picker.runId="$RUN_ID" \
  --set picker.hmacSecret="$HMAC_SECRET" --set picker.seed="$PICKER_SEED" \
  --set svc.debugHeaderLog=true --set svc.headerLogSecret="$HMAC_SECRET" --set-string svc.runId="$RUN_ID"
echo "picker: decision log + received-header log on; svc: header log on (run $RUN_ID)"
apply_arm

# A real svc pod that is not the picker's choice in general: the first Ready pod by name.
k -n "$NS" get pods -l app.kubernetes.io/name=svc -o json >"$OUT/svc-pods.json"
FORGED="$("$PY" -I -c '
import json, sys
pods = [p for p in json.load(open(sys.argv[1]))["items"] if any(
    c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))]
p = sorted(pods, key=lambda p: p["metadata"]["name"])[0]
print(p["status"]["podIP"] + ":8080")' "$OUT/svc-pods.json")"
echo "forged x-gateway-destination-endpoint: a real svc pod (value kept out of the logs; HMAC in the report)"

: >"$OUT/client.jsonl"
while read -r pod ip; do
  port_forward "$EG_NS" "$pod" 10080
  "$PY" -I - "$PF_PORT" "$pod" "$PER_CLASS_PER_REPLICA" "$FORGED" "$OUT/client.jsonl" <<'PY'
import http.client, json, sys
port, gateway, per_class, forged, out = int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
paths = {"read": "/api/read?size=1&key={i}", "list": "/api/list?size=1", "search": "/api/search?size=1",
         "export": "/api/export?size=1"}
forged_headers = {"x-gateway-destination-endpoint": forged, "x-graybench-class": "export",
                  "x-graybench-feedback": "v=2;svc_us=1;wait_us=0", "x-graybench-pod": "forged-pod"}
with open(out, "a", encoding="utf-8") as f:
    n = 0
    for i in range(per_class):
        for cls, tmpl in paths.items():
            lid = f"hdr-{gateway[-5:]}-{n}"
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                conn.request("GET", tmpl.format(i=i), headers={"Host": "graybench.test", "x-loadgen-id": lid,
                                                              **forged_headers})
                resp = conn.getresponse()
                resp.read()
                rec = {"lid": lid, "class": cls, "gateway": gateway, "status": resp.status,
                       "pod": resp.getheader("x-graybench-pod") or "", "err": ""}
            except OSError as e:
                rec = {"lid": lid, "class": cls, "gateway": gateway, "status": 0, "pod": "", "err": type(e).__name__}
            finally:
                conn.close()
            f.write(json.dumps(rec) + "\n")
            n += 1
PY
  stop_forwards
  echo "sent $((PER_CLASS_PER_REPLICA * 4)) forged requests through $pod ($ip)"
done < <(envoy_pods)
"$PY" -I -c '
import json, sys, collections
c = collections.Counter((r["status"], r["err"]) for r in map(json.loads, open(sys.argv[1])))
print("client results (status, err):", dict(c))' "$OUT/client.jsonl"

# Roll back and restore now, so the pods close their logs before the analysis.
old_svc="$(pods_of "$NS" svc)"; old_picker="$(pods_of "$PICKER_NS" picker)"
graybench arms rollback >/dev/null && ARM_APPLIED=0
helm_testbed && HELM_CHANGED=0
# shellcheck disable=SC2086
wait_gone "$NS" $old_svc
# shellcheck disable=SC2086
wait_gone "$PICKER_NS" $old_picker
echo "arm rolled back, defaults restored, old pods terminated"
cp "$DATA_DIR/$RUN_ID"/picker-*.jsonl "$DATA_DIR/$RUN_ID"/svc-headers-*.jsonl "$OUT/"

if "$PY" -I "$REPORT" header-order "$OUT" "$KEY_FILE" "$FORGED" | tee "$OUT/report.txt"; then
  summary="$(grep -E '^check (extproc_request_forged_absent|upstream_forged_absent)' "$OUT/report.txt" | sed 's/^check //' | tr '\n' ';')"
  finish PASS "$summary"
else
  finish FAIL "$(grep ': FAIL' "$OUT/report.txt" | sed 's/^check //' | tr '\n' ';')"
fi
