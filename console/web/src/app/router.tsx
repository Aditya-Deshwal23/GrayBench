// Code-based route tree (TanStack Router; no plugin, no codegen).
import {
  createRootRoute,
  createRoute,
  createRouter,
  redirect,
  type RouterHistory,
} from "@tanstack/react-router";
import { AppShell } from "../components/AppShell";
import { AuditScreen } from "../features/audit/AuditScreen";
import { ExperimentsScreen } from "../features/experiments/ExperimentsScreen";
import { PlannedSection } from "../components/PlannedSection";
import { ResultsScreen } from "../features/results/ResultsScreen";
import { RunMonitorScreen } from "../features/run-monitor/RunMonitorScreen";
import { TestbedScreen } from "../features/testbed/TestbedScreen";
import { SECTIONS } from "./sections";

/** Overview and Picker screens are built by the next commit of task C2; planned until then. */
function plannedScreen(id: string) {
  return function PlannedScreen() {
    const section = SECTIONS.find((s) => s.id === id);
    return section ? <PlannedSection section={section} /> : null;
  };
}
const OverviewScreen = plannedScreen("overview");
const PickerScreen = plannedScreen("picker");

const rootRoute = createRootRoute({ component: AppShell });

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  beforeLoad: () => {
    throw redirect({ to: "/overview" });
  },
});

const screens = [
  ["/overview", OverviewScreen],
  ["/experiments", ExperimentsScreen],
  ["/run-monitor", RunMonitorScreen],
  ["/results", ResultsScreen],
  ["/picker", PickerScreen],
  ["/testbed", TestbedScreen],
  ["/audit", AuditScreen],
] as const;

const routeTree = rootRoute.addChildren([
  indexRoute,
  ...screens.map(([path, component]) =>
    createRoute({ getParentRoute: () => rootRoute, path, component }),
  ),
]);

export function makeRouter(history?: RouterHistory) {
  return createRouter({ routeTree, history, defaultPreload: false });
}

export const router = makeRouter();

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
