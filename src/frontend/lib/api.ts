/**
 * Fetch wrappers used by the Kairos frontend.
 *
 * Two responsibilities beyond a plain `fetch`:
 *
 *   1. ETag / If-Match threading.  Every response that carries an
 *      `ETag` is cached keyed by the request URL (the stable
 *      "resource address" — e.g. `/api/v1/notes/<id>`).  The next time
 *      we `PATCH` or `DELETE` that same URL we send the stored ETag in
 *      `If-Match`.  When the server answers `409` we clear the cache
 *      line so a subsequent retry picks up a fresh version.
 *
 *   2. Typed error surface.  All non-2xx responses throw an
 *      `ApiError` carrying `status` + (if the server sent a JSON
 *      envelope) `code` + `details`.  Callers switch on that to show
 *      meaningful toasts instead of "Error: 409".
 */

/**
 * Port the Tauri shell spawns the bundled FastAPI sidecar on. Kept in
 * sync with ``KAIROS_API_PORT`` in ``src-tauri/src/lib.rs`` — change
 * both or neither.
 */
const DESKTOP_API_PORT = 8765;

function isTauriRuntime(): boolean {
  if (typeof window === "undefined") return false;
  // Tauri 2 injects ``__TAURI_INTERNALS__`` (and the legacy
  // ``__TAURI__`` for the deprecated v1 API). Either being present is
  // a positive identification of the desktop shell.
  const w = window as unknown as {
    __TAURI_INTERNALS__?: unknown;
    __TAURI__?: unknown;
  };
  return Boolean(w.__TAURI_INTERNALS__ ?? w.__TAURI__);
}

/**
 * Resolves the API base URL the renderer should hit.
 *
 *   1. Explicit ``NEXT_PUBLIC_API_BASE_URL`` always wins — useful for
 *      pointing the desktop build at a remote / hosted backend.
 *   2. Otherwise, when running inside Tauri the bundled sidecar lives
 *      on ``127.0.0.1:8765``.
 *   3. Plain web dev defaults to ``127.0.0.1:8000`` (matches
 *      ``uv run uvicorn app.main:app``).
 */
export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL;
  }
  if (isTauriRuntime()) {
    return `http://127.0.0.1:${DESKTOP_API_PORT}`;
  }
  return "http://127.0.0.1:8000";
}

export function getMcpHttpBase(): string {
  return process.env.NEXT_PUBLIC_MCP_HTTP_URL ?? "http://127.0.0.1:8001";
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string | null = null,
    readonly details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  get isAuth(): boolean {
    return this.status === 401;
  }

  get isConflict(): boolean {
    return this.status === 409;
  }

  get isStaleWrite(): boolean {
    return this.status === 409 && this.code === "STALE_WRITE";
  }
}

// ──────────────────────────────────────────────────────────────────
// ETag cache
// ──────────────────────────────────────────────────────────────────

const etagByUrl = new Map<string, string>();

function etagKey(method: string, url: string): string {
  // We key on URL only, not method: a GET, POST or PATCH to the same
  // resource URL all describe the same row.
  void method;
  return url;
}

export function rememberEtag(url: string, etag: string | null | undefined): void {
  if (!etag) return;
  etagByUrl.set(etagKey("GET", url), etag);
}

export function forgetEtag(url: string): void {
  etagByUrl.delete(etagKey("GET", url));
}

/** Test helper — drop every cached ETag.  Not used at runtime. */
export function _resetEtagCacheForTests(): void {
  etagByUrl.clear();
}

// ──────────────────────────────────────────────────────────────────
// Auth redirect signal
// ──────────────────────────────────────────────────────────────────

type AuthHandler = () => void;
let onUnauthorized: AuthHandler | null = null;

/**
 * Register a handler that fires the first time any request receives
 * `401`.  The auth provider calls this on mount with a function that
 * clears the cached user + routes to `/login`.  A single callback is
 * fine — it's a global event.
 */
export function setUnauthorizedHandler(handler: AuthHandler | null): void {
  onUnauthorized = handler;
}

// ──────────────────────────────────────────────────────────────────
// Stale-write (409) notifier
// ──────────────────────────────────────────────────────────────────

type StaleWriteHandler = (info: {
  url: string;
  method: string;
  details: Record<string, unknown> | null;
}) => void;
let onStaleWrite: StaleWriteHandler | null = null;

/**
 * Notify the UI when a `PATCH`/`DELETE` comes back with
 * `409 STALE_WRITE`.  The store uses this to surface a toast and
 * kick off a refetch of the offending resource so the user sees
 * the server's version instead of the stale one.
 */
export function setStaleWriteHandler(handler: StaleWriteHandler | null): void {
  onStaleWrite = handler;
}

// ──────────────────────────────────────────────────────────────────
// Core request helper
// ──────────────────────────────────────────────────────────────────

type JsonInit = RequestInit & { json?: unknown; ifMatch?: string };

/**
 * Make a JSON request against the API.
 *
 * - Always sends `credentials: "include"` so session cookies round-trip.
 * - Auto-attaches `If-Match` for mutating methods when we have a
 *   cached ETag for the target URL (explicit `ifMatch` wins if set).
 * - Captures `ETag` response headers into the URL keyed cache.
 * - Throws `ApiError` on non-2xx with `status`, `code`, `details`
 *   populated from the FastAPI error envelope when present.
 */
export async function apiJson<T>(path: string, init: JsonInit = {}): Promise<T> {
  const url = path.startsWith("http") ? path : `${getApiBase()}${path}`;
  const headers = new Headers(init.headers);

  let body: BodyInit | null | undefined = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }

  const method = (init.method ?? "GET").toUpperCase();
  const mutating = method === "PATCH" || method === "PUT" || method === "DELETE";
  if (mutating && !headers.has("If-Match")) {
    const cached = init.ifMatch ?? etagByUrl.get(etagKey(method, url));
    if (cached) headers.set("If-Match", cached);
  }

  const res = await fetch(url, {
    ...init,
    headers,
    credentials: "include",
    body,
  });

  // Cache ETag for later PATCH/DELETE to the same URL.
  const etag = res.headers.get("ETag");
  if (etag) rememberEtag(url, etag);

  if (res.status === 401) {
    if (onUnauthorized) onUnauthorized();
    throw new ApiError("Not signed in", 401, "NOT_AUTHENTICATED");
  }

  if (!res.ok) {
    // If the server told us this was a stale write, drop the cached
    // ETag so retrying after a refetch doesn't keep hitting 409.
    if (res.status === 409) forgetEtag(url);

    let code: string | null = null;
    let details: Record<string, unknown> | null = null;
    let message = `${res.status} ${res.statusText}`;
    try {
      const payload = await res.json();
      if (payload && typeof payload === "object") {
        const err = (payload as { error?: Record<string, unknown> }).error;
        if (err && typeof err === "object") {
          if (typeof err.message === "string") message = err.message;
          if (typeof err.code === "string") code = err.code;
          if (err.details && typeof err.details === "object") {
            details = err.details as Record<string, unknown>;
          }
        } else if (typeof (payload as { detail?: unknown }).detail === "string") {
          message = (payload as { detail: string }).detail;
        }
      }
    } catch {
      // Fall through with the default message.
    }
    if (res.status === 409 && code === "STALE_WRITE" && onStaleWrite) {
      try {
        onStaleWrite({ url, method, details });
      } catch {
        // Notifier failures must never mask the original error.
      }
    }
    throw new ApiError(message, res.status, code, details);
  }

  if (res.status === 204 || res.headers.get("content-length") === "0") {
    return undefined as T;
  }
  return (await res.json()) as T;
}

/**
 * Legacy alias.  Still used by the health check and any callers that
 * don't care about cookies.  Kept so the rest of the app doesn't have
 * to change in lockstep with this refactor.
 */
export const publicApiJson = apiJson;
