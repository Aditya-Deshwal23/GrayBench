// Renders a query's loading (after 300 ms), error (request id, retry) or data state.
import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { ErrorView, LoadingView } from "./StateView";

export function QueryView<T>({
  query,
  label,
  children,
}: {
  query: UseQueryResult<T>;
  label: string;
  children: (data: T) => ReactNode;
}) {
  if (query.data !== undefined) return <>{children(query.data)}</>;
  if (query.isError) {
    return <ErrorView title={label} error={query.error} onRetry={() => void query.refetch()} />;
  }
  return <LoadingView label={label} />;
}
