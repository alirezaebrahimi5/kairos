"use client";

/**
 * Sign-in page.
 *
 * Deliberately minimal — single email + password form, a submit
 * button, a link to register, and enough error surface to explain
 * what happened.  Redirects to `?next=…` on success (defaulting
 * to `/` so "log in and see your workspace" is the default flow).
 */

import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";

function LoginInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { login, user, authRequired, ready } = useAuth();
  const next = params.get("next") || "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // If the user lands here but is already signed in, bounce home.
  useEffect(() => {
    if (ready && user && !user.anonymous) {
      router.replace(next);
    }
  }, [ready, user, next, router]);

  const submit = useCallback(
    async (event: React.FormEvent) => {
      event.preventDefault();
      setPending(true);
      setError(null);
      try {
        await login(email.trim(), password);
        router.replace(next);
      } catch (err) {
        if (err instanceof ApiError) {
          setError(err.status === 401 ? "Wrong email or password." : err.message);
        } else {
          setError("Something went wrong. Try again.");
        }
      } finally {
        setPending(false);
      }
    },
    [email, password, login, router, next],
  );

  return (
    <main className="auth-shell">
      <form className="auth-card" onSubmit={submit} noValidate>
        <h1>Sign in to Kairos</h1>
        <p className="auth-sub">
          {authRequired
            ? "Enter your credentials to continue."
            : "Auth is currently off — any sign-in is cosmetic."}
        </p>

        <label>
          <span>Email</span>
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>

        <label>
          <span>Password</span>
          <input
            type="password"
            autoComplete="current-password"
            required
            minLength={8}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>

        {error ? <p className="auth-error">{error}</p> : null}

        <button type="submit" disabled={pending}>
          {pending ? "Signing in…" : "Sign in"}
        </button>

        <p className="auth-alt">
          New here? <Link href="/register">Create an account</Link>
        </p>
      </form>
    </main>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginInner />
    </Suspense>
  );
}
