"use client";

import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { useStore } from "@/lib/store";
import type { Template } from "@/lib/types";

type Target = Template["target"];

export default function TemplatesPage() {
  const { spaceData, upsertTemplate, deleteTemplate } = useStore();
  const [tab, setTab] = useState<Target>("doc");
  const [selected, setSelected] = useState<string | null>(null);

  const list = useMemo(
    () => spaceData.templates.filter((t) => t.target === tab),
    [spaceData.templates, tab],
  );
  const active = list.find((t) => t.id === selected) ?? list[0] ?? null;

  const create = () => {
    const t = upsertTemplate({
      name: "Untitled template",
      target: tab,
      body: tab === "daily" ? "# {{date}}\n\n- " : "",
    });
    setSelected(t.id);
  };

  const patch = (p: Partial<Template>) => {
    if (!active) return;
    upsertTemplate({ ...p, id: active.id });
  };

  return (
    <>
      <AppHeader
        title="Templates"
        color="#7c3aed"
        backHref="/"
        subtitle={
          <span>
            Built-ins and your own reusable starting points. Use{" "}
            <code>&#123;&#123;date&#125;&#125;</code>,{" "}
            <code>&#123;&#123;time&#125;&#125;</code>, or{" "}
            <code>&#123;&#123;cursor&#125;&#125;</code> as placeholders.
          </span>
        }
        actions={
          <button className="btn primary" onClick={create}>
            + New
          </button>
        }
      />
      <main
        style={{
          display: "grid",
          gridTemplateColumns: "260px 320px 1fr",
          minHeight: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
        className="templates-main"
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            padding: "1rem",
            display: "flex",
            flexDirection: "column",
            gap: 6,
          }}
        >
          <SectionLink active={tab === "doc"} onClick={() => setTab("doc")}>
            📄 Doc templates
          </SectionLink>
          <SectionLink active={tab === "note"} onClick={() => setTab("note")}>
            🗒️ Note templates
          </SectionLink>
          <SectionLink active={tab === "daily"} onClick={() => setTab("daily")}>
            📅 Daily templates
          </SectionLink>
        </aside>

        <section
          style={{
            borderRight: "1px solid var(--border)",
            padding: "0.5rem",
            overflow: "auto",
          }}
        >
          {list.length === 0 && (
            <div className="empty-state">No templates yet.</div>
          )}
          {list.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSelected(t.id)}
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                padding: "10px 12px",
                borderRadius: 8,
                border: "1px solid transparent",
                background:
                  active?.id === t.id
                    ? "var(--accent-weak)"
                    : "transparent",
                color: "inherit",
                cursor: "pointer",
                marginBottom: 2,
              }}
            >
              <div
                style={{
                  fontWeight: 600,
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                {t.builtIn && (
                  <span
                    style={{
                      fontSize: 10,
                      padding: "0 6px",
                      borderRadius: 999,
                      background: "var(--surface-alt)",
                      color: "var(--text-muted)",
                    }}
                  >
                    built-in
                  </span>
                )}
                {t.name}
              </div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                {(t.tags ?? []).map((x) => `#${x}`).join(" ") || "—"}
              </div>
            </button>
          ))}
        </section>

        <section style={{ padding: "1.25rem", overflow: "auto" }}>
          {!active ? (
            <div className="empty-state">Pick a template to edit.</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <input
                value={active.name}
                onChange={(e) => patch({ name: e.target.value })}
                placeholder="Template name"
                style={{ fontSize: 20, fontWeight: 600 }}
              />
              <input
                value={active.titlePattern ?? ""}
                onChange={(e) => patch({ titlePattern: e.target.value })}
                placeholder="Title pattern (optional) — e.g. {{date}} — Meeting"
              />
              <input
                value={(active.tags ?? []).join(" ")}
                onChange={(e) =>
                  patch({
                    tags: e.target.value
                      .split(/\s+/)
                      .map((s) => s.replace(/^#/, "").trim())
                      .filter(Boolean),
                  })
                }
                placeholder="Tags (space-separated)"
              />
              <textarea
                value={active.body}
                onChange={(e) => patch({ body: e.target.value })}
                placeholder="Template body…"
                style={{
                  minHeight: 360,
                  fontFamily:
                    "ui-monospace, SFMono-Regular, Menlo, monospace",
                  fontSize: 14,
                }}
              />
              {!active.builtIn && (
                <div>
                  <button
                    type="button"
                    className="btn"
                    style={{ color: "#dc2626" }}
                    onClick={() => {
                      deleteTemplate(active.id);
                      setSelected(null);
                    }}
                  >
                    Delete template
                  </button>
                </div>
              )}
            </div>
          )}
        </section>
      </main>
      <style jsx>{`
        @media (max-width: 1100px) {
          .templates-main {
            grid-template-columns: 220px 1fr !important;
          }
          .templates-main > section:nth-child(3) {
            display: none;
          }
        }
        @media (max-width: 900px) {
          .templates-main {
            grid-template-columns: 1fr !important;
          }
        }
      `}</style>
    </>
  );
}

function SectionLink({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      style={{
        textAlign: "left",
        padding: "8px 10px",
        borderRadius: 8,
        border: "1px solid transparent",
        background: active ? "var(--accent-weak)" : "transparent",
        color: active ? "var(--accent)" : "inherit",
        cursor: "pointer",
        fontWeight: active ? 600 : 500,
      }}
    >
      {children}
    </button>
  );
}
