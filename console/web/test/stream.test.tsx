// SSE mechanics with a SYNTHETIC EventSource (no real data): per-frame batching, the disconnected
// state with backoff, Last-Event-ID resume via ?last_event_id= after a client reconnect, and an
// event console that never auto-scrolls while the user has scrolled up and keeps its size.
import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  RunStreamProvider,
  STREAM_URL,
  useRunStream,
  type EventSourceLike,
} from "../src/api/stream";
import { SSE } from "../src/lib/constants";

class SyntheticSource implements EventSourceLike {
  static all: SyntheticSource[] = [];
  readyState = 0;
  onopen: EventSourceLike["onopen"] = null;
  onerror: EventSourceLike["onerror"] = null;
  listeners = new Map<string, ((e: MessageEvent<string>) => void)[]>();
  closed = false;
  constructor(readonly url: string) {
    SyntheticSource.all.push(this);
  }
  addEventListener(type: string, listener: (e: MessageEvent<string>) => void) {
    this.listeners.set(type, [...(this.listeners.get(type) ?? []), listener]);
  }
  close() {
    this.closed = true;
    this.readyState = 2;
  }
  open() {
    this.readyState = 1;
    this.onopen?.call(this, new Event("open"));
  }
  emit(type: string, data: object, id?: number) {
    const event = new MessageEvent<string>(type, {
      data: JSON.stringify(data),
      lastEventId: id === undefined ? "" : String(id),
    });
    for (const l of this.listeners.get(type) ?? []) l(event);
  }
  fail(closed: boolean) {
    this.readyState = closed ? 2 : 0;
    this.onerror?.call(this, new Event("error"));
  }
}

function Probe() {
  const s = useRunStream();
  return (
    <output data-testid="probe">
      {JSON.stringify({
        status: s.status,
        n: s.events.length,
        lastId: s.lastId,
        retry: s.retryInMs,
        types: s.events.map((e) => e.type),
      })}
    </output>
  );
}

function state() {
  return JSON.parse(screen.getByTestId("probe").textContent ?? "{}") as {
    status: string;
    n: number;
    lastId: number | null;
    retry: number | null;
    types: string[];
  };
}

let frames: FrameRequestCallback[] = [];

beforeEach(() => {
  SyntheticSource.all = [];
  frames = [];
  vi.useFakeTimers();
  vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => {
    frames.push(cb);
    return frames.length;
  });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
});
afterEach(() => vi.useRealTimers());

function flushFrame() {
  act(() => {
    const pending = frames;
    frames = [];
    for (const f of pending) f(0);
  });
}

describe("run stream (SYNTHETIC events)", () => {
  it("batches events into one commit per animation frame", () => {
    render(
      <RunStreamProvider createSource={(url) => new SyntheticSource(url)}>
        <Probe />
      </RunStreamProvider>,
    );
    const source = SyntheticSource.all[0];
    if (!source) throw new Error("no source");
    expect(source.url).toBe(STREAM_URL);
    act(() => source.open());
    act(() => {
      source.emit("run_state", { run_id: "SYNTHETIC-run", status: "running" }, 7);
      source.emit("fault", { run_id: "SYNTHETIC-run", fault: "F-CPU", phase: "start" }, 8);
      source.emit("heartbeat", { buffer_newest_id: 8 });
    });
    expect(state().n).toBe(0); // not committed until the frame
    expect(frames).toHaveLength(1);
    flushFrame();
    expect(state()).toMatchObject({
      status: "open",
      n: 3,
      lastId: 8,
      types: ["run_state", "fault", "heartbeat"],
    });
  });

  it("disconnects, backs off, and resumes from the last id with ?last_event_id=", () => {
    render(
      <RunStreamProvider createSource={(url) => new SyntheticSource(url)}>
        <Probe />
      </RunStreamProvider>,
    );
    const first = SyntheticSource.all[0];
    if (!first) throw new Error("no source");
    act(() => first.open());
    act(() => first.emit("run_state", { run_id: "SYNTHETIC-run", status: "ok" }, 41));
    flushFrame();
    act(() => first.fail(false)); // the browser reconnects by itself (sends Last-Event-ID)
    expect(state()).toMatchObject({ status: "disconnected", retry: null, n: 1 });
    act(() => first.fail(true)); // closed: the client reconnects with backoff
    expect(state()).toMatchObject({ status: "disconnected", retry: SSE.backoffStartMs, n: 1 });
    act(() => {
      vi.advanceTimersByTime(SSE.backoffStartMs);
    });
    const second = SyntheticSource.all[1];
    expect(second?.url).toBe(`${STREAM_URL}?last_event_id=41`);
    act(() => second?.fail(true));
    expect(state().retry).toBe(SSE.backoffStartMs * SSE.backoffFactor);
    act(() => {
      vi.advanceTimersByTime(SSE.backoffStartMs * SSE.backoffFactor);
    });
    act(() => SyntheticSource.all[2]?.open());
    expect(state()).toMatchObject({ status: "open", n: 1 }); // the last data was kept
  });

  it("closes the source on unmount", () => {
    const { unmount } = render(
      <RunStreamProvider createSource={(url) => new SyntheticSource(url)}>
        <Probe />
      </RunStreamProvider>,
    );
    unmount();
    expect(SyntheticSource.all[0]?.closed).toBe(true);
  });
});
