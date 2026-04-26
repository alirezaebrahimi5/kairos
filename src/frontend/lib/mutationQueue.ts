/**
 * Per-resource single-flight mutation queue.
 *
 * Why this exists:
 *
 * The old flow fired a PATCH for every keystroke. Two consecutive
 * keystrokes produce two overlapping PATCHes; both send the same
 * `If-Match` (the ETag at the time they were queued); the first wins,
 * the second collides on the server as `409 STALE_WRITE`. The user
 * sees a "someone else edited this" toast even though they are the
 * only editor — it's the app racing itself.
 *
 * The fix is two-layered:
 *
 *   1. Coalesce. For a given resource key (e.g. `doc:<id>`) we keep
 *      at most one in-flight request plus one pending "next" patch.
 *      While a request is in flight, further calls merge their patch
 *      into the pending bucket (shallow merge, last-write-wins per
 *      field). When the in-flight call finishes we fire one request
 *      with the merged patch — not N requests.
 *
 *   2. Retry on 409. If the server still tells us we're stale, we
 *      call the caller-supplied `refetch` to repopulate the ETag
 *      cache, then fire the same patch again once. Only if that
 *      second attempt still fails do we surface the error.
 *
 * The surface is deliberately narrow: callers hand us a `send`
 * function that takes a merged patch and returns a promise; we do
 * not know or care what the patch shape is.
 */

import { ApiError } from "./api";

type Patch = Record<string, unknown>;

type PendingEntry = {
  patch: Patch;
  // Promise resolvers for everyone waiting on "did my write go
  // through?". They all get the same resolve/reject because, after
  // coalescing, there is one shared outcome.
  resolvers: Array<{
    resolve: (v: unknown) => void;
    reject: (e: unknown) => void;
  }>;
};

type Runner = {
  inFlight: boolean;
  pending: PendingEntry | null;
};

const runners = new Map<string, Runner>();

export type MutationOptions<T> = {
  /** The actual API call. Receives the merged patch, returns parsed body. */
  send: (patch: Patch) => Promise<T>;
  /**
   * Called once after a 409, before retrying. Should refetch the
   * resource so `api.ts` repopulates the ETag cache. Optional — if
   * omitted, the retry just fires again and relies on the api layer
   * having dropped the stale ETag on the first 409.
   */
  refetch?: () => Promise<unknown>;
};

/**
 * Queue (and coalesce) a mutation against `key`.
 *
 * Returns a promise that resolves when the *merged* batch including
 * this patch has landed on the server (or rejects if the final retry
 * still failed).
 */
export function enqueueMutation<T>(
  key: string,
  patch: Patch,
  options: MutationOptions<T>,
): Promise<T> {
  let runner = runners.get(key);
  if (!runner) {
    runner = { inFlight: false, pending: null };
    runners.set(key, runner);
  }

  return new Promise<T>((resolve, reject) => {
    const resolvers = {
      resolve: resolve as (v: unknown) => void,
      reject,
    };

    if (runner.pending) {
      runner.pending.patch = { ...runner.pending.patch, ...patch };
      runner.pending.resolvers.push(resolvers);
    } else {
      runner.pending = { patch: { ...patch }, resolvers: [resolvers] };
    }

    if (!runner.inFlight) {
      void drain(key, options);
    }
  });
}

async function drain<T>(key: string, options: MutationOptions<T>): Promise<void> {
  const runner = runners.get(key);
  if (!runner) return;

  while (runner.pending) {
    const entry = runner.pending;
    runner.pending = null;
    runner.inFlight = true;

    let result: T | undefined;
    let error: unknown = null;

    try {
      result = await options.send(entry.patch);
    } catch (e) {
      // On 409, we may retry once — the server telling us our ETag
      // was stale is exactly what this queue is here to handle.
      if (e instanceof ApiError && e.status === 409) {
        try {
          if (options.refetch) await options.refetch();
          result = await options.send(entry.patch);
        } catch (e2) {
          error = e2;
        }
      } else {
        error = e;
      }
    }

    runner.inFlight = false;

    if (error) {
      for (const r of entry.resolvers) r.reject(error);
    } else {
      for (const r of entry.resolvers) r.resolve(result);
    }
  }

  // Clean up empty runners so long-lived sessions don't leak memory.
  if (!runner.inFlight && !runner.pending) {
    runners.delete(key);
  }
}

/** Test helper — drop every queued runner. Not used at runtime. */
export function _resetMutationQueueForTests(): void {
  runners.clear();
}
