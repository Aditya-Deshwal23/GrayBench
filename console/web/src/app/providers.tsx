// App-wide providers: React Query (retry with backoff), tooltips and the shell state.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { TooltipProvider } from "../components/Tooltip";
import { RETRY } from "../lib/constants";
import { ShellProvider } from "./shell-state";

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: RETRY.count,
        retryDelay: (attempt) => Math.min(RETRY.startMs * RETRY.factor ** attempt, RETRY.maxMs),
        refetchOnWindowFocus: false,
      },
    },
  });
}

export function Providers({ children, client }: { children: ReactNode; client: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <ShellProvider>{children}</ShellProvider>
      </TooltipProvider>
    </QueryClientProvider>
  );
}
