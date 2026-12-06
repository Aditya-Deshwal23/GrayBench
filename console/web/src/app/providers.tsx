// App-wide providers: React Query (retry with backoff), the shared SSE stream, tooltips, the
// Inspector and the shell state.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { RunStreamProvider, type SourceFactory } from "../api/stream";
import { InspectorProvider } from "../components/Inspector";
import { TooltipProvider } from "../components/Tooltip";
import { SSE } from "../lib/constants";
import { ShellProvider } from "./shell-state";

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: 2,
        retryDelay: (attempt) =>
          Math.min(SSE.backoffStartMs * SSE.backoffFactor ** attempt, SSE.backoffMaxMs),
        refetchOnWindowFocus: false,
      },
    },
  });
}

export function Providers({
  children,
  client,
  createSource,
  stream = true,
}: {
  children: ReactNode;
  client: QueryClient;
  createSource?: SourceFactory;
  stream?: boolean;
}) {
  return (
    <QueryClientProvider client={client}>
      <RunStreamProvider createSource={createSource} enabled={stream}>
        <TooltipProvider>
          <ShellProvider>
            <InspectorProvider>{children}</InspectorProvider>
          </ShellProvider>
        </TooltipProvider>
      </RunStreamProvider>
    </QueryClientProvider>
  );
}
