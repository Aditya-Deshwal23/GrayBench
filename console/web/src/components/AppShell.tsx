// AppShell (design language §5): top bar, left rail, tab strip, main, inspector, event console.
// Landmarks banner / navigation / main / complementary; a skip link; the global keyboard map.
import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import { useEffect, useRef } from "react";
import { useRunStream } from "../api/stream";
import { SECTIONS, sectionForPath } from "../app/sections";
import { useShell } from "../app/shell-state";
import { CHORD_MS } from "../lib/constants";
import { useNow } from "../lib/useNow";
import { SECTION_KEYS, isTypingTarget } from "../lib/keyboard";
import { CommandPalette } from "./CommandPalette";
import { EventConsole } from "./EventConsole";
import { InspectorDrawer, useInspector } from "./Inspector";
import { LeftRail } from "./LeftRail";
import { ShortcutSheet } from "./ShortcutSheet";
import { DisconnectedBanner } from "./StateView";
import { TabStrip } from "./TabStrip";
import { TopBar } from "./TopBar";

export function AppShell() {
  const shell = useShell();
  const inspector = useInspector();
  const navigate = useNavigate();
  const stream = useRunStream();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const chord = useRef<number>(0);
  const now = useNow(1000);
  const { touchTab, tabs, consoleOpen, setConsoleOpen, setPaletteOpen, setHelpOpen } = shell;

  useEffect(() => {
    const section = sectionForPath(pathname);
    if (section) touchTab(section.path, section.label);
  }, [pathname, touchTab]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
        return;
      }
      if (event.metaKey || event.ctrlKey || event.altKey || isTypingTarget(event.target)) return;
      if (document.querySelector("[role=dialog]")) return; // overlays own their keys (Esc closes)
      const now = Date.now();
      if (chord.current && now - chord.current < CHORD_MS) {
        chord.current = 0;
        const target = SECTION_KEYS[event.key];
        if (target) {
          event.preventDefault();
          void navigate({ to: target });
        }
        return;
      }
      switch (event.key) {
        case "g":
          chord.current = now;
          return;
        case "?":
          event.preventDefault();
          setHelpOpen(true);
          return;
        case "/": {
          const filter = document.querySelector<HTMLInputElement>("main [data-table-filter]");
          if (filter) {
            event.preventDefault();
            filter.focus();
          }
          return;
        }
        case ".":
          event.preventDefault();
          inspector.toggle();
          return;
        case "`":
          event.preventDefault();
          setConsoleOpen(!consoleOpen);
          return;
        case "[":
        case "]": {
          const index = tabs.findIndex((t) => t.path === pathname);
          const step = event.key === "[" ? -1 : 1;
          const next = tabs[(index + step + tabs.length) % tabs.length];
          if (next && tabs.length > 1) {
            event.preventDefault();
            void navigate({ to: next.path });
          }
          return;
        }
        default:
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [
    navigate,
    inspector,
    tabs,
    pathname,
    consoleOpen,
    setConsoleOpen,
    setPaletteOpen,
    setHelpOpen,
  ]);

  const lastAge =
    stream.lastEventAt === null ? null : Math.floor((now - stream.lastEventAt) / 1000);
  const label = sectionForPath(pathname)?.label ?? SECTIONS[0]?.label ?? "Overview";

  return (
    <div className="shell" data-rail={shell.railCollapsed ? "collapsed" : "expanded"}>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <TopBar />
      <LeftRail />
      <div className="banner-slot">
        {stream.status === "disconnected" ? (
          <DisconnectedBanner retryInMs={stream.retryInMs} lastEventAge={lastAge} />
        ) : null}
      </div>
      <main className="main" id="main" aria-label={label} tabIndex={-1}>
        <TabStrip />
        <Outlet />
      </main>
      {consoleOpen ? <EventConsole /> : null}
      <InspectorDrawer />
      <CommandPalette />
      <ShortcutSheet />
    </div>
  );
}
