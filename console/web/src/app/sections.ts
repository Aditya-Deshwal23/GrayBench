// Information architecture (ui-context Amendment 2026-12-10-UI-A3 §4): pages available now and
// "Coming later" areas. A Coming-later area has no numbers, no controls and no sample data: only what
// it will show, what has to exist first and, where it matters, what it will never do (UI-A2).
import {
  BeakerIcon,
  CpuIcon,
  FlameIcon,
  GraphIcon,
  HistoryIcon,
  HomeIcon,
  PlayIcon,
  RocketIcon,
  ServerIcon,
  type Icon,
} from "@primer/octicons-react";

export interface Later {
  summary: string;
  willShow: readonly string[];
  needsFirst: readonly string[];
  never?: readonly string[];
}

export interface Section {
  id: string;
  path: string;
  label: string;
  /** Second key of the "g" chord. */
  key: string;
  icon: Icon;
  group: "now" | "later";
  /** The kind of data the page shows (rail hint). */
  hint: string;
  later?: Later;
}

export const SECTIONS: readonly Section[] = [
  {
    id: "overview",
    path: "/overview",
    label: "Overview",
    key: "o",
    icon: HomeIcon,
    group: "now",
    hint: "Status",
  },
  {
    id: "testbed",
    path: "/testbed",
    label: "Testbed",
    key: "t",
    icon: ServerIcon,
    group: "now",
    hint: "Live",
  },
  {
    id: "run",
    path: "/run",
    label: "Testbed run",
    key: "r",
    icon: RocketIcon,
    group: "now",
    hint: "Start here",
  },
  {
    id: "replay",
    path: "/replay",
    label: "Traffic replay",
    key: "y",
    icon: PlayIcon,
    group: "now",
    hint: "Recorded run",
  },
  {
    id: "results",
    path: "/results",
    label: "Results",
    key: "s",
    icon: GraphIcon,
    group: "now",
    hint: "By kind",
  },
  {
    id: "picker",
    path: "/picker",
    label: "Picker",
    key: "p",
    icon: CpuIcon,
    group: "now",
    hint: "Stub",
  },
  {
    id: "fault-lab",
    path: "/fault-lab",
    label: "Fault lab",
    key: "f",
    icon: FlameIcon,
    group: "later",
    hint: "Coming later",
    later: {
      summary:
        "How each request class behaves while one pod suffers a gray failure, measured on the testbed and set beside the healthy baseline.",
      willShow: [
        "The fault kinds of the study — a starved database pool, a held lock, a slow dependency, a cold cache, CPU pressure and memory pressure — each on a single pod.",
        "Latency per request class over the fault window against its target, next to the same window without the fault.",
        "Which pod and which class the fault touched, and how the load moved between pods.",
      ],
      needsFirst: [
        "The pre-registered realism study must run on the measurement machine. Until it has run, measured fault effects stay out of this console so that its results cannot be shaped by what is shown here.",
        "Until then, fault scenarios appear only as simulation results, labelled Simulation, on the Results page.",
      ],
      never: [
        "Start, stop or change a fault from this console. Faults are injected only by the experiment runner.",
      ],
    },
  },
  {
    id: "experiments",
    path: "/experiments",
    label: "Experiments",
    key: "e",
    icon: BeakerIcon,
    group: "later",
    hint: "Coming later",
    later: {
      summary: "Each pre-registered experiment from plan to result, with every run attempt kept.",
      willShow: [
        "The experiment's plan and the inputs frozen before its first run.",
        "Every run attempt, including failed and excluded ones, with the reason.",
        "Results once the whole pre-registered set is complete; partial sets stay sealed.",
      ],
      needsFirst: [
        "The first pre-registered study on the measurement machine. Today the plans and records live in the repository documents.",
      ],
    },
  },
  {
    id: "audit",
    path: "/audit",
    label: "Audit trail",
    key: "a",
    icon: HistoryIcon,
    group: "later",
    hint: "Coming later",
    later: {
      summary: "A timeline of what changed in the study and why, each entry linked to its record.",
      willShow: [
        "Decisions, freezes, run attempts and faults in time order.",
        "The picker's own events — exclusions, recoveries and mode changes — once the real picker runs.",
      ],
      needsFirst: [
        "Experiment runs and a running GrayBench picker to report on. Until then the history is kept in the repository's decision log.",
      ],
    },
  },
];

export function sectionForPath(pathname: string): Section | undefined {
  return SECTIONS.find((s) => pathname === s.path || pathname.startsWith(`${s.path}/`));
}

export const SECTION_KEYS: Record<string, string> = Object.fromEntries(
  SECTIONS.map((s) => [s.key, s.path]),
);
