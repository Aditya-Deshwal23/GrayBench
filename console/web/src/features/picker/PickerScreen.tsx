// Picker inspector (g p): the whole screen in the planned state until M7.4 (D-045 (2)), laid out
// as its design-language wireframe. Each panel lists the refinement report §8 catalog metrics
// (names, units, windows, freshness, verbatim from the API) it will show. Controls are disabled
// with a tooltip naming the milestone. No numbers, no sample rows, no skeletons.
import type { Schemas } from "../../api/client";
import { usePickerState } from "../../api/queries";
import { Badge } from "../../components/Badge";
import { InlineCode } from "../../components/InlineCode";
import { EvidencePill, RECORD } from "../../components/EvidencePill";
import { Panel } from "../../components/Panel";
import { ProvenanceChip } from "../../components/Provenance";
import { QueryView } from "../../components/QueryView";
import { DisabledControl, PlannedView } from "../../components/StateView";
import { PANEL_HEADING, POLL_MS } from "../../lib/constants";

type PickerState = Schemas["PickerState"];
type CatalogMetric = Schemas["CatalogMetric"];

interface PanelSpec {
  id: string;
  title: string;
  /** Catalog metric names this panel shows (matched against the API's catalog). */
  metrics: readonly string[];
  /** Amendment 2026-11-29-R1 additions this panel carries (matched against the API's list). */
  additions: readonly string[];
  extra?: string;
}

const PANELS: readonly PanelSpec[] = [
  {
    id: "cells",
    title: "Cell matrix (pod × class)",
    metrics: [
      "graybench_cell_state",
      "graybench_cell_lcb",
      "graybench_cell_weight",
      "graybench_cell_last_receipt_age_seconds",
    ],
    additions: ["evidence freshness per cell"],
    extra:
      "Glyphs: FULL ● · STAGE ◐ · EXCLUDED ○, each with its word; cells without receipts show — “no evidence”.",
  },
  {
    id: "guards",
    title: "Guards",
    metrics: [
      "graybench_guard_blocks_total",
      "graybench_util_estimate",
      "graybench_allowlist_pods",
    ],
    additions: ["guard blocks by guard"],
  },
  { id: "probes", title: "Probe budget", metrics: ["graybench_probe_ratio"], additions: [] },
  {
    id: "transitions",
    title: "Transitions",
    metrics: ["graybench_transitions_total"],
    additions: [],
  },
  {
    id: "failopen",
    title: "Fail-open by reason",
    metrics: [
      "graybench_failopen_total",
      "graybench_decisions_total",
      "graybench_decision_seconds",
    ],
    additions: ["fail-open counts by reason"],
  },
  {
    id: "receipts",
    title: "Receipt rejects",
    metrics: ["graybench_receipts_total"],
    additions: [],
  },
  {
    id: "caps",
    title: "Cap releases",
    metrics: ["graybench_cap_releases_total"],
    additions: ["cap releases"],
  },
  {
    id: "shares",
    title: "Share estimates",
    metrics: ["graybench_share_estimate"],
    additions: ["share estimates per gateway with their age"],
  },
  {
    id: "exchange",
    title: "Exchange ages",
    metrics: ["graybench_exchange_last_message_age_seconds", "graybench_streams"],
    additions: ["evidence-exchange age per peer"],
  },
  {
    id: "hash",
    title: "Class-table hash and mode",
    metrics: ["graybench_class_table_hash_info", "graybench_mode_info"],
    additions: ["class-table hash"],
  },
];

function metricsFor(catalog: readonly CatalogMetric[], names: readonly string[]): CatalogMetric[] {
  return catalog.filter((m) => names.some((n) => m.metric.includes(n)));
}

function CatalogList({ metrics, path }: { metrics: readonly CatalogMetric[]; path: string }) {
  if (!metrics.length)
    return <p className="small muted">No catalog metric matched; see the full catalog below.</p>;
  return (
    <ul className="chain" aria-label="Catalog metrics">
      {metrics.map((m) => (
        <li key={m.metric} style={{ flexDirection: "column", alignItems: "flex-start" }}>
          <span>
            <InlineCode text={m.metric} />
          </span>
          <span className="faint">
            unit / type: {m.unit_type} · window: {m.window} · freshness: {m.freshness} · {path}:
            {m.line}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Screen({ data }: { data: PickerState }) {
  const milestone = data.planned.building_milestone.id;
  const catalogPath = data.catalog_source.path;
  return (
    <>
      <Panel
        title="Picker inspector"
        id="picker-head"
        pill={<EvidencePill info={RECORD} />}
        provenance={
          <ProvenanceChip
            source="report §8 catalog"
            generatedAt={data.generated_at}
            periodMs={POLL_MS.records}
            sources={data.sources}
            title="Picker inspector"
          />
        }
      >
        <PlannedView
          title="Picker state"
          headingLevel={PANEL_HEADING}
          willShow={data.planned.will_show}
          building={data.planned.building_milestone}
          chain={data.planned.prerequisite_chain}
          controls={
            <>
              <DisabledControl label="Mode ▾" milestone={milestone} />
              <DisabledControl label="Scope ▾" milestone={milestone} />
              <DisabledControl label="Gateway ▾" milestone={milestone} />
            </>
          }
        />
      </Panel>
      <div className="grid-2">
        {PANELS.map((p) => (
          <Panel
            key={p.id}
            id={`picker-${p.id}`}
            title={p.title}
            pill={<Badge tone="planned" label={`planned (${milestone})`} />}
          >
            <p className="small muted">
              Will show, from the picker's /v1/state and metrics (report §8):
            </p>
            <CatalogList metrics={metricsFor(data.catalog, p.metrics)} path={catalogPath} />
            {data.amendment_additions
              .filter((a) => p.additions.some((x) => a.startsWith(x)))
              .map((a) => (
                <p key={a} className="small faint">
                  ui-context Amendment 2026-11-29-R1 addition: <InlineCode text={a} />
                </p>
              ))}
            {p.extra ? <p className="small faint">{p.extra}</p> : null}
          </Panel>
        ))}
      </div>
      <Panel
        title="Full metric catalog (R-021)"
        id="picker-catalog"
        pill={<EvidencePill info={RECORD} />}
      >
        <CatalogList metrics={data.catalog} path={catalogPath} />
      </Panel>
    </>
  );
}

export function PickerScreen() {
  const query = usePickerState();
  return (
    <div className="screen">
      <div className="screen-head">
        <h1>Picker inspector</h1>
        <span className="muted">Explains every decision of C3-CG2.1 once the picker exists.</span>
      </div>
      <QueryView query={query} label="picker state">
        {(data) => <Screen data={data} />}
      </QueryView>
    </div>
  );
}
