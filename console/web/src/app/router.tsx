// Code-based route tree (TanStack Router; no plugin, no codegen).
import {
  createRootRoute,
  createRoute,
  createRouter,
  redirect,
  type RouterHistory,
} from "@tanstack/react-router";
import { AppShell } from "../components/AppShell";
import { ComingLaterScreen } from "../features/later/ComingLaterScreen";
import { OverviewScreen } from "../features/overview/OverviewScreen";
import { PickerScreen } from "../features/picker/PickerScreen";
import { ReplayScreen } from "../features/replay/ReplayScreen";
import { ResultsScreen } from "../features/results/ResultsScreen";
import { TestbedRunScreen } from "../features/testbed-run/TestbedRunScreen";
import { TestbedScreen } from "../features/testbed/TestbedScreen";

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
  ["/testbed", TestbedScreen],
  ["/run", TestbedRunScreen],
  ["/replay", ReplayScreen],
  ["/results", ResultsScreen],
  ["/picker", PickerScreen],
  ["/fault-lab", () => <ComingLaterScreen id="fault-lab" />],
  ["/experiments", () => <ComingLaterScreen id="experiments" />],
  ["/audit", () => <ComingLaterScreen id="audit" />],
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
