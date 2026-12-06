// Event console drawer (240 px): SSE events, append-only; pause ("Paused — n new"), filter by text
// and type, clear view (hides earlier events from view; nothing is deleted). No auto-scroll while
// the user has scrolled up. role="log"; only run_state changes are announced (politely).
import { PauseIcon, PlayIcon } from "@primer/octicons-react";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useNow } from "../lib/useNow";
import { useRunStream, type StreamEvent, type StreamEventType } from "../api/stream";
import { DisconnectedBanner } from "./StateView";

const TYPES: readonly StreamEventType[] = ["run_state", "fault", "heartbeat"];
const STICK_PX = 4;

function clock(ms: number): string {
  return new Date(ms).toISOString().slice(11, 19);
}

export function EventConsole() {
  const stream = useRunStream();
  const [paused, setPaused] = useState(false);
  const [frozen, setFrozen] = useState<readonly StreamEvent[]>([]);
  const [text, setText] = useState("");
  const [types, setTypes] = useState<Record<StreamEventType, boolean>>({
    run_state: true,
    fault: true,
    heartbeat: false,
  });
  const [clearedAt, setClearedAt] = useState(0);
  const listRef = useRef<HTMLOListElement>(null);
  const stick = useRef(true);
  const now = useNow(1000);

  const source = paused ? frozen : stream.events;
  const shown = useMemo(
    () =>
      source.filter(
        (e) =>
          e.seq > clearedAt &&
          types[e.type] &&
          (!text || `${e.type} ${e.summary}`.toLowerCase().includes(text.toLowerCase())),
      ),
    [source, clearedAt, types, text],
  );
  const newWhilePaused = paused ? stream.events.length - frozen.length : 0;

  // Only run_state changes are announced (politely); other events are not read out.
  const lastRunState = [...stream.events].reverse().find((e) => e.type === "run_state");
  const announce = lastRunState ? `Run state: ${lastRunState.summary}` : "";

  useLayoutEffect(() => {
    const list = listRef.current;
    if (list && stick.current) list.scrollTop = list.scrollHeight;
  }, [shown]);

  const lastAge =
    stream.lastEventAt === null ? null : Math.floor((now - stream.lastEventAt) / 1000);

  return (
    <section className="console" aria-label="Event console">
      {stream.status === "disconnected" ? (
        <DisconnectedBanner retryInMs={stream.retryInMs} lastEventAge={lastAge} />
      ) : null}
      <div className="console-tools">
        <strong>Event console</strong>
        <span className="muted">SSE /v1/stream/run · {stream.status}</span>
        <button
          type="button"
          className="btn"
          aria-pressed={paused}
          onClick={() => {
            if (!paused) setFrozen(stream.events);
            setPaused(!paused);
          }}
        >
          {paused ? (
            <PlayIcon size={16} aria-hidden="true" />
          ) : (
            <PauseIcon size={16} aria-hidden="true" />
          )}
          {paused ? `Paused — ${newWhilePaused} new` : "Pause"}
        </button>
        {TYPES.map((t) => (
          <label key={t} className="small">
            <input
              type="checkbox"
              checked={types[t]}
              onChange={(e) => setTypes({ ...types, [t]: e.target.checked })}
            />{" "}
            {t}
          </label>
        ))}
        <input
          aria-label="Filter events"
          placeholder="/ filter"
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="small"
        />
        <button
          type="button"
          className="btn"
          onClick={() => setClearedAt(stream.events[stream.events.length - 1]?.seq ?? 0)}
        >
          Clear view
        </button>
        {stream.dropped ? (
          <span className="small faint">{`showing the newest events; ${stream.dropped} older not kept in this view`}</span>
        ) : null}
      </div>
      {/* The log scrolls, so it must be focusable for keyboard scrolling (axe scrollable-region-focusable). */}
      <ol
        ref={listRef}
        className="console-log"
        role="log"
        aria-live="off"
        aria-label="Run stream events"
        // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        onScroll={(e) => {
          const el = e.currentTarget;
          stick.current = el.scrollTop + el.clientHeight >= el.scrollHeight - STICK_PX;
        }}
      >
        {shown.length === 0 ? (
          <li className="muted">
            No events shown — the stream sends run_state on change, fault during runs, and a
            heartbeat every 2 s.
          </li>
        ) : (
          shown.map((e) => (
            <li key={e.seq}>
              <span title="received (browser clock)">{clock(e.receivedAt)}</span>
              <span>{e.id === null ? "—" : `#${e.id}`}</span>
              <span>{e.type}</span>
              <span>{e.summary}</span>
            </li>
          ))
        )}
      </ol>
      <span className="visually-hidden" role="status" aria-live="polite">
        {announce}
      </span>
    </section>
  );
}
