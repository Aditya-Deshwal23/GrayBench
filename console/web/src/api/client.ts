// Typed client for the read-only console API, generated from console/api/openapi.json
// (src/api/schema.d.ts; `npm run check:api` fails on drift). Same origin: Vite proxies /v1.
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

// The page's own origin (Vite proxies /v1 to the API); fetch is looked up per call so tests can
// replace it.
export const api = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? "",
  fetch: (request: Request) => globalThis.fetch(request),
});

/** An API or network error, with the API's request id when the server sent one. */
export class ApiError extends Error {
  readonly status: number | null;
  readonly requestId: string | null;

  constructor(message: string, status: number | null, requestId: string | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.requestId = requestId;
  }
}

function detailOf(error: unknown): string | null {
  if (error && typeof error === "object" && "detail" in error) {
    const detail = (error as { detail: unknown }).detail;
    return typeof detail === "string" ? detail : JSON.stringify(detail);
  }
  return null;
}

/** Unwraps an openapi-fetch result: data, or an ApiError carrying the request id. */
export async function unwrap<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let result: { data?: T; error?: unknown; response: Response };
  try {
    result = await request;
  } catch (cause) {
    const message = cause instanceof Error ? cause.message : String(cause);
    throw new ApiError(`network error: ${message}`, null, null);
  }
  const { data, error, response } = result;
  const requestId = response.headers.get("x-request-id");
  if (error !== undefined || data === undefined) {
    const detail = detailOf(error) ?? response.statusText ?? "request failed";
    throw new ApiError(`${response.status} ${detail}`, response.status, requestId);
  }
  return data;
}
