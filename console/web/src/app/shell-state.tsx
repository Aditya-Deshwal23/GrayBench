// Shell state: rail collapse, drawers, dialogs and the open tabs (≤ 8; a 9th replaces the least
// recently used tab, announced politely).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { TABS_MAX } from "../lib/constants";

export interface TabItem {
  path: string;
  label: string;
  usedAt: number;
}

interface ShellState {
  railCollapsed: boolean;
  setRailCollapsed: (v: boolean) => void;
  consoleOpen: boolean;
  setConsoleOpen: (v: boolean) => void;
  paletteOpen: boolean;
  setPaletteOpen: (v: boolean) => void;
  helpOpen: boolean;
  setHelpOpen: (v: boolean) => void;
  tabs: readonly TabItem[];
  touchTab: (path: string, label: string) => void;
  closeTab: (path: string) => void;
  moveTab: (path: string, delta: number) => void;
  announcement: string;
}

const Ctx = createContext<ShellState | null>(null);

export function ShellProvider({ children }: { children: ReactNode }) {
  const [railCollapsed, setRailCollapsed] = useState(false);
  const [consoleOpen, setConsoleOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [tabs, setTabs] = useState<TabItem[]>([]);
  const [announcement, setAnnouncement] = useState("");

  const touchTab = useCallback((path: string, label: string) => {
    setTabs((prev) => {
      const now = Date.now();
      if (prev.some((t) => t.path === path)) {
        return prev.map((t) => (t.path === path ? { ...t, usedAt: now } : t));
      }
      if (prev.length < TABS_MAX) return [...prev, { path, label, usedAt: now }];
      const lru = prev.reduce((a, b) => (b.usedAt < a.usedAt ? b : a));
      setAnnouncement(`Tab limit reached: ${lru.label} was replaced by ${label}.`);
      return prev.map((t) => (t === lru ? { path, label, usedAt: now } : t));
    });
  }, []);

  const closeTab = useCallback((path: string) => {
    setTabs((prev) => prev.filter((t) => t.path !== path));
  }, []);

  const moveTab = useCallback((path: string, delta: number) => {
    setTabs((prev) => {
      const from = prev.findIndex((t) => t.path === path);
      const to = from + delta;
      if (from < 0 || to < 0 || to >= prev.length) return prev;
      const next = [...prev];
      const [item] = next.splice(from, 1);
      if (item) next.splice(to, 0, item);
      return next;
    });
  }, []);

  const value = useMemo(
    () => ({
      railCollapsed,
      setRailCollapsed,
      consoleOpen,
      setConsoleOpen,
      paletteOpen,
      setPaletteOpen,
      helpOpen,
      setHelpOpen,
      tabs,
      touchTab,
      closeTab,
      moveTab,
      announcement,
    }),
    [
      railCollapsed,
      consoleOpen,
      paletteOpen,
      helpOpen,
      tabs,
      touchTab,
      closeTab,
      moveTab,
      announcement,
    ],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useShell(): ShellState {
  const value = useContext(Ctx);
  if (!value) throw new Error("useShell outside ShellProvider");
  return value;
}
