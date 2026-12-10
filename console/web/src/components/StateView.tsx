// Loading (after 300 ms), empty, unavailable and error states (ui-context §6). Plain words; an error
// shows the API's request id and a retry.
import { useEffect, useState } from "react";
import type { ApiError } from "../api/client";
import { LOADING_DELAY_MS, SKELETON_ROWS } from "../lib/constants";
import { Badge } from "./Badge";
import { CopyCommand } from "./CopyCommand";

/** Skeleton rows, shown only after 300 ms in flight (no layout shift). */
export function LoadingView({ label, rows = SKELETON_ROWS }: { label: string; rows?: number }) {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const id = setTimeout(() => setVisible(true), LOADING_DELAY_MS);
    return () => clearTimeout(id);
  }, []);
  return (
    <div className="state" role="status" aria-busy="true" aria-label={`Loading ${label}`}>
      {Array.from({ length: rows }, (_, i) => (
        <div
          key={i}
          className="skeleton-row"
          style={{ visibility: visible ? "visible" : "hidden" }}
        />
      ))}
    </div>
  );
}

export function EmptyView({
  title,
  sentence,
  command,
}: {
  title: string;
  sentence: string;
  command?: string;
}) {
  return (
    <div className="state" role="status">
      <h3>{title}</h3>
      <p className="muted">{sentence}</p>
      {command ? <CopyCommand command={command} /> : null}
    </div>
  );
}

/** A source exists but cannot be read right now (e.g. the cluster is down): the API's reason. */
export function UnavailableView({
  title,
  reason,
  commands = [],
}: {
  title: string;
  reason: string;
  commands?: readonly string[];
}) {
  return (
    <div className="state" role="status">
      <div className="state-title">
        <Badge tone="warn" label="Unavailable" />
        <h3>{title}</h3>
      </div>
      <p className="muted">{reason}</p>
      {commands.map((c) => (
        <CopyCommand key={c} command={c} />
      ))}
    </div>
  );
}

export function ErrorView({
  title,
  error,
  onRetry,
}: {
  title: string;
  error: Error;
  onRetry?: () => void;
}) {
  const requestId = (error as Partial<ApiError>).requestId ?? null;
  return (
    <div className="state" role="alert">
      <div className="state-title">
        <Badge tone="critical" label="Error" />
        <h3>{title} could not be loaded</h3>
      </div>
      <p className="muted">{error.message}</p>
      {requestId ? (
        <p className="small faint">
          Request id <code>{requestId}</code>
        </p>
      ) : null}
      {onRetry ? (
        <div>
          <button type="button" className="btn" onClick={onRetry}>
            Retry
          </button>
        </div>
      ) : null}
    </div>
  );
}
