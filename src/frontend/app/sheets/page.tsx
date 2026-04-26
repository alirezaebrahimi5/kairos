"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { PlusIcon, SearchIcon, TrashIcon } from "@/components/Icons";

export default function SheetsListPage() {
  const router = useRouter();
  const { spaceData, upsertSheet, deleteSheet } = useStore();
  const app = getApp("sheets")!;
  const [q, setQ] = useState("");

  const sheets = useMemo(() => {
    const list = [...spaceData.sheets].sort(
      (a, b) => b.updatedAt - a.updatedAt
    );
    if (!q.trim()) return list;
    return list.filter((s) =>
      s.title.toLowerCase().includes(q.toLowerCase())
    );
  }, [spaceData.sheets, q]);

  return (
    <>
      <AppHeader
        title="Sheets"
        icon={app.icon}
        color={app.color}
        actions={
          <button
            type="button"
            className="btn primary"
            onClick={() => {
              const s = upsertSheet({
                title: "Untitled sheet",
                rows: 20,
                cols: 8,
                cells: {},
              });
              router.push(`/sheets/edit?id=${s.id}`);
            }}
          >
            <PlusIcon width={16} height={16} /> New sheet
          </button>
        }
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
            placeholder="Search sheets…"
            style={{ width: "100%", paddingLeft: 36 }}
          />
        </div>
        {sheets.length === 0 ? (
          <div className="empty-state">
            {q ? "No sheets match your search." : "No sheets yet."}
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
            {sheets.map((s) => (
              <li key={s.id}>
                <div
                  className="card"
                  style={{ position: "relative", height: "100%" }}
                >
                  <Link
                    href={`/sheets/edit?id=${s.id}`}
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
                        borderRadius: 10,
                        border: "1px solid var(--border)",
                        background:
                          "repeating-linear-gradient(to right, transparent 0, transparent 39px, var(--border) 39px, var(--border) 40px), repeating-linear-gradient(to bottom, transparent 0, transparent 19px, var(--border) 19px, var(--border) 20px)",
                        backgroundColor: "var(--bg-elev-2)",
                      }}
                    />
                    <div style={{ fontWeight: 600, marginTop: 10 }}>
                      {s.title}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                      {s.rows} rows × {s.cols} cols · edited{" "}
                      {new Date(s.updatedAt).toLocaleDateString()}
                    </div>
                  </Link>
                  <button
                    className="btn icon"
                    aria-label="Delete"
                    onClick={() => {
                      if (confirm(`Delete "${s.title}"?`)) deleteSheet(s.id);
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
