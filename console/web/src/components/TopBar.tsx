// Top bar: wordmark, breadcrumbs, EG version chip (pin + live controller image), picker mode
// badge (planned until M7.2/M7.4), run-stream freshness, ⌘K, shortcut help, theme toggle.
import { CommandPaletteIcon, MoonIcon, QuestionIcon, SunIcon } from "@primer/octicons-react";
import { Link, useRouterState } from "@tanstack/react-router";
import { useState } from "react";
import { usePickerState, useTestbed } from "../api/queries";
import { useRunStream } from "../api/stream";
import { sectionForPath } from "../app/sections";
import { useShell } from "../app/shell-state";
import { SSE } from "../lib/constants";
import { effectiveTheme, saveTheme, type Theme } from "../lib/theme";
import { Badge } from "./Badge";
import { FreshnessIndicator } from "./FreshnessIndicator";
import { Glyph } from "./Glyph";
import { Tooltip } from "./Tooltip";

function EgChip() {
  const testbed = useTestbed();
  const eg = testbed.data?.eg_version;
  if (!eg) return <span className="chip">EG —</span>;
  const live = eg.live_controller_image;
  const matches = live ? live.endsWith(`:${eg.pinned ?? ""}`) : null;
  const tip = live
    ? `Pinned ${eg.pinned ?? "—"} (deploy/VERSIONS.md); live controller ${live}${matches ? "" : " — differs from the pin"}`
    : `Pinned ${eg.pinned ?? "—"}; live controller unknown: ${eg.live_reason ?? "no reason given"}`;
  return (
    <Tooltip content={tip}>
      <button
        type="button"
        className="chip"
        aria-label={`EG ${eg.pinned ?? "—"} (Envoy Gateway). ${tip}`}
      >
        EG {eg.pinned ?? "—"}
        {matches === false ? <Badge tone="warn" label="differs" /> : null}
      </button>
    </Tooltip>
  );
}

function PickerModeBadge() {
  const picker = usePickerState();
  const building = picker.data?.planned.building_milestone.id;
  const label = picker.data
    ? `Picker: ${picker.data.availability} (${building ?? "—"})`
    : "Picker: —";
  return (
    <Tooltip content="The picker does not exist yet; its mode appears when M7.2 / M7.4 are built (D-045).">
      <button type="button" className="chip" aria-label={label}>
        <Badge tone="planned" label={label} />
      </button>
    </Tooltip>
  );
}

function StreamFreshness() {
  const stream = useRunStream();
  const at = stream.lastEventAt === null ? null : new Date(stream.lastEventAt).toISOString();
  return (
    <span className="chip">
      <span className="small muted">stream {stream.status}</span>
      <FreshnessIndicator at={at} periodMs={SSE.heartbeatMs} label="last run-stream event" />
    </span>
  );
}

export function TopBar() {
  const { setPaletteOpen, setHelpOpen } = useShell();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const section = sectionForPath(pathname);
  const [theme, setTheme] = useState<Theme>(() => effectiveTheme());
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <header className="topbar">
      <Link to="/overview" className="wordmark" aria-label="GrayBench Console — Overview">
        <Glyph />
        <span>GrayBench</span>
      </Link>
      <nav className="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          <li>console</li>
          <li aria-current="page">{section?.label.toLowerCase() ?? pathname}</li>
        </ol>
      </nav>
      <div className="topbar-group">
        <EgChip />
        <PickerModeBadge />
        <StreamFreshness />
        <button type="button" className="btn icon-btn" onClick={() => setPaletteOpen(true)}>
          <CommandPaletteIcon size={16} aria-hidden="true" />
          <span className="visually-hidden">Open command palette</span>
          <kbd>⌘K</kbd>
        </button>
        <button
          type="button"
          className="btn icon-btn"
          aria-label="Keyboard shortcuts (?)"
          onClick={() => setHelpOpen(true)}
        >
          <QuestionIcon size={16} aria-hidden="true" />
        </button>
        <button
          type="button"
          className="btn icon-btn"
          aria-label={`Switch to ${next} theme`}
          data-testid="theme-toggle"
          onClick={() => {
            saveTheme(next);
            setTheme(next);
          }}
        >
          {theme === "dark" ? (
            <SunIcon size={16} aria-hidden="true" />
          ) : (
            <MoonIcon size={16} aria-hidden="true" />
          )}
        </button>
      </div>
    </header>
  );
}
