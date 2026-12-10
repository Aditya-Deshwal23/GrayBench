// Test helpers: REAL data where it exists — the captured /v1/testbed responses (test/fixtures, with
// SOURCE.json) and the committed demo fixtures (console/demo-data/v1) — served through a fetch
// stand-in keyed by method + path; the app rendered with its providers and a memory router.
// Console testbed runs and preflights that have not happened on a real machine are SYNTHETIC and
// live in test/synthetic.ts, never in src/.
import { QueryClient } from "@tanstack/react-query";
import { RouterProvider, createMemoryHistory } from "@tanstack/react-router";
import { render, type RenderResult } from "@testing-library/react";
import type { ReactNode } from "react";
import { vi } from "vitest";
import manifest from "../../demo-data/v1/manifest.json";
import recordedRun from "../../demo-data/v1/recorded-run.json";
import routingProof from "../../demo-data/v1/routing-proof.json";
import simulation from "../../demo-data/v1/simulation.json";
import testbed from "./fixtures/testbed/response.json";
import testbedUnavailable from "./fixtures/testbed-unavailable/response.json";
import type { Schemas } from "../src/api/client";
import { Providers } from "../src/app/providers";
import { makeRouter } from "../src/app/router";
import { PREFLIGHT_REFUSED, RUNS_EMPTY } from "./synthetic";

const STAMP = { value: "2026-12-10T12:00:00.000000Z", clock: "api_host_wall" };

function envelope(name: string, file: string, fixture: unknown) {
  const entry = manifest.fixtures.find((f) => f.file === file);
  return {
    generated_at: STAMP,
    sources: [],
    name,
    contract: manifest.contract,
    label: entry?.label ?? null,
    sha256: entry?.sha256 ?? "",
    manifest_sha256: entry?.sha256 ?? null,
    matches_manifest: true,
    fixture,
  };
}

export const fixtures = {
  testbed: testbed as unknown as Schemas["Testbed"],
  testbedUnavailable: testbedUnavailable as unknown as Schemas["Testbed"],
  recordedRun,
  routingProof,
  simulation,
};

export interface Reply {
  status: number;
  body: unknown;
  requestId?: string | null;
}

export type Routes = Record<string, Reply | ((request: Request) => Reply | Promise<Reply>)>;

/** Real responses for every GET page; the preflight and runs are SYNTHETIC (test/synthetic.ts). */
export function realRoutes(): Routes {
  return {
    "GET /": {
      status: 200,
      body: {
        api_version: "1.0.0",
        description: "",
        generated_at: STAMP,
        head: null,
        head_reason: "not a git checkout in this test",
        links: [],
        name: "GrayBench Console API",
        sources: [],
        web_console: [],
      },
    },
    "GET /v1/testbed": { status: 200, body: testbed },
    "GET /v1/demo/preflight": { status: 200, body: PREFLIGHT_REFUSED },
    "GET /v1/demo/runs": { status: 200, body: RUNS_EMPTY },
    "GET /v1/demo-data/recorded-run": {
      status: 200,
      body: envelope("recorded-run", "recorded-run.json", recordedRun),
    },
    "GET /v1/demo-data/routing-proof": {
      status: 200,
      body: envelope("routing-proof", "routing-proof.json", routingProof),
    },
    "GET /v1/demo-data/simulation": {
      status: 200,
      body: envelope("simulation", "simulation.json", simulation),
    },
  };
}

export interface Served {
  fetch: ReturnType<typeof vi.fn>;
  calls: { method: string; path: string; headers: Headers; body: string }[];
}

/** Replaces fetch: answers each request from `routes` ("METHOD /path"); unknown → network error. */
export function serve(routes: Routes): Served {
  const calls: Served["calls"] = [];
  const fn = vi.fn(async (input: Request | string, init?: RequestInit) => {
    const request =
      typeof input === "string" ? new Request(new URL(input, "http://localhost"), init) : input;
    const url = new URL(request.url, "http://localhost");
    const body = request.method === "GET" ? "" : await request.clone().text();
    calls.push({ method: request.method, path: url.pathname, headers: request.headers, body });
    const entry = routes[`${request.method} ${url.pathname}`];
    if (!entry)
      throw new TypeError(`network error (no route for ${request.method} ${url.pathname})`);
    const reply = typeof entry === "function" ? await entry(request) : entry;
    const headers = new Headers({ "content-type": "application/json" });
    if (reply.requestId) headers.set("x-request-id", reply.requestId);
    return new Response(JSON.stringify(reply.body), { status: reply.status, headers });
  });
  vi.stubGlobal("fetch", fn);
  return { fetch: fn, calls };
}

export function testClient(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { retry: false, refetchInterval: false } } });
}

export function renderWith(ui: ReactNode, client: QueryClient = testClient()): RenderResult {
  return render(<Providers client={client}>{ui}</Providers>);
}

export function renderApp(path: string): RenderResult {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  return renderWith(<RouterProvider router={router} />);
}

/** Every page of the console (ui-context Amendment UI-A3 §4). */
export const PAGES = [
  "/overview",
  "/testbed",
  "/run",
  "/replay",
  "/results",
  "/picker",
  "/fault-lab",
  "/experiments",
  "/audit",
] as const;
