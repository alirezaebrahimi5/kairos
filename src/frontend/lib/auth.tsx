"use client";

/**
 * Auth state, wired end-to-end.
 *
 * The backend exposes:
 *
 *   GET  /api/v1/me               — whoami, 401 when signed-out
 *   POST /api/v1/auth/login       — { email, password }
 *   POST /api/v1/auth/register    — { email, password, display_name? }
 *   POST /api/v1/auth/logout      — no body
 *
 * Backward-compat quirk: if the backend was started with
 * `AUTH_ENABLED=false` (the default for a solo install), every
 * endpoint is effectively public and `GET /me` either returns a
 * synthetic "local" user or 401 we treat as "auth disabled".  In
 * that mode we expose a fake user so the rest of the app can proceed
 * without a login screen.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter, usePathname } from "next/navigation";
import { apiJson, ApiError, setUnauthorizedHandler } from "./api";

export type CurrentUser = {
  id: string;
  email: string;
  displayName: string;
  /** True when the backend is running with auth off — we synthesise the user. */
  anonymous: boolean;
};

type AuthCtx = {
  user: CurrentUser | null;
  ready: boolean;
  /** `true` once we know the backend requires real sign-in. */
  authRequired: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, displayName?: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

type BackendUser = {
  id: string;
  email: string;
  name: string;
};

type MeResponse = {
  user: BackendUser | null;
  auth_enabled: boolean;
  is_local_fallback: boolean;
};

const Ctx = createContext<AuthCtx | null>(null);

export function useAuth(): AuthCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}

const PUBLIC_PATHS = new Set<string>(["/login", "/register"]);

function anonUser(): CurrentUser {
  return {
    id: "00000000-0000-4000-8000-000000000000",
    email: "you@localhost",
    displayName: "You",
    anonymous: true,
  };
}

function toUser(b: BackendUser, anonymous = false): CurrentUser {
  return {
    id: b.id,
    email: b.email,
    displayName: b.name || b.email,
    anonymous,
  };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [ready, setReady] = useState(false);
  const [authRequired, setAuthRequired] = useState(false);
  const router = useRouter();
  const pathname = usePathname();
  const redirectedRef = useRef(false);

  const refresh = useCallback(async () => {
    try {
      const me = await apiJson<MeResponse>("/api/v1/me");
      if (me.auth_enabled) {
        setAuthRequired(true);
        setUser(me.user ? toUser(me.user, me.is_local_fallback) : null);
      } else {
        // Backend is running single-user; synthesize a local identity.
        setAuthRequired(false);
        setUser(me.user ? toUser(me.user, true) : anonUser());
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        // Backend requires auth but we don't have a session yet.
        setUser(null);
        setAuthRequired(true);
      } else {
        // Network error, backend down — fall back to anonymous so
        // the app still boots against a down/LAN-less backend.
        setUser(anonUser());
        setAuthRequired(false);
      }
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setAuthRequired(true);
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Route guard: once we know auth is required and there's no user,
  // bounce off protected pages.  We intentionally do this here
  // instead of in Next middleware so it also works with the Next.js
  // dev server + an SPA-style shell.
  useEffect(() => {
    if (!ready) return;
    const onPublic = PUBLIC_PATHS.has(pathname ?? "");
    if (authRequired && !user && !onPublic && !redirectedRef.current) {
      redirectedRef.current = true;
      router.replace(`/login?next=${encodeURIComponent(pathname ?? "/")}`);
    }
    if (user && !redirectedRef.current) {
      redirectedRef.current = false;
    }
  }, [ready, authRequired, user, pathname, router]);

  const login = useCallback<AuthCtx["login"]>(async (email, password) => {
    const me = await apiJson<BackendUser>("/api/v1/auth/login", {
      method: "POST",
      json: { email, password },
    });
    setUser(toUser(me));
    setAuthRequired(true);
    redirectedRef.current = false;
  }, []);

  const register = useCallback<AuthCtx["register"]>(
    async (email, password, displayName) => {
      const me = await apiJson<BackendUser>("/api/v1/auth/register", {
        method: "POST",
        json: { email, password, name: displayName ?? "" },
      });
      setUser(toUser(me));
      setAuthRequired(true);
      redirectedRef.current = false;
    },
    [],
  );

  const logout = useCallback<AuthCtx["logout"]>(async () => {
    try {
      await apiJson<void>("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Even if the server fails to delete the session (offline,
      // already-expired), we still drop the client side.
    }
    setUser(null);
    setAuthRequired(true);
    redirectedRef.current = false;
    router.replace("/login");
  }, [router]);

  const value = useMemo<AuthCtx>(
    () => ({ user, ready, authRequired, login, register, logout, refresh }),
    [user, ready, authRequired, login, register, logout, refresh],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
