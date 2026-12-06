// A CLI line with a copy button (operational commands appear only as copyable lines; ui-context §2.7).
import { CopyIcon } from "@primer/octicons-react";
import { useState } from "react";

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

export function CopyCommand({ command, label }: { command: string; label?: string }) {
  const [status, setStatus] = useState("");
  return (
    <span className="copy-cmd">
      <code>{command}</code>
      <button
        type="button"
        className="btn btn-quiet icon-btn"
        aria-label={`Copy ${label ?? "command"}: ${command}`}
        onClick={() => {
          void copyText(command).then((ok) => setStatus(ok ? "Copied" : "Copy failed"));
        }}
      >
        <CopyIcon size={16} aria-hidden="true" />
      </button>
      <span role="status" aria-live="polite" className="small muted">
        {status}
      </span>
    </span>
  );
}
