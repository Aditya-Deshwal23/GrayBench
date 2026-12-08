#!/usr/bin/env bash
# IT kind_up (P-M1.1; tracker M1.1, ai-workflow P05). Checks the testbed infrastructure that `make kind-up` builds:
#   gateway          Gateway graybench/graybench has Programmed=True
#   envoy_pods       exactly 2 Envoy pods for the Gateway, Ready, on 2 different worker nodes
#   envoy_settings   replicas, resources, spread, patch and concurrency read back from the Envoy Deployment match the
#                    EnvoyProxy graybench/graybench-proxy
#   image_digests    every container and init container in envoy-gateway-system and graybench runs the digest that
#                    deploy/VERSIONS.md records for its image (kube-system: listed, covered by the node image); own
#                    images graybench/<name> (built by `make images`, P-M1.3) instead run the tag of
#                    bin/image/<name>.ref with an imageID that is one of the node's repo digests for that tag
#   node_image       every kind node container (docker inspect) uses the pinned node image reference
#   run_data_mount   a pod on each worker writes through hostPath /graybench-data as root and as UID 65532; the host
#                    sees each file with the expected content (owner printed)
#   svc_pods         (P-OPS1b, D-058 (d)) exactly 5 svc pods in graybench (any phase, not terminating), all Ready;
#                    the detail starts "5/5 svc pods Ready". Needs the deployed testbed (make deploy-testbed): right
#                    after `make kind-up` this check FAILS. A leftover pod of an old ReplicaSet (e.g. phase Failed,
#                    OutOfcpu; deploy/TESTBED.md §12.1) counts, as in the svc_healthy IT
#   cleanup          the test pods and .graybench-data/_it are gone again
# Prints "check <name>: PASS|FAIL <detail>" per check and finally "IT kind_up: PASS|FAIL <details>"; exit 0 only on
# PASS. Runs no workload: the only pods it starts write one small file each and exit. Never edits VERSIONS.md.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KUBECTL="$ROOT/.tools/bin/kubectl"
CTX=kind-graybench
CLUSTER=graybench
NS=graybench
EG_NS=envoy-gateway-system
VERSIONS="$ROOT/deploy/VERSIONS.md"
DATA_DIR="$ROOT/.graybench-data"
IT_DIR="$DATA_DIR/_it"
IT_LABEL=app.kubernetes.io/name=graybench-it
ENVOY_SELECTOR=gateway.envoyproxy.io/owning-gateway-name=graybench,gateway.envoyproxy.io/owning-gateway-namespace=graybench
NONROOT_UID=65532

k() { "$KUBECTL" --context "$CTX" "$@"; }

[[ -x "$KUBECTL" ]] || { echo "missing $KUBECTL — run: make tools" >&2; echo "IT kind_up: FAIL kubectl missing"; exit 1; }
[[ -d "$DATA_DIR" ]] || { echo "missing $DATA_DIR — run: make kind-up" >&2; echo "IT kind_up: FAIL no run-data folder"; exit 1; }
k get --raw /readyz >/dev/null 2>&1 || { echo "IT kind_up: FAIL cluster '$CTX' not reachable (make kind-up)"; exit 1; }

FAILED=()
TOTAL=0
report() { # report <name> <PASS|FAIL> <detail>
  TOTAL=$((TOTAL + 1))
  echo "check $1: $2 $3"
  [[ "$2" == PASS ]] || FAILED+=("$1")
}

TMP="$(mktemp -d "${TMPDIR:-/tmp}/graybench-it.XXXXXX")"

cleanup() {
  k -n "$NS" delete pod -l "$IT_LABEL" --ignore-not-found --wait=true --timeout=60s >/dev/null 2>&1 || true
  rm -rf "$IT_DIR"
}
trap 'cleanup; rm -rf "$TMP"' EXIT

# --- gateway ----------------------------------------------------------------------------------------------------
programmed="$(k -n "$NS" get gateway graybench -o jsonpath='{.status.conditions[?(@.type=="Programmed")].status}' 2>&1 || true)"
if [[ "$programmed" == True ]]; then
  report gateway PASS "Programmed=True"
else
  report gateway FAIL "Programmed='$programmed'"
fi

# --- envoy_pods and envoy_settings (JSON read-back, compared in Python) -----------------------------------------
k -n "$EG_NS" get pods -l "$ENVOY_SELECTOR" -o json >"$TMP/envoy_pods.json"
k get nodes -o json >"$TMP/nodes.json"
k -n "$EG_NS" get deployments -l "$ENVOY_SELECTOR" -o json >"$TMP/envoy_deploy.json"
k -n "$NS" get envoyproxy graybench-proxy -o json >"$TMP/envoyproxy.json"

envoy_out="$(python3 -I - "$TMP"/envoy_pods.json "$TMP"/nodes.json "$TMP"/envoy_deploy.json "$TMP"/envoyproxy.json 2>&1 <<'PY'
import json, sys
pods, nodes, deps, proxy = (json.load(open(a, encoding="utf-8")) for a in sys.argv[1:5])
workers = {n["metadata"]["name"] for n in nodes["items"]
           if "node-role.kubernetes.io/control-plane" not in n["metadata"].get("labels", {})}

# envoy_pods
live = [p for p in pods["items"] if not p["metadata"].get("deletionTimestamp")]
def ready(p):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))
placed = sorted((p["metadata"]["name"], p["spec"].get("nodeName", "")) for p in live)
ok = (len(live) == 2 and all(ready(p) for p in live)
      and len({n for _, n in placed}) == 2 and all(n in workers for _, n in placed))
detail = ", ".join(f"{name}@{node}{'' if ready(p) else ' NOT-READY'}"
                   for (name, node), p in zip(placed, sorted(live, key=lambda p: p["metadata"]["name"])))
print(f"envoy_pods\t{'PASS' if ok else 'FAIL'}\t{len(live)} pods: {detail}; workers {sorted(workers)}")

# envoy_settings
errs = []
if len(deps["items"]) != 1:
    print(f"envoy_settings\tFAIL\texpected 1 Envoy Deployment, found {len(deps['items'])}")
    sys.exit(0)
dep = deps["items"][0]
want = proxy["spec"]["provider"]["kubernetes"]["envoyDeployment"]
tmpl = dep["spec"]["template"]["spec"]
cont = {c["name"]: c for c in tmpl["containers"]}
def norm_res(r):
    return {kind: dict(sorted((r or {}).get(kind, {}).items())) for kind in ("requests", "limits")}
if dep["spec"].get("replicas") != want["replicas"]:
    errs.append(f"replicas {dep['spec'].get('replicas')} != {want['replicas']}")
if norm_res(cont["envoy"].get("resources")) != norm_res(want["container"]["resources"]):
    errs.append(f"envoy resources {cont['envoy'].get('resources')} != {want['container']['resources']}")
sm_want = next(c for c in want["patch"]["value"]["spec"]["template"]["spec"]["containers"] if c["name"] == "shutdown-manager")
if norm_res(cont["shutdown-manager"].get("resources")) != norm_res(sm_want["resources"]):
    errs.append(f"shutdown-manager resources {cont['shutdown-manager'].get('resources')} != {sm_want['resources']}")
tsc_have = tmpl.get("topologySpreadConstraints", [])
tsc_want = want["pod"]["topologySpreadConstraints"]
if tsc_have != tsc_want:
    errs.append(f"topologySpreadConstraints {tsc_have} != {tsc_want}")
args = cont["envoy"].get("args", [])
conc = proxy["spec"].get("concurrency")
flag = [args[i + 1] for i, a in enumerate(args[:-1]) if a == "--concurrency"]
if flag != [str(conc)]:
    errs.append(f"envoy --concurrency args {flag} != [{conc}]")
pods_qos = sorted({p.get("status", {}).get("qosClass", "?") for p in live})
if pods_qos != ["Guaranteed"]:
    errs.append(f"pod QoS {pods_qos} != [Guaranteed]")
summary = (f"replicas {dep['spec'].get('replicas')}; envoy {norm_res(cont['envoy'].get('resources'))}; "
           f"shutdown-manager {norm_res(cont['shutdown-manager'].get('resources'))}; spread "
           + ", ".join(f"{t['topologyKey']} maxSkew {t['maxSkew']} {t['whenUnsatisfiable']} "
                       f"nodeTaintsPolicy {t.get('nodeTaintsPolicy')} matchLabelKeys {t.get('matchLabelKeys')}"
                       for t in tsc_have)
           + f"; --concurrency {flag}; QoS {pods_qos}")
print(f"envoy_settings\t{'FAIL' if errs else 'PASS'}\t{'; '.join(errs) if errs else summary}")
PY
)" || envoy_out="envoy_pods	FAIL	read-back script failed: ${envoy_out//$'\n'/ }"
while IFS=$'\t' read -r name status detail; do
  [[ -n "$name" ]] && report "$name" "$status" "$detail"
done <<<"$envoy_out"

# --- image_digests ----------------------------------------------------------------------------------------------
k -n "$EG_NS" get pods -o json >"$TMP/eg_pods.json"
k -n "$NS" get pods -o json >"$TMP/tb_pods.json"
k -n kube-system get pods -o json >"$TMP/ks_pods.json"
# Own images: the tag `make images` loaded (bin/image/<name>.ref) and each node's repo digests for it.
own_lines=""
for ref_file in "$ROOT"/bin/image/*.ref; do
  [[ -f "$ref_file" ]] || continue
  read -r own_ref _ <"$ref_file"
  for node in $(docker ps --filter "label=io.x-k8s.kind.cluster=$CLUSTER" --format '{{.Names}}' | sort); do
    digests="$(docker exec "$node" crictl inspecti -o json "$own_ref" 2>/dev/null \
      | python3 -I -c 'import json,sys; print(" ".join(json.load(sys.stdin)["status"]["repoDigests"]))' 2>/dev/null || true)"
    own_lines+="$own_ref"$'\t'"$node"$'\t'"$digests"$'\n'
  done
done
printf '%s' "$own_lines" >"$TMP/own_images.tsv"
img_out="$(python3 -I - "$VERSIONS" "$TMP"/eg_pods.json "$TMP"/tb_pods.json "$TMP"/ks_pods.json "$TMP"/own_images.tsv 2>&1 <<'PY'
import json, re, sys
versions = open(sys.argv[1], encoding="utf-8").read()
own = {}  # (canonical repo, tag) -> {node: set of repo digests}
for line in open(sys.argv[5], encoding="utf-8"):
    parts = line.rstrip("\n").split("\t")
    if len(parts) == 3 and parts[0]:
        repo_tag, node, digests = parts
        own.setdefault(repo_tag, {})[node] = set(digests.split())
def load(path):
    return json.load(open(path, encoding="utf-8"))
pin = {}
for m in re.finditer(r"([a-z0-9][a-z0-9./_-]*):([A-Za-z0-9._-]+)@sha256:([0-9a-f]{64})", versions):
    repo, tag, digest = m.groups()
    pin.setdefault(repo, set()).add((tag, digest))
def canon(repo):
    first = repo.split("/")[0]
    if "." not in first and ":" not in first and first != "localhost":
        repo = "docker.io/" + (repo if "/" in repo else "library/" + repo)
    return repo
pins = {}
for repo, vals in pin.items():
    pins.setdefault(canon(repo), set()).update(vals)
def split(image):
    image = image.split("@", 1)[0]
    repo, tag = (image.rsplit(":", 1) if ":" in image.rsplit("/", 1)[-1] else (image, None))
    return canon(repo), tag
rows, bad = [], []
for ns, path in (("envoy-gateway-system", sys.argv[2]), ("graybench", sys.argv[3])):
    for p in load(path)["items"]:
        st = p.get("status", {})
        # Repository and tag come from the pod spec: for an image pulled by digest, containerd reports
        # status.image as a local "sha256:<config>" ID. The running digest comes from status.imageID.
        for kind, skey, ckey in (("init", "initContainers", "initContainerStatuses"),
                                 ("container", "containers", "containerStatuses")):
            spec_image = {c["name"]: c["image"] for c in p["spec"].get(skey, []) or []}
            for c in st.get(ckey, []) or []:
                repo, tag = split(spec_image.get(c["name"], c["image"]))
                image_id = c.get("imageID", "")
                got = image_id.rsplit("@sha256:", 1)[-1] if "@sha256:" in image_id else ""
                id_repo = canon(image_id.split("@", 1)[0]) if got else ""
                line = f"{ns}/{p['metadata']['name']}/{c['name']} ({kind}) {repo}:{tag} imageID sha256:{got[:12]}"
                if repo.startswith("docker.io/graybench/"):
                    # Own image: kind re-imports it under its own name, so compare with the repo digests of the node.
                    node_digests = next((v.get(p["spec"].get("nodeName", ""), set()) for k, v in own.items()
                                         if canon(k.rsplit(":", 1)[0]) == repo and k.rsplit(":", 1)[1] == tag), None)
                    rows.append(line + " (own image, bin/image/*.ref)")
                    if node_digests is None or image_id not in node_digests:
                        bad.append(line + f" vs bin/image/*.ref tag/node digests {sorted(node_digests or [])}"
                                   + f" (full imageID {image_id})")
                    continue
                want = pins.get(repo, set())
                ok = bool(got) and id_repo == repo and any(d == got and (tag is None or t == tag) for t, d in want)
                rows.append(line)
                if not ok:
                    bad.append(line + f" vs VERSIONS.md {sorted((t, d) for t, d in want) or 'NOT PINNED'}"
                               + f" (full imageID {c.get('imageID','')})")
ks = sorted({c["image"] for p in load(sys.argv[4])["items"]
             for c in (p.get("status", {}).get("containerStatuses") or [])})
if not rows:
    bad.append("no container statuses found")
status = "FAIL" if bad else "PASS"
n_own = sum(r.endswith("(own image, bin/image/*.ref)") for r in rows)
detail = (f"{len(rows) - n_own} containers match VERSIONS.md digests, {n_own} own-image containers match "
          f"bin/image/*.ref" if not bad else "; ".join(bad))
detail += "; kube-system (covered by the node image): " + ", ".join(ks)
print(f"image_digests\t{status}\t{detail}")
for r in rows:
    print(f"#\t{r}")
PY
)" || img_out="image_digests	FAIL	digest script failed: ${img_out//$'\n'/ }"
while IFS=$'\t' read -r name status detail; do
  if [[ "$name" == "#" ]]; then echo "  $status${detail:+ $detail}"; elif [[ -n "$name" ]]; then report "$name" "$status" "$detail"; fi
done <<<"$img_out"

# --- node_image -------------------------------------------------------------------------------------------------
node_pin="$(grep -oE 'kindest/node:v[0-9.]+@sha256:[0-9a-f]{64}' "$VERSIONS" | sort -u)"
node_bad=()
node_ok=()
for c in $(docker ps -a --filter "label=io.x-k8s.kind.cluster=$CLUSTER" --format '{{.Names}}' | sort); do
  ref="$(docker inspect "$c" --format '{{.Config.Image}}')"
  if [[ "$(wc -l <<<"$node_pin" | tr -d ' ')" == 1 && "$ref" == "$node_pin" ]]; then node_ok+=("$c"); else node_bad+=("$c=$ref"); fi
done
if [[ ${#node_ok[@]} -eq 3 && ${#node_bad[@]} -eq 0 ]]; then
  report node_image PASS "${node_ok[*]} use $node_pin"
else
  report node_image FAIL "pinned '$node_pin'; ok: ${node_ok[*]:-none}; mismatch: ${node_bad[*]:-none}"
fi

# --- run_data_mount ---------------------------------------------------------------------------------------------
pg_image="$(grep -oE 'docker\.io/library/postgres:[A-Za-z0-9.-]+@sha256:[0-9a-f]{64}' "$VERSIONS" | sort -u)"
mkdir -p "$IT_DIR"
run_id="$(date +%s)-$$"
mount_ok=()
mount_bad=()
for node in $(k get nodes -l '!node-role.kubernetes.io/control-plane' -o jsonpath='{.items[*].metadata.name}'); do
  for uid in 0 "$NONROOT_UID"; do
    pod="it-kind-up-${node}-u${uid}"
    file="${node}-u${uid}.txt"
    content="graybench IT kind_up $run_id node=$node uid=$uid"
    k apply -f - >/dev/null <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: $pod
  namespace: $NS
  labels: {app.kubernetes.io/name: graybench-it, app.kubernetes.io/part-of: graybench}
spec:
  nodeName: $node
  restartPolicy: Never
  securityContext: {runAsUser: $uid, runAsGroup: $uid}
  containers:
    - name: write
      image: $pg_image
      command: ["/bin/sh", "-c", 'printf "%s" "\$IT_CONTENT" > "/graybench-data/_it/\$IT_FILE" && id -u']
      env:
        - {name: IT_CONTENT, value: "$content"}
        - {name: IT_FILE, value: "$file"}
      volumeMounts:
        - {name: data, mountPath: /graybench-data}
  volumes:
    - name: data
      hostPath: {path: /graybench-data, type: Directory}
EOF
    if k -n "$NS" wait --for=jsonpath='{.status.phase}'=Succeeded "pod/$pod" --timeout=120s >/dev/null 2>&1; then
      host_file="$IT_DIR/$file"
      if [[ -f "$host_file" && "$(cat "$host_file")" == "$content" ]]; then
        # GNU stat first (Linux; BSD stat -c fails), then BSD stat (macOS; GNU stat -f is a file-system stat).
        owner="$(stat -c '%u:%g' "$host_file" 2>/dev/null || stat -f '%u:%g' "$host_file")"
        mount_ok+=("$node/uid$uid(pod id -u=$(k -n "$NS" logs "$pod" | tr -d '\r\n'),host owner $owner)")
      else
        mount_bad+=("$node/uid$uid: host file missing or content differs")
      fi
    else
      phase="$(k -n "$NS" get pod "$pod" -o jsonpath='{.status.phase}' 2>&1 || true)"
      logs="$(k -n "$NS" logs "$pod" 2>&1 | tr '\n' ' ' || true)"
      mount_bad+=("$node/uid$uid: pod phase '$phase' logs: $logs")
    fi
  done
done
if [[ ${#mount_ok[@]} -eq 4 && ${#mount_bad[@]} -eq 0 ]]; then
  report run_data_mount PASS "${mount_ok[*]}"
else
  report run_data_mount FAIL "ok: ${mount_ok[*]:-none}; failed: ${mount_bad[*]:-none}"
fi

# --- svc_pods (P-OPS1b, D-058 (d)) -----------------------------------------------------------------------------
k -n "$NS" get pods -l app.kubernetes.io/name=svc -o json >"$TMP/svc_pods.json"
svc_out="$(python3 -I - "$TMP/svc_pods.json" 2>&1 <<'PY'
import json, sys
pods = json.load(open(sys.argv[1], encoding="utf-8"))["items"]
live = [p for p in pods if not p["metadata"].get("deletionTimestamp")]
def ready(p):
    return any(c["type"] == "Ready" and c["status"] == "True" for c in p.get("status", {}).get("conditions", []))
n_ready = sum(1 for p in live if ready(p))
desc = ", ".join(f"{p['metadata']['name']} {p.get('status', {}).get('phase', '?')}"
                 f"{' Ready' if ready(p) else ' not Ready'}" + (f" ({p['status']['reason']})" if p.get("status", {}).get("reason") else "")
                 for p in sorted(live, key=lambda p: p["metadata"]["name"]))
ok = len(live) == 5 and n_ready == 5
print(("PASS\t" if ok else "FAIL\t") + f"{n_ready}/{len(live)} svc pods Ready (want 5/5): {desc or 'none (make deploy-testbed)'}")
PY
)" || svc_out="FAIL	svc pod script failed: ${svc_out//$'\n'/ }"
IFS=$'\t' read -r st detail <<<"$svc_out"
report svc_pods "$st" "$detail"

# --- cleanup ----------------------------------------------------------------------------------------------------
cleanup
left_pods="$(k -n "$NS" get pods -l "$IT_LABEL" -o name 2>&1 || true)"
if [[ -z "$left_pods" && ! -e "$IT_DIR" && -d "$DATA_DIR" ]]; then
  report cleanup PASS "test pods deleted; $IT_DIR removed; $DATA_DIR kept"
else
  report cleanup FAIL "pods left: '${left_pods}'; _it exists: $([[ -e "$IT_DIR" ]] && echo yes || echo no)"
fi

if [[ ${#FAILED[@]} -eq 0 ]]; then
  echo "IT kind_up: PASS $TOTAL/$TOTAL checks"
  exit 0
fi
echo "IT kind_up: FAIL ${#FAILED[@]}/$TOTAL checks failed: ${FAILED[*]}"
exit 1
