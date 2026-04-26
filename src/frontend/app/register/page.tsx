"use client";

/**
 * Register page.
 *
 * Same bones as `/login` — one form, one submit.  The backend owns
 * uniqueness + password policy; we surface whatever it sends back
 * so the user knows "email already taken" vs "password too short".
 */

import { Suspense, useCallback, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { ApiError } from "@/lib/api";

function RegisterInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { register, user, ready } = useAuth();
  const next = params.get("next") || "/";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
        await register(email.trim(), password, displayName.trim() || undefined);
        router.replace(next);
      } catch (err) {
        if (err instanceof ApiError) {
          setError(err.message);
        } else {
          setError("Something went wrong. Try again.");
        }
      } finally {
        setPending(false);
      }
    },
    [email, password, displayName, register, router, next],
  );

  return (
    <main className="auth-shell">
      <form className="auth-card" onSubmit={submit} noValidate>
        <h1>Create your Kairos account</h1>
        <p className="auth-sub">One email, one password. You own the data.</p>

        <label>
          <span>Display name</span>
          <input
            type="text"
            autoComplete="name"
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
            placeholder="Alex Doe"
          />
        </label>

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
            autoComplete="new-password"
            required
            minLength={8}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>

        {error ? <p className="auth-error">{error}</p> : null}

        <button type="submit" disabled={pending}>
          {pending ? "Creating…" : "Create account"}
        </button>

        <p className="auth-alt">
          Already have one? <Link href="/login">Sign in</Link>
        </p>
      </form>
    </main>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={null}>
      <RegisterInner />
    </Suspense>
  );
}
