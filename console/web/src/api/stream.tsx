// SSE /v1/stream/run: one shared EventSource for the whole app.
// - resume: the browser's own reconnect sends Last-Event-ID; after a client-initiated reconnect
//   (backoff) the last id goes in ?last_event_id= (the API accepts both; EventSource sets no headers);
// - disconnected: on error the state turns "disconnected", retries back off, the last data is kept;
// - batching: events are queued and committed once per animation frame, so input is never blocked.
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { SSE } from "../lib/constants";

/** Payload shapes of the stream (console/api/models.py RunStateEvent, FaultEvent, HeartbeatEvent;
 *  the OpenAPI document describes the stream as text/event-stream, so they are declared here). */
interface RunStatePayload {
  run_id: string;
  status: string;
  note?: string | null;
}
interface FaultPayload {
  run_id: string;
  fault: string | null;
  phase: string | null;
}
interface HeartbeatPayload {
  buffer_newest_id: number | null;
}

export type StreamEventType = "run_state" | "fault" | "heartbeat";

export interface StreamEvent {
  seq: number;
  id: number | null;
  type: StreamEventType;
  /** Browser wall clock at receipt (ms); labelled "received" in the UI. */
  receivedAt: number;
  data: unknown;
  summary: string;
}

export type StreamStatus = "connecting" | "open" | "disconnected";

export interface StreamState {
  status: StreamStatus;
  events: readonly StreamEvent[];
  lastEventAt: number | null;
  lastId: number | null;
  retryInMs: number | null;
  attempts: number;
  dropped: number;
}

export interface EventSourceLike {
  readonly readyState: number;
  onopen: ((this: EventSourceLike, ev: Event) => unknown) | null;
  onerror: ((this: EventSourceLike, ev: Event) => unknown) | null;
  addEventListener(type: string, listener: (event: MessageEvent<string>) => void): void;
  close(): void;
}

export type SourceFactory = (url: string) => EventSourceLike;

const CLOSED = 2;
const TYPES: readonly StreamEventType[] = ["run_state", "fault", "heartbeat"];

export const STREAM_URL = "/v1/stream/run";

const initial: StreamState = {
  status: "connecting",
  events: [],
  lastEventAt: null,
  lastId: null,
  retryInMs: null,
  attempts: 0,
  dropped: 0,
};

function summarize(type: StreamEventType, data: unknown): string {
  if (!data || typeof data !== "object") return type;
  if (type === "run_state") {
    const d = data as Partial<RunStatePayload>;
    return [d.run_id, d.status, d.note].filter(Boolean).join(" · ");
  }
  if (type === "fault") {
    const d = data as Partial<FaultPayload>;
    return [d.run_id, d.fault, d.phase].filter(Boolean).join(" · ");
  }
  const d = data as Partial<HeartbeatPayload>;
  return d.buffer_newest_id != null
    ? `buffer up to id ${d.buffer_newest_id}`
    : "no events buffered";
}

function parseData(text: string): unknown {
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

const StreamContext = createContext<StreamState>(initial);

const defaultFactory: SourceFactory = (url) => new EventSource(url) as unknown as EventSourceLike;

export function RunStreamProvider({
  children,
  createSource = defaultFactory,
  enabled = true,
}: {
  children: ReactNode;
  createSource?: SourceFactory;
  enabled?: boolean;
}) {
  const [state, setState] = useState<StreamState>(initial);
  const queue = useRef<StreamEvent[]>([]);
  const frame = useRef<number | null>(null);
  const seq = useRef(0);
  const lastId = useRef<number | null>(null);

  const flush = useCallback(() => {
    frame.current = null;
    const batch = queue.current;
    queue.current = [];
    if (batch.length === 0) return;
    setState((prev) => {
      const merged = [...prev.events, ...batch];
      const overflow = Math.max(0, merged.length - SSE.maxEvents);
      const newest = batch[batch.length - 1];
      return {
        ...prev,
        status: "open",
        events: overflow ? merged.slice(overflow) : merged,
        dropped: prev.dropped + overflow,
        lastEventAt: newest ? newest.receivedAt : prev.lastEventAt,
        lastId: lastId.current,
        retryInMs: null,
      };
    });
  }, []);

  useEffect(() => {
    if (!enabled) return undefined;
    let source: EventSourceLike | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let backoff: number = SSE.backoffStartMs;
    let stopped = false;

    const connect = (resume: boolean) => {
      const url =
        resume && lastId.current !== null
          ? `${STREAM_URL}?last_event_id=${lastId.current}`
          : STREAM_URL;
      const es = createSource(url);
      source = es;
      setState((prev) => ({ ...prev, attempts: prev.attempts + 1 }));
      es.onopen = () => {
        backoff = SSE.backoffStartMs;
        setState((prev) => ({ ...prev, status: "open", retryInMs: null }));
      };
      es.onerror = () => {
        if (stopped) return;
        if (es.readyState === CLOSED) {
          es.close();
          const wait = backoff;
          backoff = Math.min(backoff * SSE.backoffFactor, SSE.backoffMaxMs);
          setState((prev) => ({ ...prev, status: "disconnected", retryInMs: wait }));
          timer = setTimeout(() => connect(true), wait);
        } else {
          // The browser is reconnecting by itself (it sends Last-Event-ID).
          setState((prev) => ({ ...prev, status: "disconnected", retryInMs: null }));
        }
      };
      for (const type of TYPES) {
        es.addEventListener(type, (message: MessageEvent<string>) => {
          const id = message.lastEventId ? Number(message.lastEventId) : null;
          if (id !== null && Number.isFinite(id)) lastId.current = id;
          const data = parseData(message.data);
          seq.current += 1;
          queue.current.push({
            seq: seq.current,
            id: id !== null && Number.isFinite(id) ? id : null,
            type,
            receivedAt: Date.now(),
            data,
            summary: summarize(type, data),
          });
          if (frame.current === null) frame.current = requestAnimationFrame(flush);
        });
      }
    };

    connect(false);
    return () => {
      stopped = true;
      if (timer !== null) clearTimeout(timer);
      if (frame.current !== null) cancelAnimationFrame(frame.current);
      source?.close();
    };
  }, [createSource, enabled, flush]);

  const value = useMemo(() => state, [state]);
  return <StreamContext.Provider value={value}>{children}</StreamContext.Provider>;
}

export function useRunStream(): StreamState {
  return useContext(StreamContext);
}
