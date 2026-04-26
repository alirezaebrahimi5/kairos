"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { PlusIcon, TrashIcon } from "@/components/Icons";
import { evaluateSheet, isErrorValue } from "@/lib/sheetFormulas";

function colLabel(i: number): string {
  let n = i;
  let out = "";
  do {
    out = String.fromCharCode(65 + (n % 26)) + out;
    n = Math.floor(n / 26) - 1;
  } while (n >= 0);
  return out;
}

function SheetEditorInner() {
  const params = useSearchParams();
  const id = params.get("id") ?? "";
  const router = useRouter();
  const { spaceData, upsertSheet, deleteSheet, ready } = useStore();
  const app = getApp("sheets")!;

  const sheet = useMemo(
    () => spaceData.sheets.find((s) => s.id === id),
    [spaceData.sheets, id]
  );

  const [title, setTitle] = useState(sheet?.title ?? "");
  const [cells, setCells] = useState<Record<string, string>>(
    sheet?.cells ?? {}
  );
  const [rows, setRows] = useState(sheet?.rows ?? 20);
  const [cols, setCols] = useState(sheet?.cols ?? 8);
  const [editing, setEditing] = useState<string | null>(null);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const loadedRef = useRef(false);

  const evaluated = useMemo(() => evaluateSheet(cells), [cells]);

  useEffect(() => {
    if (sheet && !loadedRef.current) {
      setTitle(sheet.title);
      setCells(sheet.cells);
      setRows(sheet.rows);
      setCols(sheet.cols);
      loadedRef.current = true;
    }
  }, [sheet]);

  useEffect(() => {
    if (!loadedRef.current || !sheet) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      upsertSheet({ id: sheet.id, title, cells, rows, cols });
    }, 400);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [title, cells, rows, cols, sheet, upsertSheet]);

  useEffect(() => {
    if (ready && !sheet) router.replace("/sheets");
  }, [ready, sheet, router]);

  if (!sheet) {
    return (
      <main style={{ padding: "2rem", textAlign: "center" }}>
        <p className="muted">Loading…</p>
      </main>
    );
  }

  return (
    <>
      <AppHeader
        title={title || "Untitled sheet"}
        icon={app.icon}
        color={app.color}
        backHref="/sheets"
        actions={
          <>
            <button
              className="btn"
              type="button"
              onClick={() => setRows((r) => r + 5)}
              title="Add 5 rows"
            >
              <PlusIcon width={16} height={16} /> Rows
            </button>
            <button
              className="btn"
              type="button"
              onClick={() => setCols((c) => c + 2)}
              title="Add 2 cols"
            >
              <PlusIcon width={16} height={16} /> Cols
            </button>
            <button
              className="btn danger"
              type="button"
              onClick={() => {
                if (confirm(`Delete "${sheet.title}"?`)) {
                  deleteSheet(sheet.id);
                  router.replace("/sheets");
                }
              }}
            >
              <TrashIcon width={16} height={16} /> Delete
            </button>
          </>
        }
      />
      <main style={{ padding: "1rem 1.5rem" }}>
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Untitled sheet"
          style={{
            border: "none",
            background: "transparent",
            fontSize: "1.25rem",
            fontWeight: 600,
            padding: "0 0 0.75rem",
          }}
        />
        <div
          style={{
            border: "1px solid var(--border)",
            borderRadius: 10,
            overflow: "auto",
            background: "var(--surface)",
          }}
        >
          <table
            style={{
              borderCollapse: "collapse",
              tableLayout: "fixed",
              fontSize: 13,
              minWidth: cols * 120 + 48,
            }}
          >
            <thead>
              <tr>
                <th
                  style={{
                    width: 40,
                    background: "var(--bg-elev-2)",
                    position: "sticky",
                    left: 0,
                    top: 0,
                    zIndex: 2,
                    borderRight: "1px solid var(--border)",
                    borderBottom: "1px solid var(--border)",
                  }}
                />
                {Array.from({ length: cols }).map((_, c) => (
                  <th
                    key={c}
                    style={{
                      width: 120,
                      minWidth: 120,
                      padding: "6px 8px",
                      background: "var(--bg-elev-2)",
                      color: "var(--text-muted)",
                      fontWeight: 500,
                      borderRight: "1px solid var(--border)",
                      borderBottom: "1px solid var(--border)",
                      position: "sticky",
                      top: 0,
                    }}
                  >
                    {colLabel(c)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: rows }).map((_, r) => (
                <tr key={r}>
                  <td
                    style={{
                      width: 40,
                      padding: "6px 8px",
                      textAlign: "center",
                      background: "var(--bg-elev-2)",
                      color: "var(--text-muted)",
                      borderRight: "1px solid var(--border)",
                      borderBottom: "1px solid var(--border)",
                      position: "sticky",
                      left: 0,
                    }}
                  >
                    {r + 1}
                  </td>
                  {Array.from({ length: cols }).map((_, c) => {
                    const key = `${r},${c}`;
                    const isEditing = editing === key;
                    const raw = cells[key] ?? "";
                    const isFormula = raw.startsWith("=");
                    const display = isFormula ? evaluated[key] ?? "" : raw;
                    const errored = isFormula && isErrorValue(display);
                    const isNumber =
                      !isFormula
                        ? raw !== "" && Number.isFinite(Number(raw))
                        : !errored && Number.isFinite(Number(display));
                    return (
                      <td
                        key={c}
                        onClick={() => setEditing(key)}
                        title={isFormula ? raw : undefined}
                        style={{
                          padding: 0,
                          borderRight: "1px solid var(--border)",
                          borderBottom: "1px solid var(--border)",
                          background: isEditing
                            ? "var(--accent-weak)"
                            : "transparent",
                          minWidth: 120,
                          height: 32,
                        }}
                      >
                        {isEditing ? (
                          <input
                            autoFocus
                            value={raw}
                            onChange={(e) =>
                              setCells((prev) => ({
                                ...prev,
                                [key]: e.target.value,
                              }))
                            }
                            onBlur={() => setEditing(null)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === "Tab") {
                                e.preventDefault();
                                setEditing(null);
                              }
                            }}
                            style={{
                              width: "100%",
                              height: "100%",
                              border: "2px solid var(--accent)",
                              borderRadius: 0,
                              padding: "2px 6px",
                              background: "var(--surface)",
                              fontFamily: isFormula
                                ? "ui-monospace, SFMono-Regular, Menlo, monospace"
                                : undefined,
                            }}
                          />
                        ) : (
                          <div
                            style={{
                              padding: "6px 8px",
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              textAlign: isNumber ? "right" : "left",
                              color: errored ? "var(--danger, #c5221f)" : undefined,
                              fontFamily: errored
                                ? "ui-monospace, SFMono-Regular, Menlo, monospace"
                                : undefined,
                            }}
                          >
                            {display}
                          </div>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </>
  );
}

export default function SheetEditorPage() {
  return (
    <Suspense
      fallback={
        <main style={{ padding: "2rem", textAlign: "center" }}>
          <p className="muted">Loading…</p>
        </main>
      }
    >
      <SheetEditorInner />
    </Suspense>
  );
}
