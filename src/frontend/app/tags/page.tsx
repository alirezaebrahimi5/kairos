"use client";

import Link from "next/link";
import { Suspense, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { useStore } from "@/lib/store";
import { extractHashtags } from "@/lib/links";

type TagHit = {
  tag: string;
  items: { kind: "note" | "doc"; id: string; title: string; snippet: string }[];
};

/**
 * Tag-centric "faceted" view — Anytype-like. We consolidate three sources:
 *   1. explicit `tags: string[]` on notes
 *   2. inline `#hashtag` tokens embedded in note bodies
 *   3. inline `#hashtag` tokens embedded in doc content
 * and present either the overall tag cloud or (when ?tag=X is given) every
 * note/doc touched by that tag, with a short contextual snippet.
 */
function TagsInner() {
  const { spaceData, activeSpace } = useStore();
  const params = useSearchParams();
  const selected = params.get("tag")?.toLowerCase() ?? null;
  const [q, setQ] = useState("");

  const byTag = useMemo(() => {
    const map = new Map<string, TagHit>();
    const ensure = (tag: string): TagHit => {
      const key = tag.toLowerCase();
      if (!map.has(key)) map.set(key, { tag: key, items: [] });
      return map.get(key)!;
    };

    for (const n of spaceData.notes) {
      const all = new Set<string>([
        ...n.tags.map((t) => t.toLowerCase()),
        ...extractHashtags(n.body),
      ]);
      for (const t of all) {
        ensure(t).items.push({
          kind: "note",
          id: n.id,
          title: n.title || "Untitled",
          snippet: snippet(n.body, t),
        });
      }
    }
    for (const d of spaceData.docs) {
      const hts = extractHashtags(d.content);
      for (const t of hts) {
        ensure(t).items.push({
          kind: "doc",
          id: d.id,
          title: d.title || "Untitled",
          snippet: snippet(d.content, t),
        });
      }
    }
    return map;
  }, [spaceData.docs, spaceData.notes]);

  const sortedTags = useMemo(
    () =>
      [...byTag.values()]
        .sort((a, b) => b.items.length - a.items.length || a.tag.localeCompare(b.tag)),
    [byTag],
  );

  const visibleTags = useMemo(() => {
    if (!q.trim()) return sortedTags;
    const needle = q.toLowerCase();
    return sortedTags.filter((t) => t.tag.includes(needle));
  }, [sortedTags, q]);

  const activeTag = selected ? byTag.get(selected) ?? null : null;

  return (
    <>
      <AppHeader
        title="Tags"
        color="#ff7043"
        backHref="/"
        subtitle={
          <span>
            {sortedTags.length} tags · {activeSpace.name}
          </span>
        }
      />
      <main
        data-split="true"
        style={{
          display: "grid",
          gridTemplateColumns: "280px 1fr",
          gap: 0,
          minHeight: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            padding: "1rem",
            overflow: "auto",
          }}
        >
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Filter tags…"
            style={{ width: "100%", marginBottom: 10 }}
          />
          {visibleTags.length === 0 ? (
            <div className="muted" style={{ fontSize: 13 }}>
              No tags yet. Add <code>#tagname</code> to any note or doc, or
              comma-separated tags to notes.
            </div>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {visibleTags.map((t) => {
                const active = selected === t.tag;
                return (
                  <li key={t.tag}>
                    <Link
                      href={`/tags?tag=${encodeURIComponent(t.tag)}`}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        padding: "6px 8px",
                        borderRadius: 6,
                        textDecoration: "none",
                        color: active ? "var(--accent)" : "inherit",
                        background: active
                          ? "var(--accent-weak)"
                          : "transparent",
                        fontSize: 13,
                      }}
                    >
                      <span>#{t.tag}</span>
                      <span style={{ color: "var(--text-muted)", fontSize: 12 }}>
                        {t.items.length}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>
        <section style={{ padding: "1.5rem", overflow: "auto" }}>
          {!activeTag ? (
            <TagCloud tags={visibleTags} />
          ) : (
            <>
              <h2 style={{ margin: "0 0 1rem" }}>
                #{activeTag.tag}{" "}
                <span
                  style={{
                    fontSize: 13,
                    color: "var(--text-muted)",
                    fontWeight: 400,
                  }}
                >
                  · {activeTag.items.length} items
                </span>
              </h2>
              <ul
                style={{
                  listStyle: "none",
                  padding: 0,
                  margin: 0,
                  display: "grid",
                  gap: 10,
                }}
              >
                {activeTag.items.map((it) => {
                  const href =
                    it.kind === "note" ? `/notes?id=${it.id}` : `/docs/edit?id=${it.id}`;
                  return (
                    <li
                      key={`${it.kind}:${it.id}`}
                      className="card"
                      style={{ padding: 12 }}
                    >
                      <Link
                        href={href}
                        style={{
                          color: "var(--text)",
                          textDecoration: "none",
                          fontWeight: 600,
                        }}
                      >
                        {it.kind === "doc" ? "📄" : "🗒️"} {it.title}
                      </Link>
                      {it.snippet && (
                        <div
                          style={{
                            marginTop: 4,
                            fontSize: 13,
                            color: "var(--text-muted)",
                          }}
                        >
                          …{it.snippet}…
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </section>
      </main>
    </>
  );
}

export default function TagsPage() {
  return (
    <Suspense fallback={null}>
      <TagsInner />
    </Suspense>
  );
}

function TagCloud({ tags }: { tags: TagHit[] }) {
  if (tags.length === 0)
    return (
      <div className="empty-state">
        No tags yet — add <code>#tagname</code> in any note or doc.
      </div>
    );
  const max = Math.max(...tags.map((t) => t.items.length));
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
      {tags.map((t) => {
        const scale = 0.9 + (t.items.length / max) * 0.9;
        return (
          <Link
            key={t.tag}
            href={`/tags?tag=${encodeURIComponent(t.tag)}`}
            style={{
              fontSize: `${scale}rem`,
              padding: "4px 12px",
              borderRadius: 999,
              background: "var(--accent-weak)",
              color: "var(--accent)",
              textDecoration: "none",
              lineHeight: 1.4,
            }}
          >
            #{t.tag}
            <span
              style={{ marginLeft: 6, fontSize: "0.75em", opacity: 0.7 }}
            >
              {t.items.length}
            </span>
          </Link>
        );
      })}
    </div>
  );
}

function snippet(body: string, tag: string): string {
  const re = new RegExp(`#${escapeRe(tag)}`, "i");
  const m = body.match(re);
  if (!m || m.index === undefined) return body.slice(0, 120).replace(/\s+/g, " ");
  const from = Math.max(0, m.index - 50);
  const to = Math.min(body.length, m.index + m[0].length + 70);
  return body.slice(from, to).replace(/\s+/g, " ").trim();
}

function escapeRe(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
