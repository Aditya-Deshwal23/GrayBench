// Picker: what is implemented today (a functional stub) and what is not (the GrayBench algorithm
// outside simulation). No fictional picker state: the only picker evidence is the recorded routing
// check of the stub on a development machine, labelled as such.
import { usePreflight, useFixture, useTestbed } from "../../api/queries";
import { StateIcon } from "../../components/Badge";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { KeyValueList } from "../../components/KeyValueList";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import type { RoutingCheck } from "../../lib/fixtures";
import { formatDate, formatInt } from "../../lib/format";
import { appOf, podReady } from "../testbed/live";

const CHECK_COLUMNS: readonly ColumnSpec<RoutingCheck>[] = [
  { id: "name", header: "Check", wrap: true, value: (c) => c.name },
  { id: "result", header: "Result", value: (c) => c.result },
  { id: "detail", header: "Detail", wrap: true, value: (c) => c.detail },
];

function Today() {
  const proof = useFixture("routing-proof");
  const testbed = useTestbed();
  const preflight = usePreflight();
  const live = testbed.data?.live;
  const pickers =
    live?.pods.filter((p) => p.namespace === "graybench" && appOf(p) === "picker") ?? [];
  const routing = preflight.data?.checks.find((c) => c.id === "routing");
  return (
    <Panel id="today" title="What runs today">
      <ul className="checklist" aria-label="Picker status">
        <li>
          <StateIcon state="done" word="implemented" />
          <strong>Functional stub</strong>
          <span className="why">
            {proof.data
              ? `${proof.data.fixture.picker[0]?.toUpperCase() ?? ""}${proof.data.fixture.picker.slice(1)}.`
              : "A stub that picks a Ready pod at random."}{" "}
            It proves the wiring behind Envoy Gateway's external processing, not any balancing idea.
          </span>
        </li>
        <li>
          <StateIcon state="failed" word="not implemented" />
          <strong>The GrayBench algorithm (C3-CG2.1)</strong>
          <span className="why">
            Not implemented outside simulation. It has run only in the frozen simulator; its results
            are on the Results page, labelled Simulation. No live picker state exists to show.
          </span>
        </li>
      </ul>
      <h3>
        In the testbed now <Tag kind="live" />
      </h3>
      <KeyValueList
        items={[
          {
            label: "Picker pod",
            value: live
              ? pickers.length
                ? pickers.map((p) => `${p.name} ${podReady(p) ? "Ready" : "not Ready"}`).join(", ")
                : "not deployed"
              : null,
            reason: testbed.isError ? "the testbed could not be read" : "checking",
          },
          {
            label: "In the traffic path",
            value: routing
              ? routing.passed === true
                ? "no — " + routing.detail
                : routing.passed === false
                  ? "an arm is applied — " + routing.detail
                  : routing.detail
              : null,
            reason: "checking",
          },
        ]}
      />
    </Panel>
  );
}

function RoutingProof() {
  const proof = useFixture("routing-proof");
  const data = proof.data?.fixture;
  return (
    <Panel id="proof" title="Recorded routing check of the stub" tag={<Tag kind="recorded" />}>
      {!data ? (
        proof.isError ? (
          <ErrorView title="The routing check" error={proof.error} />
        ) : (
          <LoadingView label="the routing check" />
        )
      ) : (
        <>
          <p className="muted">
            {data.note}. Machine: {data.machine}.
          </p>
          {data.tests.map((t) => (
            <section key={t.run_id} aria-labelledby={`t-${t.test}`} className="stack">
              <h3 id={`t-${t.test}`}>{t.title}</h3>
              <p className="small">
                Run <code>{t.run_id}</code>, {formatDate(t.date)}: {formatInt(t.passed)} of{" "}
                {formatInt(t.checks.length)} checks passed
                {t.loadgen
                  ? `; ${formatInt(t.loadgen.sent)} requests at ${formatInt(t.loadgen.rate_per_s)} requests/s, seed ${t.loadgen.seed}`
                  : ""}
                {t.dispatch
                  ? `; ${formatInt(t.dispatch.matched)} of the first ${formatInt(t.dispatch.evaluated)} requests evaluated reached the pod the picker chose`
                  : ""}
                .
              </p>
              <DataTable
                caption={`${t.title}: checks of run ${t.run_id}`}
                columns={CHECK_COLUMNS}
                rows={t.checks}
                rowId={(c) => c.name}
                empty={{ sentence: "No checks recorded." }}
              />
              {t.notes.length ? (
                <ul className="small muted">
                  {t.notes.map((n) => (
                    <li key={n}>{n}</li>
                  ))}
                </ul>
              ) : null}
            </section>
          ))}
          <p className="small faint">
            From <code>console/demo-data/v1/routing-proof.json</code>, extracted from the
            integration-test reports.
          </p>
        </>
      )}
    </Panel>
  );
}

export function PickerScreen() {
  return (
    <div className="page">
      <div className="page-head">
        <h1>Picker</h1>
        <p className="lead">
          The picker chooses a pod for each request behind Envoy Gateway. This page says what is
          implemented today and shows only recorded evidence of it.
        </p>
      </div>
      <div className="grid-2">
        <Today />
        <section className="panel" aria-labelledby="picker-later">
          <div className="panel-head">
            <h2 id="picker-later">The GrayBench picker's live state</h2>
            <Tag kind="later" />
          </div>
          <div className="later">
            <p>
              Per pod and request class, what the picker believes — healthy, suspected or excluded —
              with the evidence behind it, and every exclusion and recovery with its reason.
            </p>
            <h3>What has to exist first</h3>
            <ul>
              <li>
                The algorithm implemented for the testbed and matched against its simulator
                reference.
              </li>
              <li>
                The picker integrated behind both gateways and tested on the measurement machine.
              </li>
            </ul>
          </div>
        </section>
      </div>
      <RoutingProof />
    </div>
  );
}
