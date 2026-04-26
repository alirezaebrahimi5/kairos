"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useStore } from "@/lib/store";
import { filterByTarget } from "@/lib/templates";
import type { Template } from "@/lib/types";

/**
 * A small modal that lets the user pick a template for a given target
 * (doc / note / daily). Invokes `onPick` with the chosen template (or null
 * when the user picks "Blank").
 */
export function TemplatePicker({
  target,
  open,
  onPick,
  onClose,
  allowBlank = true,
}: {
  target: Template["target"];
  open: boolean;
  onPick: (tpl: Template | null) => void;
  onClose: () => void;
  allowBlank?: boolean;
}) {
  const { spaceData } = useStore();
  const templates = useMemo(
    () => filterByTarget(spaceData.templates, target),
    [spaceData.templates, target],
  );
  const [q, setQ] = useState("");
  const [idx, setIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setQ("");
    setIdx(0);
    const t = setTimeout(() => inputRef.current?.focus(), 10);
    return () => clearTimeout(t);
  }, [open]);

  const items = useMemo(() => {
    const n = q.trim().toLowerCase();
    const base = n
      ? templates.filter(
          (t) =>
            t.name.toLowerCase().includes(n) ||
            (t.tags ?? []).some((tag) => tag.toLowerCase().includes(n)),
        )
      : templates;
    return allowBlank
      ? [{ blank: true } as { blank: true } | Template, ...base]
      : base;
  }, [templates, q, allowBlank]);

  if (!open) return null;

  const select = (it: Template | { blank: true }) => {
    onPick("blank" in it ? null : it);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setIdx((i) => Math.min(i + 1, items.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setIdx((i) => Math.max(i - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (items[idx]) select(items[idx]);
    } else if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    }
  };

  return (
    <div
      onMouseDown={onClose}
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,.45)",
        zIndex: 1200,
        display: "grid",
        placeItems: "start center",
        paddingTop: "12vh",
      }}
    >
      <div
        onMouseDown={(e) => e.stopPropagation()}
        style={{
          width: "min(620px, calc(100% - 32px))",
          background: "var(--surface)",
          border: "1px solid var(--border)",
          borderRadius: 14,
          boxShadow: "0 24px 60px rgba(0,0,0,.35)",
          overflow: "hidden",
        }}
      >
        <div style={{ padding: "14px 16px", borderBottom: "1px solid var(--border)" }}>
          <div
            style={{
              fontSize: 11,
              letterSpacing: 0.6,
              textTransform: "uppercase",
              color: "var(--text-muted)",
              marginBottom: 4,
            }}
          >
            New from template · {target}
          </div>
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setIdx(0);
            }}
            onKeyDown={onKeyDown}
            placeholder="Search templates…"
            style={{
              width: "100%",
              border: "none",
              outline: "none",
              background: "transparent",
              fontSize: 18,
              color: "var(--text)",
            }}
          />
        </div>
        <div
          style={{
            maxHeight: "55vh",
            overflow: "auto",
            padding: 6,
          }}
        >
          {items.length === 0 && (
            <div
              style={{
                padding: "20px 16px",
                color: "var(--text-muted)",
                textAlign: "center",
              }}
            >
              No templates.{" "}
              <a href="/templates" style={{ color: "var(--accent)" }}>
                Create one
              </a>
              .
            </div>
          )}
          {items.map((it, i) => {
            const active = i === idx;
            if ("blank" in it) {
              return (
                <button
                  key="blank"
                  type="button"
                  onMouseEnter={() => setIdx(i)}
                  onClick={() => select(it)}
                  style={rowStyle(active)}
                >
                  <div style={{ fontSize: 18 }}>⭘</div>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600 }}>Blank</div>
                    <div
                      style={{
                        fontSize: 12,
                        color: "var(--text-muted)",
                      }}
                    >
                      Start from an empty page
                    </div>
                  </div>
                  {active && <div style={enterHint}>↵</div>}
                </button>
              );
            }
            const t = it;
            return (
              <button
                key={t.id}
                type="button"
                onMouseEnter={() => setIdx(i)}
                onClick={() => select(t)}
                style={rowStyle(active)}
              >
                <div style={{ fontSize: 18 }}>{t.builtIn ? "✨" : "📐"}</div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontWeight: 600 }}>{t.name}</div>
                  <div
                    style={{
                      fontSize: 12,
                      color: "var(--text-muted)",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {(t.tags ?? []).map((x) => `#${x}`).join(" ")}{" "}
                    {t.titlePattern ? ` · ${t.titlePattern}` : null}
                  </div>
                </div>
                {active && <div style={enterHint}>↵</div>}
              </button>
            );
          })}
        </div>
        <div
          style={{
            padding: "8px 14px",
            fontSize: 11,
            color: "var(--text-muted)",
            borderTop: "1px solid var(--border)",
            display: "flex",
            justifyContent: "space-between",
          }}
        >
          <span>↑↓ navigate · ↵ pick · esc close</span>
          <a href="/templates" style={{ color: "var(--accent)" }}>
            Manage templates →
          </a>
        </div>
      </div>
    </div>
  );
}

const rowStyle = (active: boolean): React.CSSProperties => ({
  display: "flex",
  alignItems: "center",
  gap: 12,
  width: "100%",
  padding: "10px 12px",
  border: "none",
  borderRadius: 10,
  background: active ? "var(--accent-weak)" : "transparent",
  color: "inherit",
  cursor: "pointer",
  textAlign: "left" as const,
});

const enterHint: React.CSSProperties = {
  fontSize: 11,
  color: "var(--accent)",
  border: "1px solid var(--accent)",
  padding: "1px 6px",
  borderRadius: 4,
};
