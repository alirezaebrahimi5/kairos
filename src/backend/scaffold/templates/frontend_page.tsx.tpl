"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { getApiBase, publicApiJson } from "@/lib/api";

export default function __PASCAL__Page() {
  const base = useMemo(() => getApiBase(), []);
  const [out, setOut] = useState<string>("");
  const [err, setErr] = useState<string | null>(null);

  const ping = async () => {
    setErr(null);
    try {
      const data = await publicApiJson<Record<string, unknown>>("/api/v1/__URL_SEGMENT__/");
      setOut(JSON.stringify(data, null, 2));
    } catch (e) {
      setOut("");
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <main>
      <p className="lead">
        <Link href="/">← Home</Link> — scaffolded page for <code>/api/v1/__URL_SEGMENT__/</code>
      </p>
      <section>
        <h1>__TITLE__</h1>
        <button type="button" className="primary" onClick={() => void ping()}>
          GET scaffold endpoint
        </button>
        {err ? <div className="banner err">{err}</div> : null}
        {out ? <pre className="out">{out}</pre> : null}
      </section>
    </main>
  );
}
