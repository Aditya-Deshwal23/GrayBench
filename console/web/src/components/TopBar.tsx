// Top bar: wordmark, where you are, the live testbed state (kubectl get, with its age), the command
// palette, the shortcut sheet and the theme switch (dark first, D-067).
import { CommandPaletteIcon, MoonIcon, QuestionIcon, SunIcon } from "@primer/octicons-react";
import { Link, useRouterState } from "@tanstack/react-router";
import { useState } from "react";
import { useTestbed } from "../api/queries";
import { sectionForPath } from "../app/sections";
import { useShell } from "../app/shell-state";
import { POLL_MS } from "../lib/constants";
import { effectiveTheme, saveTheme, type Theme } from "../lib/theme";
import { FreshnessIndicator } from "./FreshnessIndicator";

function TestbedChip() {
  const testbed = useTestbed();
  const live = testbed.data?.live;
  const answering = live
    ? live.availability === "available" || live.availability === "partial"
    : null;
  const tone = answering === null ? undefined : answering ? "ok" : "warn";
  const word =
    answering === null
      ? "Testbed: checking"
      : answering
        ? `Testbed: ${live?.context ?? "cluster"} answering`
        : "Testbed: not answering";
  return (
    <Link to="/testbed" className="chip hide-narrow" title="Open the Testbed page">
      <span className="dot" data-tone={tone} aria-hidden="true" />
      <span>{word}</span>
      {live?.observed_at ? (
        <FreshnessIndicator
          at={live.observed_at.value}
          periodMs={POLL_MS.testbed}
          label="observed"
        />
      ) : null}
    </Link>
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
      <Link to="/overview" className="wordmark" aria-label="GrayBench console — Overview">
        <span className="wordmark-switch" aria-hidden="true" />
        <span>GrayBench</span>
      </Link>
      <nav className="crumbs" aria-label="Breadcrumb">
        <ol>
          <li>{section?.group === "later" ? "Coming later" : "Console"}</li>
          <li aria-current="page">{section?.label ?? "Overview"}</li>
        </ol>
      </nav>
      <div className="topbar-tools">
        <TestbedChip />
        <button type="button" className="btn btn-quiet" onClick={() => setPaletteOpen(true)}>
          <CommandPaletteIcon size={16} aria-hidden="true" />
          <span className="visually-hidden">Find a page</span>
          <kbd className="hide-narrow">⌘K</kbd>
        </button>
        <button
          type="button"
          className="btn btn-quiet icon-btn"
          aria-label="Keyboard shortcuts (?)"
          onClick={() => setHelpOpen(true)}
        >
          <QuestionIcon size={16} aria-hidden="true" />
        </button>
        <button
          type="button"
          className="btn"
          data-testid="theme-toggle"
          aria-label={`Switch to the ${next} theme`}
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
          <span className="hide-narrow">{next === "light" ? "Light theme" : "Dark theme"}</span>
        </button>
      </div>
    </header>
  );
}
