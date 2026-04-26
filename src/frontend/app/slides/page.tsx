"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { PlusIcon, SearchIcon, TrashIcon } from "@/components/Icons";

export default function SlidesListPage() {
  const router = useRouter();
  const { spaceData, upsertDeck, deleteDeck } = useStore();
  const app = getApp("slides")!;
  const [q, setQ] = useState("");

  const decks = useMemo(() => {
    const list = [...spaceData.decks].sort(
      (a, b) => b.updatedAt - a.updatedAt
    );
    if (!q.trim()) return list;
    return list.filter((d) =>
      d.title.toLowerCase().includes(q.toLowerCase())
    );
  }, [spaceData.decks, q]);

  return (
    <>
      <AppHeader
        title="Slides"
        icon={app.icon}
        color={app.color}
        actions={
          <button
            className="btn primary"
            type="button"
            onClick={() => {
              const d = upsertDeck({
                title: "Untitled presentation",
              });
              router.push(`/slides/edit?id=${d.id}`);
            }}
          >
            <PlusIcon width={16} height={16} /> New deck
          </button>
        }
      />
      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "1.5rem" }}>
        <div
          style={{ position: "relative", maxWidth: 360, marginBottom: "1rem" }}
        >
          <SearchIcon
            style={{
              position: "absolute",
              top: "50%",
              left: 10,
              transform: "translateY(-50%)",
              color: "var(--text-muted)",
            }}
          />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search presentations…"
            style={{ width: "100%", paddingLeft: 36 }}
          />
        </div>
        {decks.length === 0 ? (
          <div className="empty-state">
            {q ? "No decks match your search." : "No presentations yet."}
          </div>
        ) : (
          <ul
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))",
              gap: 12,
              listStyle: "none",
              padding: 0,
              margin: 0,
            }}
          >
            {decks.map((d) => {
              const first = d.slides[0];
              return (
                <li key={d.id}>
                  <div className="card" style={{ position: "relative" }}>
                    <Link
                      href={`/slides/edit?id=${d.id}`}
                      style={{
                        color: "var(--text)",
                        textDecoration: "none",
                        display: "block",
                      }}
                    >
                      <div
                        style={{
                          aspectRatio: "16 / 9",
                          borderRadius: 10,
                          background: first?.background ?? "#1a73e8",
                          color: "#fff",
                          padding: 14,
                          display: "flex",
                          flexDirection: "column",
                          justifyContent: "center",
                        }}
                      >
                        <div style={{ fontWeight: 700 }}>
                          {first?.title ?? "Untitled"}
                        </div>
                        <div style={{ fontSize: 12, opacity: 0.8 }}>
                          {first?.body ?? ""}
                        </div>
                      </div>
                      <div style={{ fontWeight: 600, marginTop: 10 }}>
                        {d.title}
                      </div>
                      <div
                        style={{
                          fontSize: 12,
                          color: "var(--text-muted)",
                        }}
                      >
                        {d.slides.length} slide{d.slides.length === 1 ? "" : "s"} ·
                        edited {new Date(d.updatedAt).toLocaleDateString()}
                      </div>
                    </Link>
                    <button
                      className="btn icon"
                      aria-label="Delete"
                      onClick={() => {
                        if (confirm(`Delete "${d.title}"?`)) deleteDeck(d.id);
                      }}
                      style={{ position: "absolute", top: 8, right: 8 }}
                    >
                      <TrashIcon width={16} height={16} />
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </main>
    </>
  );
}
