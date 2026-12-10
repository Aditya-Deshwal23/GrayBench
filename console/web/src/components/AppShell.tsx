// The Switchyard shell (D-067): top bar, rail, main. Landmarks banner / navigation / main, a skip
// link and the global keys: "g" + letter opens a page, ⌘K / Ctrl+K the palette, "?" the shortcuts.
import { Outlet, useNavigate, useRouterState } from "@tanstack/react-router";
import { useEffect, useRef } from "react";
import { SECTION_KEYS, sectionForPath } from "../app/sections";
import { useShell } from "../app/shell-state";
import { CHORD_MS } from "../lib/constants";
import { isTypingTarget } from "../lib/keyboard";
import { CommandPalette } from "./CommandPalette";
import { LeftRail } from "./LeftRail";
import { ShortcutSheet } from "./ShortcutSheet";
import { TopBar } from "./TopBar";

export function AppShell() {
  const { setPaletteOpen, setHelpOpen } = useShell();
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const chord = useRef<number>(0);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen(true);
        return;
      }
      if (event.metaKey || event.ctrlKey || event.altKey || isTypingTarget(event.target)) return;
      if (document.querySelector("[role=dialog]")) return; // dialogs own their keys (Esc closes)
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
      if (event.key === "g") {
        chord.current = now;
      } else if (event.key === "?") {
        event.preventDefault();
        setHelpOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate, setPaletteOpen, setHelpOpen]);

  const label = sectionForPath(pathname)?.label ?? "Overview";
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <TopBar />
      <LeftRail />
      <main className="main" id="main" aria-label={label} tabIndex={-1}>
        <Outlet />
      </main>
      <CommandPalette />
      <ShortcutSheet />
    </div>
  );
}
