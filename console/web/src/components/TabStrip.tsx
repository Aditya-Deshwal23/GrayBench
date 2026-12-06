// Tab strip: ≤ 8 tabs (a 9th replaces the least recently used, announced politely); close and
// reorder (Alt+Shift+← / →); roving tabindex; "[" and "]" switch (handled by the AppShell).
import { XIcon } from "@primer/octicons-react";
import { useNavigate, useRouterState } from "@tanstack/react-router";
import type { KeyboardEvent } from "react";
import { useShell } from "../app/shell-state";

export function TabStrip() {
  const { tabs, closeTab, moveTab, announcement } = useShell();
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (s) => s.location.pathname });

  const close = (path: string) => {
    const index = tabs.findIndex((t) => t.path === path);
    closeTab(path);
    if (path === pathname) {
      const neighbour = tabs[index + 1] ?? tabs[index - 1];
      void navigate({ to: neighbour && neighbour.path !== path ? neighbour.path : "/overview" });
    }
  };

  const onKey = (event: KeyboardEvent<HTMLDivElement>, path: string, index: number) => {
    if (
      event.altKey &&
      event.shiftKey &&
      (event.key === "ArrowLeft" || event.key === "ArrowRight")
    ) {
      event.preventDefault();
      moveTab(path, event.key === "ArrowLeft" ? -1 : 1);
      return;
    }
    if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
      event.preventDefault();
      const step = event.key === "ArrowLeft" ? -1 : 1;
      const target = tabs[(index + step + tabs.length) % tabs.length];
      if (target) {
        void navigate({ to: target.path });
        document.getElementById(`tab-${target.path}`)?.focus();
      }
    } else if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "w") {
      event.preventDefault();
      close(path);
    } else if (event.key === "Delete") {
      event.preventDefault();
      close(path);
    }
  };

  return (
    <div className="tabstrip">
      <div role="tablist" aria-label="Open tabs" style={{ display: "flex" }}>
        {tabs.map((tab, index) => {
          const selected = tab.path === pathname;
          return (
            <div key={tab.path} role="presentation" className="tab" data-selected={selected}>
              <div
                id={`tab-${tab.path}`}
                role="tab"
                className="tab-label"
                aria-selected={selected}
                aria-controls="main"
                aria-describedby="tab-close-hint"
                tabIndex={selected ? 0 : -1}
                onClick={() => void navigate({ to: tab.path })}
                onKeyDown={(e) => onKey(e, tab.path, index)}
              >
                {tab.label}
              </div>
              {/* Mouse-only close glyph: keyboard users press Delete (or Ctrl+W) on the tab. It is
                  hidden from assistive technology because a tablist may only own tabs. */}
              <button
                type="button"
                tabIndex={-1}
                aria-hidden="true"
                title={`Close ${tab.label} (Delete)`}
                onClick={() => close(tab.path)}
              >
                <XIcon size={12} aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
      <span id="tab-close-hint" className="visually-hidden">
        Delete closes this tab; Alt+Shift+arrow moves it.
      </span>
      <span className="visually-hidden" role="status" aria-live="polite">
        {announcement}
      </span>
    </div>
  );
}
