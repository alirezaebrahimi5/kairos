"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { PlusIcon, SearchIcon, TrashIcon } from "@/components/Icons";
import { TemplatePicker } from "@/components/TemplatePicker";
import { renderTemplate, renderTitle } from "@/lib/templates";

export default function DocsPage() {
  const router = useRouter();
  const { spaceData, upsertDoc, deleteDoc } = useStore();
  const app = getApp("docs")!;
  const [q, setQ] = useState("");
  const [picking, setPicking] = useState(false);

  const docs = useMemo(() => {
    const list = [...spaceData.docs].sort((a, b) => b.updatedAt - a.updatedAt);
    if (!q.trim()) return list;
    const needle = q.toLowerCase();
    return list.filter(
      (d) =>
        d.title.toLowerCase().includes(needle) ||
        d.content.toLowerCase().includes(needle)
    );
  }, [spaceData.docs, q]);

  return (
    <>
      <AppHeader
        title="Docs"
        icon={app.icon}
        color={app.color}
        actions={
          <button
            type="button"
            className="btn primary"
            onClick={() => setPicking(true)}
          >
            <PlusIcon width={16} height={16} />
            New doc
          </button>
        }
      />
      <TemplatePicker
        target="doc"
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(tpl) => {
          setPicking(false);
          const d = upsertDoc({
            title: tpl
              ? renderTitle(tpl, { title: "Untitled document" }) ||
                "Untitled document"
              : "Untitled document",
            content: tpl ? renderTemplate(tpl.body) : "",
          });
          router.push(`/docs/edit?id=${d.id}`);
        }}
      />
      <main
        style={{ maxWidth: 1100, margin: "0 auto", padding: "1.5rem" }}
      >
        <div
          style={{
            position: "relative",
            marginBottom: "1rem",
            maxWidth: 360,
          }}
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
            placeholder="Search docs…"
            style={{ width: "100%", paddingLeft: 36 }}
          />
        </div>
        {docs.length === 0 ? (
          <div className="empty-state">
            {q ? "No docs match your search." : "No docs yet — create your first one."}
          </div>
        ) : (
          <ul
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
              gap: 12,
              listStyle: "none",
              padding: 0,
              margin: 0,
            }}
          >
            {docs.map((d) => (
              <li key={d.id}>
                <div
                  className="card"
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                    height: "100%",
                    position: "relative",
                  }}
                >
                  <Link
                    href={`/docs/edit?id=${d.id}`}
                    style={{
                      color: "var(--text)",
                      textDecoration: "none",
                      display: "block",
                    }}
                  >
                    <div
                      style={{
                        width: "100%",
                        height: 90,
                        background: "var(--bg-elev-2)",
                        border: "1px solid var(--border)",
                        borderRadius: 10,
                        padding: 10,
                        fontSize: 11,
                        color: "var(--text-muted)",
                        overflow: "hidden",
                        whiteSpace: "pre-wrap",
                        lineHeight: 1.4,
                      }}
                    >
                      {d.content.slice(0, 240) || "(empty document)"}
                    </div>
                    <div style={{ fontWeight: 600, marginTop: 10 }}>
                      {d.title || "Untitled"}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                      Edited {new Date(d.updatedAt).toLocaleString()}
                    </div>
                  </Link>
                  <button
                    className="btn icon"
                    aria-label="Delete"
                    title="Delete"
                    onClick={() => {
                      if (confirm(`Delete "${d.title}"?`)) deleteDoc(d.id);
                    }}
                    style={{ position: "absolute", top: 8, right: 8 }}
                  >
                    <TrashIcon width={16} height={16} />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>
    </>
  );
}
