// Left rail: the seven sections plus the experiment tree from /v1/experiments, as an ARIA tree.
// ↑ ↓ move, → expand, ← collapse, Enter open, Home / End; collapsible 248 / 56 px.
import {
  ChevronDownIcon,
  ChevronRightIcon,
  SidebarCollapseIcon,
  SidebarExpandIcon,
} from "@primer/octicons-react";
import { useNavigate, useRouterState } from "@tanstack/react-router";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useExperiments } from "../api/queries";
import { SECTIONS, sectionForPath } from "../app/sections";
import { useShell } from "../app/shell-state";
import { Badge } from "./Badge";

interface Node {
  key: string;
  label: string;
  path: string;
  depth: number;
  planned: boolean;
  parent: string | null;
}

export function LeftRail() {
  const { railCollapsed, setRailCollapsed } = useShell();
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const active = sectionForPath(pathname);
  const experiments = useExperiments();
  const [expanded, setExpanded] = useState<Record<string, boolean>>({ experiments: true });
  const [focusKey, setFocusKey] = useState<string>(SECTIONS[0]?.id ?? "overview");
  const refs = useRef<Record<string, HTMLDivElement | null>>({});

  const children = useMemo(() => {
    const data = experiments.data;
    if (!data) return [];
    return [
      ...data.experiments.map((e) => ({ key: `exp:${e.id}`, label: e.id, planned: false })),
      ...data.planned.map((p) => ({ key: `plan:${p.key}`, label: p.title, planned: true })),
    ];
  }, [experiments.data]);

  const nodes: Node[] = [];
  for (const s of SECTIONS) {
    nodes.push({ key: s.id, label: s.label, path: s.path, depth: 1, planned: false, parent: null });
    if (s.id === "experiments" && expanded["experiments"]) {
      for (const c of children) {
        nodes.push({
          key: c.key,
          label: c.label,
          path: s.path,
          depth: 2,
          planned: c.planned,
          parent: s.id,
        });
      }
    }
  }

  const focusAt = (index: number) => {
    const node = nodes[Math.max(0, Math.min(nodes.length - 1, index))];
    if (!node) return;
    setFocusKey(node.key);
    refs.current[node.key]?.focus();
  };

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    const index = nodes.findIndex((n) => n.key === focusKey);
    const node = nodes[index];
    if (!node) return;
    const keys: Record<string, () => void> = {
      ArrowDown: () => focusAt(index + 1),
      ArrowUp: () => focusAt(index - 1),
      Home: () => focusAt(0),
      End: () => focusAt(nodes.length - 1),
      ArrowRight: () => {
        if (node.key === "experiments" && !expanded["experiments"])
          setExpanded({ experiments: true });
        else if (node.key === "experiments") focusAt(index + 1);
      },
      ArrowLeft: () => {
        if (node.key === "experiments" && expanded["experiments"])
          setExpanded({ experiments: false });
        else if (node.parent) focusAt(nodes.findIndex((n) => n.key === node.parent));
      },
      Enter: () => void navigate({ to: node.path }),
    };
    const action = keys[event.key];
    if (action) {
      event.preventDefault();
      action();
    }
  };

  return (
    <nav className="rail" aria-label="Sections">
      <div className="rail-tree" role="tree" aria-label="Sections and experiments">
        {SECTIONS.map((s) => {
          const Icon = s.icon;
          const isActive = active?.id === s.id;
          const hasChildren = s.id === "experiments";
          const open = Boolean(expanded["experiments"]);
          const groupId = `rail-group-${s.id}`;
          return (
            <div key={s.id} role="none">
              <div
                role="treeitem"
                aria-level={1}
                aria-selected={isActive}
                aria-expanded={hasChildren ? open : undefined}
                aria-owns={hasChildren && open && children.length ? groupId : undefined}
                aria-labelledby={`rail-label-${s.id}`}
                aria-current={isActive ? "page" : undefined}
                tabIndex={focusKey === s.id ? 0 : -1}
                ref={(el) => {
                  refs.current[s.id] = el;
                }}
                className="rail-node"
                onFocus={() => setFocusKey(s.id)}
                onKeyDown={onKey}
                onClick={() => void navigate({ to: s.path })}
              >
                <div className="rail-item">
                  <Icon size={16} aria-hidden="true" />
                  <span className="rail-label" id={`rail-label-${s.id}`}>
                    {s.label}
                  </span>
                  {hasChildren ? (
                    <span className="rail-label faint rail-chevron" aria-hidden="true">
                      {open ? <ChevronDownIcon size={16} /> : <ChevronRightIcon size={16} />}
                    </span>
                  ) : null}
                </div>
              </div>
              {hasChildren && open && children.length ? (
                <div role="group" id={groupId} className="rail-children">
                  {children.map((c) => (
                    <div
                      key={c.key}
                      role="treeitem"
                      aria-level={2}
                      aria-selected={false}
                      tabIndex={focusKey === c.key ? 0 : -1}
                      ref={(el) => {
                        refs.current[c.key] = el;
                      }}
                      className="rail-node"
                      onFocus={() => setFocusKey(c.key)}
                      onKeyDown={onKey}
                      onClick={() => void navigate({ to: s.path })}
                    >
                      <div className="rail-item rail-child">
                        <span className="rail-label rail-ellipsis">{c.label}</span>
                        {c.planned ? <Badge tone="planned" label="planned" /> : null}
                      </div>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
      <div className="rail-foot">
        <button
          type="button"
          className="btn btn-quiet"
          aria-pressed={railCollapsed}
          aria-label={railCollapsed ? "Expand the rail" : "Collapse the rail"}
          onClick={() => setRailCollapsed(!railCollapsed)}
        >
          {railCollapsed ? (
            <SidebarExpandIcon size={16} aria-hidden="true" />
          ) : (
            <SidebarCollapseIcon size={16} aria-hidden="true" />
          )}
          <span className="rail-label">{railCollapsed ? "Expand" : "Collapse"}</span>
        </button>
      </div>
    </nav>
  );
}
