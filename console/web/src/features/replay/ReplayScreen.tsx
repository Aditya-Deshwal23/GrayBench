// Traffic replay of the recorded run (Switchyard, D-067; docs/design/EXPLORATIONS.md). Labelled
// "Recorded run" with its date, machine and run id; it is a replay of a run recorded earlier, never
// new traffic. Nothing moves until the user presses Play; there is no autoplay and no entrance
// motion. Keys: Space play/pause, ← → one second (Shift ten), Home/End, [ ] speed, J/K requests.
import { useEffect, useMemo, useRef, useState } from "react";
import { useFixture } from "../../api/queries";
import { DataTable, type ColumnSpec } from "../../components/DataTable";
import { Panel } from "../../components/Panel";
import { ErrorView, LoadingView } from "../../components/StateView";
import { Tag } from "../../components/Tag";
import type { RecordedRun } from "../../lib/fixtures";
import { formatDate, formatInt, formatMs, shortHash } from "../../lib/format";
import { isTypingTarget } from "../../lib/keyboard";
import { CLOCK_PAD, MS_PER_S, PERCENT, S_PER_MIN, TENTHS_PER_S } from "../../lib/constants";
import {
  DEFAULT_SPEED_INDEX,
  MAX_FRAME_S,
  RECENT_COUNT,
  SHIFT_STEP_S,
  SPEEDS,
  STEP_S,
  clamp,
  defaultSelection,
  indexRun,
  inFlight,
  openingTime,
  second,
  type ReplayIndex,
} from "../../lib/replay";
import { LoadTable } from "./LoadTable";
import { RequestDetail } from "./RequestDetail";
import { Strips } from "./Strips";
import { Yard } from "./Yard";

export function ReplayScreen() {
  const fixture = useFixture("recorded-run");
  if (fixture.data) {
    return (
      <Replay
        run={fixture.data.fixture}
        sha256={fixture.data.sha256}
        matches={fixture.data.matches_manifest}
      />
    );
  }
  return (
    <div className="page">
      <div className="page-head">
        <h1>Traffic replay</h1>
        <Tag kind="recorded" />
      </div>
      {fixture.isError ? (
        <ErrorView
          title="The recorded run"
          error={fixture.error}
          onRetry={() => void fixture.refetch()}
        />
      ) : (
        <LoadingView label="the recorded run" />
      )}
    </div>
  );
}

function Replay({
  run,
  sha256,
  matches,
}: {
  run: RecordedRun;
  sha256: string;
  matches: boolean | null;
}) {
  const ix = useMemo<ReplayIndex>(() => indexRun(run), [run]);
  const duration = run.run.duration_s;
  const [t, setT] = useState(() => openingTime(ix));
  const [playing, setPlaying] = useState(false);
  const [speedIndex, setSpeedIndex] = useState<number>(DEFAULT_SPEED_INDEX);
  const [selected, setSelected] = useState(() => defaultSelection(ix, openingTime(ix)));
  const speed = SPEEDS[speedIndex] ?? 1;
  const tRef = useRef(t);
  useEffect(() => {
    tRef.current = t;
  }, [t]);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    let last = performance.now();
    const frame = (now: number) => {
      const dt = Math.min(MAX_FRAME_S, (now - last) / MS_PER_S);
      last = now;
      const next = tRef.current + dt * speed;
      if (next >= duration) {
        setT(duration);
        setPlaying(false);
        return;
      }
      setT(next);
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, duration]);

  const seek = (value: number) => setT(clamp(value, 0, duration));
  const toggle = () => {
    if (!playing && tRef.current >= duration) setT(0);
    setPlaying((p) => !p);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || document.querySelector("[role=dialog]")) return;
      const target = e.target as HTMLElement | null;
      const onRange = target instanceof HTMLInputElement && target.type === "range";
      if (isTypingTarget(e.target)) return;
      if (e.key === " " && target?.tagName !== "BUTTON") {
        e.preventDefault();
        toggle();
      } else if (!onRange && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
        e.preventDefault();
        const step = e.shiftKey ? SHIFT_STEP_S : STEP_S;
        seek(tRef.current + (e.key === "ArrowRight" ? step : -step));
      } else if (!onRange && e.key === "Home") {
        e.preventDefault();
        seek(0);
      } else if (!onRange && e.key === "End") {
        e.preventDefault();
        seek(duration);
      } else if (e.key === "]" || e.key === "[") {
        setSpeedIndex((i) => clamp(i + (e.key === "]" ? 1 : -1), 0, SPEEDS.length - 1));
      } else if (e.key === "j" || e.key === "k") {
        setSelected((s) => clamp(s + (e.key === "j" ? 1 : -1), 0, ix.n - 1));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // toggle and seek only read refs and stable setters
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [duration, ix.n]);

  const k = second(ix, t);
  const flight = inFlight(ix, t);
  const c = run.requests.columns;
  const perPod = run.pods.map((_, i) => flight.filter((r) => c.pod[r] === i).length);
  const perGateway = run.gateways.map((_, i) => flight.filter((r) => c.gateway[r] === i).length);
  const [w0, w1] = run.run.measured_window_s;
  const tenths = Math.floor((t % 1) * TENTHS_PER_S);

  return (
    <div className="page">
      <div className="page-head">
        <h1>Traffic replay</h1>
        <Tag kind="recorded" />
        <p className="lead">
          A replay of a run recorded on {formatDate(run.run.date)} — not new traffic. Nothing moves
          until you press Play. For a fresh run on this machine, use Testbed run.
        </p>
        <dl className="facts">
          <div>
            <dt>Recorded</dt>
            <dd>{formatDate(run.run.date)}</dd>
          </div>
          <div>
            <dt>Machine</dt>
            <dd>{run.run.machine}</dd>
          </div>
          <div>
            <dt>Run</dt>
            <dd>
              <code>{run.run.run_id}</code>
            </dd>
          </div>
          <div>
            <dt>Load</dt>
            <dd>
              {formatInt(run.run.rate_per_s)} requests/s for {formatInt(duration)} s, first{" "}
              {formatInt(run.run.warmup_s)} s warm-up
            </dd>
          </div>
          <div>
            <dt>Routing</dt>
            <dd>{run.run.routing}</dd>
          </div>
          <div>
            <dt>Checks passed</dt>
            <dd>
              {run.run.checks_passed.passed} of {run.run.checks_passed.of}
            </dd>
          </div>
          <div>
            <dt>Seed</dt>
            <dd>
              <code>{run.run.seed}</code>
            </dd>
          </div>
        </dl>
        <p className="small faint">
          Why this run: {run.run.selection.words} Fixture SHA-256 {shortHash(sha256)}
          {matches === true
            ? ", equal to its manifest"
            : matches === false
              ? ", DIFFERS from its manifest"
              : ""}
          .
        </p>
      </div>

      <div className="replay">
        <div className="replay-main">
          <Panel
            id="yard"
            title="Where each request went"
            tools={
              <span className="source">
                {formatInt(run.run.sent)} requests, requests.jsonl.gz (load generator)
              </span>
            }
          >
            <Yard
              ix={ix}
              t={t}
              selected={selected}
              onSelect={setSelected}
              perPod={perPod}
              perGateway={perGateway}
              second={k}
            />
            <p className="caption">
              A dot is one request between being sent and being answered; its place along the track
              is the share of its own recorded latency that has passed, not a network position. The
              ticks at each pod are requests that pod answered in the last second. Click a dot to
              inspect it.
            </p>
          </Panel>

          <div className="transport" role="group" aria-label="Replay controls">
            <button type="button" className="btn play" aria-pressed={playing} onClick={toggle}>
              {playing ? "Pause" : "Play"}
            </button>
            <div className="clock num" aria-hidden="true">
              {formatClockTenths(t, tenths)} <span>/ {formatClockTenths(duration, 0)}</span>
            </div>
            <div className="scrub">
              <div
                className="band"
                style={{ left: "0%", width: `${(run.run.warmup_s / duration) * PERCENT}%` }}
              />
              <span className="band-label" aria-hidden="true">
                warm-up
              </span>
              <input
                type="range"
                min={0}
                max={duration}
                step={MAX_FRAME_S}
                value={t}
                aria-label="Replay position in seconds"
                aria-valuetext={`${t.toFixed(1)} seconds of ${duration}`}
                onChange={(e) => seek(Number(e.target.value))}
              />
            </div>
            <div className="segmented" role="group" aria-label="Replay speed">
              {SPEEDS.map((s, i) => (
                <button
                  key={s}
                  type="button"
                  aria-pressed={i === speedIndex}
                  onClick={() => setSpeedIndex(i)}
                >
                  {s}×
                </button>
              ))}
            </div>
          </div>
          <p className="visually-hidden" aria-live="polite">
            {playing ? "Replay playing" : `Replay paused at ${t.toFixed(1)} seconds`}
          </p>

          <div className="lower">
            <Panel
              id="latency"
              title="Latency per class against its target"
              tools={<span className="source">p99 and p50 per second, ms</span>}
            >
              <Strips run={run} t={t} second={k} onSeek={seek} />
              <p className="caption">
                Solid line p99, faint line p50, dashed line the class target, per second of send
                time; nearest rank over answered requests. The shaded start is the warm-up; the
                measured window is [{formatInt(w0)}, {formatInt(w1)}) s. Click a chart to move the
                replay there.
              </p>
            </Panel>
            <Panel
              id="load"
              title="Load per pod in this second"
              tools={<span className="source">pod CPU, 1 s samples</span>}
              flush
            >
              <LoadTable run={run} second={k} perPod={perPod} perGateway={perGateway} />
            </Panel>
          </div>

          <Panel id="per-second" title="Every second as a table" flush>
            <PerSecondTable run={run} />
          </Panel>
        </div>

        <RequestDetail
          ix={ix}
          t={t}
          selected={selected}
          onSelect={setSelected}
          count={RECENT_COUNT}
        />
      </div>
    </div>
  );
}

function formatClockTenths(seconds: number, tenths: number): string {
  const whole = Math.floor(seconds);
  const minutes = Math.floor(whole / S_PER_MIN);
  const rest = String(whole % S_PER_MIN).padStart(CLOCK_PAD, "0");
  return `${minutes}:${rest}.${tenths}`;
}

interface SecondRow {
  k: number;
  values: Record<string, number | null>;
}

function PerSecondTable({ run }: { run: RecordedRun }) {
  const ps = run.per_second.classes;
  const rows = useMemo<SecondRow[]>(
    () =>
      Array.from({ length: run.run.duration_s }, (_, k) => {
        const values: Record<string, number | null> = {};
        for (const cls of run.classes) {
          values[`${cls.name}:n`] = ps.n[cls.name]?.[k] ?? null;
          values[`${cls.name}:p50`] = ps.p50_ms[cls.name]?.[k] ?? null;
          values[`${cls.name}:p99`] = ps.p99_ms[cls.name]?.[k] ?? null;
        }
        return { k, values };
      }),
    [run, ps],
  );
  const columns = useMemo<ColumnSpec<SecondRow>[]>(
    () => [
      { id: "second", header: "Second", unit: "s", numeric: true, value: (r) => r.k },
      ...run.classes.flatMap((cls) => [
        {
          id: `${cls.name}:n`,
          header: `${cls.name} requests`,
          numeric: true,
          value: (r: SecondRow) => r.values[`${cls.name}:n`] ?? null,
        },
        {
          id: `${cls.name}:p50`,
          header: `${cls.name} p50`,
          unit: "ms",
          numeric: true,
          value: (r: SecondRow) => r.values[`${cls.name}:p50`] ?? null,
          render: (r: SecondRow) => formatMs(r.values[`${cls.name}:p50`]),
          reason: (r: SecondRow) =>
            r.values[`${cls.name}:p50`] === null ? "no answered request in this second" : null,
        },
        {
          id: `${cls.name}:p99`,
          header: `${cls.name} p99`,
          unit: "ms",
          numeric: true,
          value: (r: SecondRow) => r.values[`${cls.name}:p99`] ?? null,
          render: (r: SecondRow) => formatMs(r.values[`${cls.name}:p99`]),
          reason: (r: SecondRow) =>
            r.values[`${cls.name}:p99`] === null ? "no answered request in this second" : null,
        },
      ]),
    ],
    [run],
  );
  return (
    <DataTable
      caption={`Per-second requests, p50 and p99 by class of the recorded run ${run.run.run_id} (second k = [k, k+1) s of send time)`}
      columns={columns}
      rows={rows}
      rowId={(r) => String(r.k)}
      empty={{ sentence: "The recorded run has no per-second values." }}
    />
  );
}
