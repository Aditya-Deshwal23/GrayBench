// Testbed health (live kubectl get, dev host): per component — version (image tag), ready / total
// replicas, restarts; nodes Ready; Gateway conditions. "unavailable + reason" when the cluster
// cannot be read (the API's reason, verbatim).
import { useMemo } from "react";
import type { Schemas } from "../../api/client";
import { useTestbed } from "../../api/queries";
import { Badge } from "../../components/Badge";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { EvidencePill } from "../../components/EvidencePill";
import { useInspector } from "../../components/Inspector";
import { Panel } from "../../components/Panel";
import { ProvenanceChip } from "../../components/Provenance";
import { QueryView } from "../../components/QueryView";
import { UnavailableView } from "../../components/StateView";
import { POLL_MS } from "../../lib/constants";
import { imageTag } from "./format";

type Testbed = Schemas["Testbed"];
const NAME = "app.kubernetes.io/name";

interface Component {
  key: string;
  namespace: string;
  name: string;
  versions: string;
  replicas: number | null;
  ready: number | null;
  pods: number;
  restarts: number;
}

export function components(testbed: Testbed): Component[] {
  const live = testbed.live;
  return live.deployments.map((d) => {
    const app = d.app_labels[NAME] ?? d.name;
    const pods = live.pods.filter(
      (p) => p.namespace === d.namespace && (p.app_labels[NAME] ?? "") === app,
    );
    const images = new Set(
      pods.flatMap((p) => p.containers.map((c) => `${c.name} ${imageTag(c.image)}`)),
    );
    return {
      key: `${d.namespace}/${d.name}`,
      namespace: d.namespace,
      name: d.name,
      versions: [...images].sort().join(", ") || "—",
      replicas: d.replicas,
      ready: d.ready_replicas,
      pods: pods.length,
      restarts: pods.reduce((sum, p) => sum + p.restarts, 0),
    };
  });
}

function Health({ testbed }: { testbed: Testbed }) {
  const inspector = useInspector();
  const live = testbed.live;
  const rows = useMemo(() => components(testbed), [testbed]);
  const columns = useMemo<ColumnSpec<Component>[]>(
    () => [
      { id: "name", header: "component", value: (r) => r.name },
      { id: "ns", header: "namespace", value: (r) => r.namespace },
      { id: "ver", header: "version (container image tag)", value: (r) => r.versions, wrap: true },
      {
        id: "ready",
        header: "ready / total",
        numeric: true,
        value: (r) => (r.replicas === null ? null : `${r.ready ?? "—"}/${r.replicas}`),
        reason: () => "replica count not reported",
      },
      {
        id: "restarts",
        header: "restarts",
        unit: "count, since pod start",
        numeric: true,
        value: (r) => r.restarts,
      },
    ],
    [],
  );
  if (live.availability !== "available") {
    return (
      <UnavailableView
        title="Live testbed not readable"
        reason={live.reason ?? "the API gave no reason"}
        command="make up"
      />
    );
  }
  const nodesReady = live.nodes.filter((n) => n.ready).length;
  const gateway = live.gateways[0];
  const programmed = gateway?.conditions.find((c) => c.type === "Programmed");
  return (
    <>
      <p className="small muted">
        Context <code>{live.context}</code> · nodes Ready {nodesReady} of {live.nodes.length} ·
        Gateway {gateway ? `${gateway.namespace}/${gateway.name}` : "—"}{" "}
        {programmed ? (
          <Badge
            tone={programmed.status === "True" ? "ok" : "warn"}
            label={`Programmed ${programmed.status}`}
          />
        ) : (
          <Badge tone="warn" label="Programmed unknown" />
        )}
      </p>
      <DataTable
        caption="Testbed components (live kubectl get)"
        columns={columns}
        rows={rows}
        rowId={(r) => r.key}
        onOpen={(r) => {
          const deployment = live.deployments.find((d) => `${d.namespace}/${d.name}` === r.key);
          inspector.show({
            title: r.key,
            copy: r.name,
            items: [
              { label: "replicas (desired)", value: deployment?.replicas ?? null },
              { label: "ready replicas", value: deployment?.ready_replicas ?? null },
              { label: "updated replicas", value: deployment?.updated_replicas ?? null },
              {
                label: "generation / observed",
                value: deployment
                  ? `${deployment.generation ?? "—"} / ${deployment.observed_generation ?? "—"}`
                  : null,
              },
              { label: "images", value: r.versions },
              {
                label: "observed at",
                value: live.observed_at
                  ? `${live.observed_at.value} (${live.observed_at.clock})`
                  : null,
              },
            ],
          });
        }}
        empty={{
          sentence: "No deployments in the allow-listed namespaces.",
          command: "make deploy-testbed",
        }}
      />
    </>
  );
}

export function TestbedHealth() {
  const query = useTestbed();
  const data = query.data;
  return (
    <Panel
      title="Testbed health"
      id="testbed-health"
      pill={data ? <EvidencePill info={data.live.evidence} /> : null}
      provenance={
        data ? (
          <ProvenanceChip
            source="kubectl get"
            run={data.live.context}
            generatedAt={data.live.observed_at ?? data.generated_at}
            periodMs={POLL_MS.testbed}
            sources={data.sources}
            title="Testbed health"
          />
        ) : null
      }
    >
      <QueryView query={query} label="testbed health">
        {(testbed) => <Health testbed={testbed} />}
      </QueryView>
    </Panel>
  );
}
