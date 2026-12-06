// The seven sections (ui-context §4) and what each screen is built by (task C2 builds Overview and
// Picker; the others arrive with M12.3 / M12.4 in tasks C3 and C4).
import {
  BeakerIcon,
  ChecklistIcon,
  CpuIcon,
  GraphIcon,
  HistoryIcon,
  HomeIcon,
  PulseIcon,
  type Icon,
} from "@primer/octicons-react";

export interface Section {
  id: string;
  path: string;
  label: string;
  key: string | null;
  icon: Icon;
  /** Building milestone and console task for sections whose screen is not built yet. */
  screen: { milestone: string; task: string; willShow: string } | null;
}

export const SECTIONS: readonly Section[] = [
  {
    id: "overview",
    path: "/overview",
    label: "Overview",
    key: "o",
    icon: HomeIcon,
    screen: {
      milestone: "M12.4",
      task: "C2",
      willShow:
        "The gate rail (the seven gates of brief §G1 with timing, pass rule and consequence quoted from the records), milestones, Gate A, repository, hosts, live testbed health, the current run with the last run's per-class p99, the last 5 runs and the evidence summary.",
    },
  },
  {
    id: "experiments",
    path: "/experiments",
    label: "Experiments",
    key: "e",
    icon: BeakerIcon,
    screen: {
      milestone: "M12.3",
      task: "C3",
      willShow:
        "The experiment list (id, title, kind, prereg status, seeds, arms × scenarios, runs done / planned / failed, freeze hash) and each experiment's detail: prereg with SHA-256, FREEZE table, plan grid, run attempts including failed ones, deviations.",
    },
  },
  {
    id: "run-monitor",
    path: "/run-monitor",
    label: "Run monitor",
    key: "r",
    icon: PulseIcon,
    screen: {
      milestone: "M12.4",
      task: "C3",
      willShow:
        "One run: the fault strip, per-class p99 per 1 s bin with SLO reference lines, the pod × class share table and live run_state / fault events from the SSE stream.",
    },
  },
  {
    id: "results",
    path: "/results",
    label: "Results",
    key: null,
    icon: GraphIcon,
    screen: {
      milestone: "M12.3",
      task: "C3",
      willShow:
        "Per experiment: paired effects with 95 % intervals and verdicts, a forest plot with a table view, worst-case regret with bootstrap intervals, secondary metrics, and the sealed state while a pre-registered set is incomplete.",
    },
  },
  {
    id: "picker",
    path: "/picker",
    label: "Picker",
    key: "p",
    icon: CpuIcon,
    screen: {
      milestone: "M12.4",
      task: "C2",
      willShow:
        "The Picker inspector layout in the planned state until M7.4: mode, scope and gateway; cell matrix; guards; probe budget; transitions; fail-open; receipt rejects; cap releases; share estimates; exchange ages; class-table hash.",
    },
  },
  {
    id: "testbed",
    path: "/testbed",
    label: "Testbed",
    key: "t",
    icon: ChecklistIcon,
    screen: {
      milestone: "M12.4",
      task: "C3",
      willShow:
        "Topology from live kubectl reads (nodes, GatewayClass, Gateways, HTTPRoutes, pods, deployments, services, EndpointSlices), route classes with SLOs, pinned versions, testbed records, arms (planned) and the noise-calibration panel (not measured, D-042).",
    },
  },
  {
    id: "audit",
    path: "/audit",
    label: "Audit",
    key: "a",
    icon: HistoryIcon,
    screen: {
      milestone: "M12.4",
      task: "C4",
      willShow:
        "An append-only timeline of decisions, Status log rows, run attempts, faults and freeze events, each linked to its source record; picker events planned (M7.4).",
    },
  },
];

export function sectionForPath(pathname: string): Section | undefined {
  return SECTIONS.find((s) => pathname === s.path || pathname.startsWith(`${s.path}/`));
}
