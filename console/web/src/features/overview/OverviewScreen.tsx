// Overview: what this machine can show today, each item labelled with its kind of data, and what is
// not built yet (Coming later). No gates, decision ids or task codes (UI-A2).
import { Link } from "@tanstack/react-router";
import { useDemoRuns, useFixture, usePreflight, useRoot, useTestbed } from "../../api/queries";
import { SECTIONS } from "../../app/sections";
import { Badge, StateIcon } from "../../components/Badge";
import { FreshnessIndicator } from "../../components/FreshnessIndicator";
import { KeyValueList } from "../../components/KeyValueList";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView, UnavailableView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import { DIGITS, POLL_MS } from "../../lib/constants";
import { formatDate, formatDateTime, formatInt, formatNumber } from "../../lib/format";
import { summarize } from "../testbed/live";
import { STATUS, isRunStatus } from "../testbed-run/words";

function RunCard() {
  const preflight = usePreflight();
  const runs = useDemoRuns();
  const last = runs.data?.runs[0];
  const status = last && isRunStatus(last.status) ? STATUS[last.status] : null;
  return (
    <article className="card" aria-labelledby="card-run">
      <div className="card-head">
        <h2 id="card-run">Fresh testbed run</h2>
        <Tag kind="testbed" />
      </div>
      <p className="muted">
        One healthy functional check on this Mac's kind testbed, started by you from Testbed run.
        Development machine — not a measurement.
      </p>
      {preflight.data ? (
        preflight.data.ready ? (
          <Badge tone="ok" label="Ready to start: every preflight check passed" />
        ) : (
          <div className="stack">
            <Badge tone="critical" label="Cannot start now" />
            <span className="small">{preflight.data.refusal}</span>
          </div>
        )
      ) : preflight.isError ? (
        <ErrorView title="The preflight" error={preflight.error} />
      ) : (
        <LoadingView label="the preflight" rows={1} />
      )}
      <div className="small">
        {last && status ? (
          <>
            Last run <code>{last.run_id}</code>: <Badge tone={status.tone} label={status.word} />{" "}
            <span className="faint">started {formatDateTime(last.started_at.value)}</span>
          </>
        ) : runs.data ? (
          <span className="muted">No testbed run from this console yet.</span>
        ) : null}
      </div>
      <Link to="/run" className="btn">
        Open Testbed run
      </Link>
    </article>
  );
}

function RecordedCard() {
  const fixture = useFixture("recorded-run");
  const run = fixture.data?.fixture.run;
  return (
    <article className="card" aria-labelledby="card-recorded">
      <div className="card-head">
        <h2 id="card-recorded">Traffic replay</h2>
        <Tag kind="recorded" />
      </div>
      {run ? (
        <>
          <p className="muted">
            A healthy run recorded on {formatDate(run.date)}, replayed request by request. Not new
            traffic.
          </p>
          <KeyValueList
            items={[
              { label: "Machine", value: run.machine },
              { label: "Run", value: <code>{run.run_id}</code> },
              {
                label: "Load",
                value: `${formatInt(run.sent)} requests at ${formatInt(run.rate_per_s)} requests/s for ${formatInt(run.duration_s)} s`,
              },
              {
                label: "Checks",
                value: `${run.checks_passed.passed} of ${run.checks_passed.of} passed`,
              },
            ]}
          />
        </>
      ) : fixture.isError ? (
        <ErrorView title="The recorded run" error={fixture.error} />
      ) : (
        <LoadingView label="the recorded run" rows={1} />
      )}
      <Link to="/replay" className="btn">
        Open Traffic replay
      </Link>
    </article>
  );
}

function SimulationCard() {
  const fixture = useFixture("simulation");
  const sim = fixture.data?.fixture;
  const subject = sim ? sim.worst_case_regret[sim.subject] : undefined;
  const subjectName = sim?.arms.find((a) => a.id === sim.subject)?.name;
  return (
    <article className="card" aria-labelledby="card-sim">
      <div className="card-head">
        <h2 id="card-sim">Simulation results</h2>
        <Tag kind="simulation" />
      </div>
      {sim && subject ? (
        <>
          <p className="muted">{sim.study}. Frozen simulator — never real traffic.</p>
          <p>
            Worst-case regret of {subjectName ?? sim.subject}:{" "}
            <strong className="num">{formatNumber(subject.value, DIGITS.regret)}</strong> × the best
            policy (95 % interval {formatNumber(subject.lo, DIGITS.regret)} to{" "}
            {formatNumber(subject.hi, DIGITS.regret)}).
          </p>
        </>
      ) : fixture.isError ? (
        <ErrorView title="The simulation results" error={fixture.error} />
      ) : (
        <LoadingView label="the simulation results" rows={1} />
      )}
      <Link to="/results" className="btn">
        Open Results
      </Link>
    </article>
  );
}

function TestbedNow() {
  const testbed = useTestbed();
  const live = testbed.data?.live;
  const s = live ? summarize(live) : null;
  return (
    <Panel
      id="testbed-now"
      title="Testbed now"
      tag={<Tag kind="live" />}
      tools={
        live?.observed_at ? (
          <FreshnessIndicator
            at={live.observed_at.value}
            periodMs={POLL_MS.testbed}
            label="observed"
          />
        ) : null
      }
    >
      {!live ? (
        testbed.isError ? (
          <ErrorView
            title="The testbed"
            error={testbed.error}
            onRetry={() => void testbed.refetch()}
          />
        ) : (
          <LoadingView label="the testbed" />
        )
      ) : !s?.answering ? (
        <UnavailableView
          title={`The cluster ${live.context} is not answering`}
          reason={live.reason ?? "kubectl get gave no answer"}
          commands={["make kind-up"]}
        />
      ) : (
        <KeyValueList
          label="Live observation"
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
            { label: "Routes", value: formatInt(s.routes) },
          ]}
        />
      )}
      <p className="small faint">
        Observed with kubectl get by the console API on this machine.{" "}
        <Link to="/testbed">Testbed</Link> has the full picture.
      </p>
    </Panel>
  );
}

export function OverviewScreen() {
  const root = useRoot();
  const later = SECTIONS.filter((s) => s.group === "later");
  return (
    <div className="page">
      <div className="page-head">
        <h1>Overview</h1>
        <p className="lead">
          What GrayBench can show on this machine today. Every item says what kind of data it is: a
          fresh testbed run you start here, a recorded run, a simulation result, or a live
          observation of the testbed.
        </p>
      </div>
      <div className="cards">
        <RunCard />
        <RecordedCard />
        <SimulationCard />
      </div>
      <div className="grid-2">
        <TestbedNow />
        <Panel id="exists" title="What runs today, and what does not">
          <ul className="checklist" aria-label="What exists">
            <li>
              <StateIcon state="done" word="available" />
              <strong>Testbed</strong>
              <span className="why">
                Configured: two Envoy gateways, five service pods, a database and a dependency stub
                on kind; Envoy's own balancing routes the traffic. Its live state is beside.
              </span>
            </li>
            <li>
              <StateIcon state="unknown" word="stub only" />
              <strong>Picker</strong>
              <span className="why">
                A functional stub that picks a uniformly random Ready pod. The GrayBench algorithm
                (C3-CG2.1) has run only in simulation. <Link to="/picker">Picker</Link>
              </span>
            </li>
            {later.map((s) => (
              <li key={s.id}>
                <StateIcon state="pending" word="coming later" />
                <strong>
                  <Link to={s.path}>{s.label}</Link>
                </strong>
                <span className="why">
                  <Tag kind="later" /> {s.later?.summary}
                </span>
              </li>
            ))}
          </ul>
          {root.data?.head ? (
            <p className="small faint">
              Console built from commit <code>{root.data.head.sha_short}</code> (
              {root.data.head.subject}).
            </p>
          ) : null}
        </Panel>
      </div>
    </div>
  );
}
