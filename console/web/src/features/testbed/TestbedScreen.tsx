// Testbed: configured facts (from the repository and this machine's deploy record) kept apart from
// live observations (kubectl get by the console API, with their age). Read-only: no routing,
// endpoint, picker or fault control (UI-A2).
import { usePreflight, useTestbed, type Testbed } from "../../api/queries";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { FreshnessIndicator } from "../../components/FreshnessIndicator";
import { KeyValueList } from "../../components/KeyValueList";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView, UnavailableView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import { POLL_MS, SHORT_SHA256 } from "../../lib/constants";
import { formatInt, shortHash } from "../../lib/format";
import { appOf, podReady, summarize } from "./live";

type Pod = Testbed["live"]["pods"][number];
type Condition = Testbed["live"]["gateways"][number]["conditions"][number];

/** The table headings of deploy/VERSIONS.md shown here (component and pinned version only). */
const VERSION_TABLES = ["Gateway and cluster", "Testbed images"];

/** A verbatim Markdown cell without emphasis and code marks, cut before its explanatory note. */
export function plainCell(cell: string): string {
  const text = cell.replaceAll("**", "").replaceAll("`", "").trim();
  const cut = text.search(/ \(| — |; /);
  return cut > 0 ? text.slice(0, cut) : text;
}

function conditionText(conditions: readonly Condition[], types: readonly string[]): string {
  return types
    .map((type) => {
      const c = conditions.find((x) => x.type === type);
      return `${type} ${c ? c.status : "not reported"}`;
    })
    .join(", ");
}

const POD_COLUMNS: readonly ColumnSpec<Pod>[] = [
  { id: "ns", header: "Namespace", value: (p) => p.namespace },
  { id: "name", header: "Pod", value: (p) => p.name },
  { id: "app", header: "App", value: (p) => appOf(p) || null },
  { id: "ready", header: "Containers ready", value: (p) => p.ready },
  { id: "phase", header: "Phase", value: (p) => p.phase },
  { id: "restarts", header: "Restarts", numeric: true, value: (p) => p.restarts },
  { id: "node", header: "Node", value: (p) => p.node },
  { id: "up", header: "Ready", value: (p) => (podReady(p) ? "yes" : "no") },
];

function Configured({ data }: { data: Testbed }) {
  const preflight = usePreflight();
  const deploy = preflight.data?.checks.find((c) => c.id === "deploy");
  const images = preflight.data?.checks.find((c) => c.id === "images");
  const tables = data.versions.filter((t) => VERSION_TABLES.includes(t.heading ?? ""));
  return (
    <div className="stack">
      <Panel id="classes" title="Request classes and routes" tag={<Tag kind="configured" />}>
        <div className="table-scroll">
          <table>
            <caption className="visually-hidden">Request classes, their routes and targets</caption>
            <thead>
              <tr>
                <th scope="col">Class</th>
                <th scope="col">Route</th>
                <th scope="col" className="num">
                  Latency target, p99 (ms)
                </th>
                <th scope="col" className="num">
                  Route timeout (ms)
                </th>
              </tr>
            </thead>
            <tbody>
              {data.classes.map((c) => (
                <tr key={c.name}>
                  <th scope="row">{c.name}</th>
                  <td>
                    <code>
                      {c.method} {c.path}
                    </code>
                  </td>
                  <td className="num">{formatInt(c.slo_ms)}</td>
                  <td className="num">{formatInt(c.route_timeout_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="small faint">
          From <code>deploy/classes.yaml</code>
          {data.classes_hash
            ? `, class-table hash ${shortHash(data.classes_hash, SHORT_SHA256)}`
            : ""}
          . A request's class comes from its route only.
        </p>
      </Panel>
      <Panel id="deploy" title="This machine's deploy" tag={<Tag kind="configured" />}>
        {preflight.data ? (
          <KeyValueList
            items={[
              { label: "Deploy record", value: deploy?.detail, reason: "no deploy check" },
              { label: "Images", value: images?.detail, reason: "no image check" },
              {
                label: "Envoy Gateway",
                value: `pinned ${data.eg_version.pinned ?? "—"}; live controller ${data.eg_version.live_controller_image ?? `unknown (${data.eg_version.live_reason ?? "not observed"})`}`,
              },
            ]}
          />
        ) : preflight.isError ? (
          <ErrorView title="The deploy record" error={preflight.error} />
        ) : (
          <LoadingView label="the deploy record" />
        )}
        <p className="small faint">
          From <code>.graybench-data/deploy-records/latest.json</code> and{" "}
          <code>bin/image/*.ref</code> on this machine.
        </p>
      </Panel>
      {tables.map((t) => (
        <Panel
          key={t.heading}
          id={`versions-${t.source.line ?? 0}`}
          title={`Pinned: ${(t.heading ?? "").toLowerCase()}`}
          tag={<Tag kind="configured" />}
        >
          <div className="table-scroll">
            <table>
              <caption className="visually-hidden">{t.heading}</caption>
              <thead>
                <tr>
                  <th scope="col">{t.header[0]}</th>
                  <th scope="col">Pinned</th>
                </tr>
              </thead>
              <tbody>
                {t.rows.map((r) => (
                  <tr key={r.cells[0]}>
                    <th scope="row" className="wrap">
                      {plainCell(r.cells[0] ?? "")}
                    </th>
                    <td className="wrap">
                      <code>{plainCell(r.cells[1] ?? "")}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="small faint">
            From <code>{t.source.path}</code>
            {t.source.line ? ` line ${t.source.line}` : ""}.
          </p>
        </Panel>
      ))}
    </div>
  );
}

function Pods({ data }: { data: Testbed }) {
  const live = data.live;
  if (!summarize(live).answering) return null;
  const observed = live.observed_at ? (
    <FreshnessIndicator at={live.observed_at.value} periodMs={POLL_MS.testbed} label="observed" />
  ) : null;
  return (
    <Panel id="pods" title="Pods" tag={<Tag kind="live" />} tools={observed} flush>
      <DataTable
        caption="Pods in the GrayBench and Envoy Gateway namespaces"
        columns={POD_COLUMNS}
        rows={live.pods}
        rowId={(p) => `${p.namespace}/${p.name}`}
        empty={{
          sentence: "No pods were observed.",
          command: "make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5",
        }}
      />
    </Panel>
  );
}

function Live({ data }: { data: Testbed }) {
  const live = data.live;
  const s = summarize(live);
  const observed = live.observed_at ? (
    <FreshnessIndicator at={live.observed_at.value} periodMs={POLL_MS.testbed} label="observed" />
  ) : null;
  if (!s.answering) {
    return (
      <Panel id="live" title="Observed now" tag={<Tag kind="live" />} tools={observed}>
        <UnavailableView
          title={`The cluster ${live.context} is not answering`}
          reason={live.reason ?? "kubectl get gave no answer"}
          commands={["make kind-up", "make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5"]}
        />
        <p className="small muted">
          Start Docker Desktop first; then the commands above bring the kind cluster and the testbed
          up. The configured facts beside stay valid.
        </p>
      </Panel>
    );
  }
  return (
    <div className="stack">
      <Panel id="live" title="Observed now" tag={<Tag kind="live" />} tools={observed}>
        <KeyValueList
          label="Live summary"
          items={[
            { label: "Cluster", value: <code>{live.context}</code> },
            { label: "Nodes Ready", value: `${s.nodesReady} of ${s.nodes}` },
            { label: "Gateway pods Ready", value: `${s.envoyReady} of ${s.envoy}` },
            { label: "Service pods Ready", value: `${s.svcReady} of ${s.svc}` },
            {
              label: "Other pods",
              value: s.others.length
                ? s.others.map((o) => `${o.name} ${o.ready ? "Ready" : "not Ready"}`).join(", ")
                : null,
              reason: "none observed",
            },
          ]}
        />
        <h3>Gateways</h3>
        <ul className="checklist" aria-label="Gateways">
          {live.gateways.map((g) => (
            <li key={`${g.namespace}/${g.name}`}>
              <span aria-hidden="true" />
              <strong>
                {g.namespace}/{g.name}
              </strong>
              <span className="why small">
                class {g.class_name ?? "—"};{" "}
                {conditionText(g.conditions, ["Accepted", "Programmed"])}
              </span>
            </li>
          ))}
        </ul>
        <h3>Routes</h3>
        <ul className="checklist" aria-label="Routes">
          {live.httproutes.map((r) => (
            <li key={`${r.namespace}/${r.name}`}>
              <span aria-hidden="true" />
              <strong>{r.name}</strong>
              <span className="why small">
                {r.parents
                  .map((p) => conditionText(p.conditions, ["Accepted", "ResolvedRefs"]))
                  .join("; ") || "no parent status reported"}
              </span>
            </li>
          ))}
        </ul>
        <h3>Nodes</h3>
        <ul className="checklist" aria-label="Nodes">
          {live.nodes.map((n) => (
            <li key={n.name}>
              <span aria-hidden="true" />
              <strong>{n.name}</strong>
              <span className="why small">
                {n.ready === null ? "readiness not reported" : n.ready ? "Ready" : "not Ready"};{" "}
                {n.roles.join(", ") || "worker"}; kubelet {n.kubelet_version ?? "—"}
              </span>
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}

export function TestbedScreen() {
  const testbed = useTestbed();
  return (
    <div className="page">
      <div className="page-head">
        <h1>Testbed</h1>
        <p className="lead">
          The kind testbed on this machine. Configured facts come from the repository and this
          machine's deploy record; observations come from kubectl get, read by the console API, and
          show their age. This page changes nothing.
        </p>
      </div>
      {testbed.data ? (
        <>
          <div className="grid-2">
            <Configured data={testbed.data} />
            <Live data={testbed.data} />
          </div>
          <Pods data={testbed.data} />
        </>
      ) : testbed.isError ? (
        <ErrorView
          title="The testbed"
          error={testbed.error}
          onRetry={() => void testbed.refetch()}
        />
      ) : (
        <LoadingView label="the testbed" />
      )}
    </div>
  );
}
