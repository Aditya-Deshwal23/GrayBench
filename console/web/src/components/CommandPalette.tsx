// Read-only command palette (⌘K / Ctrl+K; Radix dialog): sections, experiments, runs, pods and
// classes from the API; actions only navigate or copy. In-house fuzzy match (src/lib/fuzzy.ts).
import * as Dialog from "@radix-ui/react-dialog";
import { useNavigate } from "@tanstack/react-router";
import { useId, useMemo, useState, type KeyboardEvent } from "react";
import { useExperiments, useOverview, useTestbed } from "../api/queries";
import { SECTIONS } from "../app/sections";
import { useShell } from "../app/shell-state";
import { fuzzyFilter } from "../lib/fuzzy";
import { Badge } from "./Badge";
import { copyText } from "./CopyCommand";

interface Item {
  id: string;
  group: string;
  label: string;
  action: "navigate" | "copy";
  target: string;
  planned?: boolean;
}

/** CLI lines the console may offer (copy only; nothing here runs or changes anything). */
const COMMANDS: readonly string[] = [
  "make console",
  "make console-web",
  "make console-api",
  "make up",
  "make check",
];

export function CommandPalette() {
  const { paletteOpen, setPaletteOpen } = useShell();
  const navigate = useNavigate();
  const experiments = useExperiments();
  const overview = useOverview();
  const testbed = useTestbed();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [status, setStatus] = useState("");
  const listId = useId();

  const items = useMemo<Item[]>(() => {
    const out: Item[] = SECTIONS.map((s) => ({
      id: `section:${s.id}`,
      group: "Section",
      label: s.label,
      action: "navigate",
      target: s.path,
      planned: s.screen !== null,
    }));
    for (const e of experiments.data?.experiments ?? []) {
      out.push({
        id: `exp:${e.id}`,
        group: "Experiment",
        label: e.id,
        action: "navigate",
        target: "/experiments",
      });
    }
    for (const p of experiments.data?.planned ?? []) {
      out.push({
        id: `plan:${p.key}`,
        group: "Experiment",
        label: p.title,
        action: "navigate",
        target: "/experiments",
        planned: true,
      });
    }
    for (const r of overview.data?.latest_runs ?? []) {
      out.push({
        id: `run:${r.run_id}`,
        group: "Run (copy id)",
        label: r.run_id,
        action: "copy",
        target: r.run_id,
      });
    }
    for (const p of testbed.data?.live.pods ?? []) {
      out.push({
        id: `pod:${p.namespace}/${p.name}`,
        group: "Pod (copy name)",
        label: `${p.namespace}/${p.name}`,
        action: "copy",
        target: p.name,
      });
    }
    for (const c of testbed.data?.classes ?? []) {
      out.push({
        id: `class:${c.name}`,
        group: "Class (copy route)",
        label: `${c.name} ${c.method} ${c.path}`,
        action: "copy",
        target: `${c.method} ${c.path}`,
      });
    }
    for (const cmd of COMMANDS) {
      out.push({
        id: `cmd:${cmd}`,
        group: "Command (copy)",
        label: cmd,
        action: "copy",
        target: cmd,
      });
    }
    return out;
  }, [experiments.data, overview.data, testbed.data]);

  const results = useMemo(
    () => fuzzyFilter(items, query, (i) => `${i.group} ${i.label}`),
    [items, query],
  );
  const current = results[Math.min(active, results.length - 1)];

  const run = (item: Item | undefined) => {
    if (!item) return;
    if (item.action === "navigate") {
      void navigate({ to: item.target });
      setPaletteOpen(false);
    } else {
      void copyText(item.target).then((ok) =>
        setStatus(ok ? `Copied: ${item.target}` : "Copy failed"),
      );
    }
  };

  const onKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((a) => Math.min(a + 1, results.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      run(current);
    }
  };

  return (
    <Dialog.Root
      open={paletteOpen}
      onOpenChange={(open) => {
        setPaletteOpen(open);
        if (!open) {
          setQuery("");
          setActive(0);
          setStatus("");
        }
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay overlay" />
        <Dialog.Content className="dialog overlay" aria-describedby={undefined}>
          <Dialog.Title className="visually-hidden">Command palette</Dialog.Title>
          <input
            className="palette-input"
            role="combobox"
            aria-expanded="true"
            aria-controls={listId}
            aria-activedescendant={current ? `${listId}-${current.id}` : undefined}
            aria-label="Search sections, experiments, runs, pods, classes and commands"
            placeholder="Go to or copy…"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActive(0);
            }}
            onKeyDown={onKey}
          />
          <div id={listId} role="listbox" className="palette-list" aria-label="Results">
            {results.map((item, index) => (
              // Options are driven from the input (aria-activedescendant); focus and keys live there.
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/interactive-supports-focus
              <div
                key={item.id}
                id={`${listId}-${item.id}`}
                role="option"
                aria-selected={index === Math.min(active, results.length - 1)}
                onMouseEnter={() => setActive(index)}
                onClick={() => run(item)}
              >
                <span className="small faint" style={{ minWidth: "9em" }}>
                  {item.group}
                </span>
                <span>{item.label}</span>
                {item.planned ? <Badge tone="planned" label="planned" /> : null}
                <span className="small faint" style={{ marginLeft: "auto" }}>
                  {item.action === "navigate" ? "go to" : "copy"}
                </span>
              </div>
            ))}
            {results.length === 0 ? <p className="muted">No match.</p> : null}
          </div>
          <span
            role="status"
            aria-live="polite"
            className="small muted"
            style={{ padding: "0 12px 8px" }}
          >
            {status}
          </span>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
