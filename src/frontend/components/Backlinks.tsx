"use client";

import Link from "next/link";
import { useMemo } from "react";
import { useStore } from "@/lib/store";
import { sourceKey, type LinkIndex } from "@/lib/links";

type Props = {
  kind: "doc" | "note";
  id: string;
  index: LinkIndex;
};

/**
 * Shows all notes/docs that reference the current entity via a `[[wiki link]]`.
 * Renders nothing if there are zero backlinks.
 */
export function Backlinks({ kind, id, index }: Props) {
  const { spaceData } = useStore();
  const self = `${kind}:${id}`;

  const sources = useMemo(() => {
    const keys = index.incoming.get(self);
    if (!keys || keys.size === 0) return [];
    const out: {
      kind: "doc" | "note";
      id: string;
      title: string;
      snippet: string;
    }[] = [];
    for (const k of keys) {
      if (k.startsWith("doc:")) {
        const did = k.slice(4);
        const d = spaceData.docs.find((x) => x.id === did);
        if (d)
          out.push({
            kind: "doc",
            id: d.id,
            title: d.title,
            snippet: snippetFor(d.content, findRefTitle(index, self)),
          });
      } else if (k.startsWith("note:")) {
        const nid = k.slice(5);
        const n = spaceData.notes.find((x) => x.id === nid);
        if (n)
          out.push({
            kind: "note",
            id: n.id,
            title: n.title,
            snippet: snippetFor(n.body, findRefTitle(index, self)),
          });
      }
    }
    return out;
  }, [index, self, spaceData]);

  if (sources.length === 0) return null;

  return (
    <section
      style={{
        marginTop: "2rem",
        padding: "1rem",
        border: "1px solid var(--border)",
        borderRadius: 10,
        background: "var(--surface-alt)",
      }}
    >
      <h3 style={{ margin: "0 0 0.6rem", fontSize: "0.95rem", opacity: 0.75 }}>
        🔗 Linked from ({sources.length})
      </h3>
      <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
        {sources.map((s) => {
          const href =
            s.kind === "doc" ? `/docs/edit?id=${s.id}` : `/notes?id=${s.id}`;
          return (
            <li
              key={`${s.kind}:${s.id}`}
              style={{
                padding: "0.5rem 0",
                borderBottom: "1px solid var(--border)",
              }}
            >
              <Link
                href={href}
                style={{
                  color: "var(--text)",
                  textDecoration: "none",
                  fontWeight: 600,
                }}
              >
                {s.kind === "doc" ? "📄" : "🗒️"} {s.title || "Untitled"}
              </Link>
              {s.snippet && (
                <div
                  style={{
                    fontSize: 13,
                    color: "var(--text-muted)",
                    marginTop: 2,
                  }}
                >
                  …{s.snippet}…
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function findRefTitle(index: LinkIndex, key: string): string | null {
  for (const [t, tgt] of index.byTitle) {
    const tk =
      tgt.kind === "doc"
        ? `doc:${tgt.id}`
        : tgt.kind === "note"
        ? `note:${tgt.id}`
        : null;
    if (tk === key) return t;
  }
  void sourceKey;
  return null;
}

function snippetFor(body: string, title: string | null): string {
  if (!title) return body.slice(0, 120);
  const re = new RegExp(`\\[\\[${escapeRegex(title)}(\\|[^\\]]+)?\\]\\]`, "i");
  const m = body.match(re);
  if (!m || m.index === undefined) return body.slice(0, 120);
  const from = Math.max(0, m.index - 50);
  const to = Math.min(body.length, m.index + m[0].length + 50);
  return body.slice(from, to).replace(/\s+/g, " ").trim();
}

function escapeRegex(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
