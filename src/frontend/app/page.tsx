"use client";

import Link from "next/link";
import { useMemo } from "react";
import { APPS } from "@/lib/apps";
import { useStore } from "@/lib/store";

function formatDate(ts: number): string {
  try {
    return new Date(ts).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return "";
  }
}

export default function HomePage() {
  const { activeSpace, spaceData, ready } = useStore();

  const counts = useMemo(
    () => ({
      docs: spaceData.docs.length,
      sheets: spaceData.sheets.length,
      slides: spaceData.decks.length,
      mail: spaceData.mail.filter((m) => m.folder === "inbox").length,
      drive: spaceData.drive.length,
      calendar: spaceData.events.length,
      notes: spaceData.notes.length,
    }),
    [spaceData]
  );

  const upcoming = useMemo(() => {
    const now = Date.now();
    return [...spaceData.events]
      .filter((e) => new Date(e.end).getTime() >= now)
      .sort(
        (a, b) => new Date(a.start).getTime() - new Date(b.start).getTime()
      )
      .slice(0, 3);
  }, [spaceData.events]);

  const recentDocs = useMemo(
    () =>
      [...spaceData.docs]
        .sort((a, b) => b.updatedAt - a.updatedAt)
        .slice(0, 3),
    [spaceData.docs]
  );

  return (
    <main
      style={{
        maxWidth: 1100,
        margin: "0 auto",
        padding: "2.5rem 1.5rem 4rem",
      }}
    >
      <section style={{ marginBottom: "2rem" }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            marginBottom: 4,
          }}
        >
          <div
            style={{
              width: 44,
              height: 44,
              borderRadius: 12,
              background: activeSpace.color,
              color: "#fff",
              display: "grid",
              placeItems: "center",
              fontSize: 22,
            }}
          >
            {activeSpace.emoji}
          </div>
          <div>
            <div
              style={{
                fontSize: 12,
                color: "var(--text-muted)",
                textTransform: "uppercase",
                letterSpacing: 0.6,
              }}
            >
              Space
            </div>
            <h1 style={{ margin: 0, fontSize: "1.75rem", fontWeight: 600 }}>
              {activeSpace.name}
            </h1>
          </div>
        </div>
        <p className="muted" style={{ maxWidth: 620, marginTop: 8 }}>
          Your all-in-one workspace. Pick an app below to jump in, or review
          what&rsquo;s new in this space.
        </p>
      </section>

      <section style={{ marginBottom: "2.5rem" }}>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(160px, 1fr))",
            gap: 16,
          }}
        >
          {APPS.map((app) => {
            const count = counts[app.id as keyof typeof counts] ?? 0;
            return (
              <Link
                key={app.id}
                href={app.href}
                className="app-tile"
                style={{
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                  padding: "18px 16px",
                  borderRadius: 16,
                  border: "1px solid var(--border)",
                  background: "var(--surface)",
                  color: "var(--text)",
                  textDecoration: "none",
                  transition:
                    "transform 0.12s ease, box-shadow 0.15s ease, border-color 0.15s ease",
                  minHeight: 132,
                  position: "relative",
                  overflow: "hidden",
                }}
              >
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 14,
                    background: `${app.color}1f`,
                    color: app.color,
                    display: "grid",
                    placeItems: "center",
                  }}
                >
                  {app.icon}
                </div>
                <div>
                  <div style={{ fontWeight: 600, fontSize: "1rem" }}>
                    {app.name}
                  </div>
                  <div
                    style={{
                      fontSize: 12,
                      color: "var(--text-muted)",
                      lineHeight: 1.35,
                    }}
                  >
                    {app.description}
                  </div>
                </div>
                <span
                  style={{
                    position: "absolute",
                    top: 14,
                    right: 14,
                    fontSize: 11,
                    color: "var(--text-muted)",
                    background: "var(--bg-elev-2)",
                    padding: "2px 8px",
                    borderRadius: 999,
                    border: "1px solid var(--border)",
                  }}
                >
                  {ready ? count : "—"}
                </span>
              </Link>
            );
          })}
        </div>
        <style jsx>{`
          :global(.app-tile:hover) {
            transform: translateY(-2px);
            border-color: var(--border-strong);
            box-shadow: var(--shadow-md);
          }
        `}</style>
      </section>

      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
          gap: 16,
        }}
      >
        <div className="card">
          <div className="spread">
            <h3 style={{ margin: 0 }}>Upcoming</h3>
            <Link href="/calendar" style={{ fontSize: 13 }}>
              Open calendar →
            </Link>
          </div>
          <div className="stack" style={{ marginTop: 12 }}>
            {upcoming.length === 0 ? (
              <div className="muted" style={{ padding: "0.5rem 0" }}>
                Nothing scheduled.
              </div>
            ) : (
              upcoming.map((e) => (
                <div key={e.id} className="row" style={{ gap: 10 }}>
                  <span
                    aria-hidden
                    style={{
                      width: 8,
                      height: 8,
                      borderRadius: 999,
                      background: e.color,
                      display: "inline-block",
                    }}
                  />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div
                      style={{
                        fontWeight: 500,
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                    >
                      {e.title}
                    </div>
                    <div
                      style={{ fontSize: 12, color: "var(--text-muted)" }}
                    >
                      {formatDate(new Date(e.start).getTime())}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card">
          <div className="spread">
            <h3 style={{ margin: 0 }}>Recent docs</h3>
            <Link href="/docs" style={{ fontSize: 13 }}>
              Open docs →
            </Link>
          </div>
          <div className="stack" style={{ marginTop: 12 }}>
            {recentDocs.length === 0 ? (
              <div className="muted" style={{ padding: "0.5rem 0" }}>
                No docs yet.
              </div>
            ) : (
              recentDocs.map((d) => (
                <Link
                  key={d.id}
                  href={`/docs/edit?id=${d.id}`}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "6px 0",
                    borderBottom: "1px solid var(--border)",
                    color: "var(--text)",
                    textDecoration: "none",
                  }}
                >
                  <span
                    style={{
                      fontWeight: 500,
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      marginRight: 10,
                    }}
                  >
                    {d.title}
                  </span>
                  <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    {formatDate(d.updatedAt)}
                  </span>
                </Link>
              ))
            )}
          </div>
        </div>
      </section>
    </main>
  );
}
