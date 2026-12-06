// Test helpers: REAL API responses from test/fixtures (each with SOURCE.json) served through a
// fetch stand-in keyed by URL; the app rendered with its providers and a memory router.
import { QueryClient } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, type RenderResult } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import chainM123 from "./fixtures/chain-M12.3/response.json";
import chainM124 from "./fixtures/chain-M12.4/response.json";
import errorChain from "./fixtures/error-unknown-chain/response.json";
import errorChainSource from "./fixtures/error-unknown-chain/SOURCE.json";
import experiments from "./fixtures/experiments/response.json";
import overview from "./fixtures/overview/response.json";
import pickerState from "./fixtures/picker-state/response.json";
import runsCurrent from "./fixtures/runs-current/response.json";
import series from "./fixtures/series-last-run/response.json";
import testbed from "./fixtures/testbed/response.json";
import testbedUnavailable from "./fixtures/testbed-unavailable/response.json";
import type { Schemas } from "../src/api/client";
import { Providers } from "../src/app/providers";
import { makeRouter } from "../src/app/router";

type S = Schemas;

/** Real API responses, typed as the schema (console/api/tests validates each against its model). */
export const fixtures = {
  overview: overview as unknown as S["Overview"],
  testbed: testbed as unknown as S["Testbed"],
  testbedUnavailable: testbedUnavailable as unknown as S["Testbed"],
  runsCurrent: runsCurrent as unknown as S["CurrentRun"],
  pickerState: pickerState as unknown as S["PickerState"],
  experiments: experiments as unknown as S["ExperimentList"],
  chainM123: chainM123 as unknown as S["MilestoneChain"],
  chainM124: chainM124 as unknown as S["MilestoneChain"],
  series: series as unknown as S["Series"],
  errorChain,
  errorChainSource,
};

export interface Reply {
  status: number;
  body: unknown;
  requestId?: string | null;
}

export type Routes = Record<string, Reply | (() => Reply | Promise<Reply>)>;

export const REAL_ROUTES: Routes = {
  "/v1/overview": { status: 200, body: overview },
  "/v1/testbed": { status: 200, body: testbed },
  "/v1/runs/current": { status: 200, body: runsCurrent },
  "/v1/picker/state": { status: 200, body: pickerState },
  "/v1/experiments": { status: 200, body: experiments },
  "/v1/milestones/M12.3/chain": { status: 200, body: chainM123 },
  "/v1/milestones/M12.4/chain": { status: 200, body: chainM124 },
  [`/v1/runs/${series.run.run_id}/series?metric=p99&bin=1s`]: { status: 200, body: series },
};

/** Replaces fetch: answers each request from `routes` (path + query); unknown → network error. */
export function serve(routes: Routes): ReturnType<typeof vi.fn> {
  const fn = vi.fn(async (input: Request | string) => {
    const url = new URL(typeof input === "string" ? input : input.url, "http://localhost");
    const key = `${url.pathname}${url.search}`;
    const entry = routes[key] ?? routes[url.pathname];
    if (!entry) throw new TypeError(`network error (no route for ${key})`);
    const reply = typeof entry === "function" ? await entry() : entry;
    const headers = new Headers({ "content-type": "application/json" });
    if (reply.requestId) headers.set("x-request-id", reply.requestId);
    return new Response(JSON.stringify(reply.body), { status: reply.status, headers });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function testClient(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { retry: false, refetchInterval: false } } });
}

export function renderWith(ui: ReactNode, client: QueryClient = testClient()): RenderResult {
  return render(
    <Providers client={client} stream={false}>
      {ui}
    </Providers>,
  );
}

export function renderApp(path: string): RenderResult {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return renderWith(<RouterProvider router={router} />);
}
