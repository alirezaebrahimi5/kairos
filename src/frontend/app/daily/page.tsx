"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { useStore } from "@/lib/store";
import { Markdown } from "@/components/Markdown";
import { Backlinks } from "@/components/Backlinks";
import { useLinkIndex } from "@/lib/useLinkIndex";
import { ChevronLeftIcon, ChevronRightIcon } from "@/components/Icons";
import { renderTemplate } from "@/lib/templates";
import { SlashEditor } from "@/components/SlashEditor";

const DAILY_TAG = "daily";

function toDateKey(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function parseDateKey(key: string): Date {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, (m || 1) - 1, d || 1);
}

function friendly(d: Date): string {
  const today = toDateKey(new Date());
  const yest = toDateKey(new Date(Date.now() - 86400000));
  const tmrw = toDateKey(new Date(Date.now() + 86400000));
  const key = toDateKey(d);
  if (key === today) return "Today";
  if (key === yest) return "Yesterday";
  if (key === tmrw) return "Tomorrow";
  return d.toLocaleDateString(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function fallbackTemplate(date: Date): string {
  const pretty = date.toLocaleDateString(undefined, {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });
  return `# ${pretty}

## 🎯 Focus for today
- 

## 📝 Notes


## ✅ Accomplishments
- 

## 🔗 Links
- 
`;
}

/**
 * A journal-style view that materializes exactly one note per calendar day,
 * auto-created on first visit. Titles follow the ISO format YYYY-MM-DD so they
 * are sortable + addressable via `[[2026-04-24]]` wiki-links from anywhere.
 *
 * The page also doubles as a navigator (prev/next day, today, calendar-picker)
 * and pre-populates a template on first creation.
 */
export default function DailyNotesPage() {
  const router = useRouter();
  const { spaceData, upsertNote, deleteNote, activeSpace } = useStore();
  const index = useLinkIndex();

  const [dateKey, setDateKey] = useState<string>(() => toDateKey(new Date()));
  const current = useMemo(() => parseDateKey(dateKey), [dateKey]);

  const dailyTemplate = useMemo(() => {
    const first = spaceData.templates.find((t) => t.target === "daily");
    return first?.body ?? null;
  }, [spaceData.templates]);

  const defaultTemplate = useCallback(
    (date: Date): string =>
      dailyTemplate
        ? renderTemplate(dailyTemplate, { date })
        : fallbackTemplate(date),
    [dailyTemplate],
  );

  const existing = useMemo(
    () => spaceData.notes.find((n) => n.title === dateKey),
    [spaceData.notes, dateKey],
  );

  const [body, setBody] = useState<string>(existing?.body ?? "");
  const initializedRef = useRef(false);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastDayRef = useRef<string | null>(null);
  const activeIdRef = useRef<string | null>(existing?.id ?? null);

  useEffect(() => {
    if (lastDayRef.current !== dateKey) {
      if (existing) {
        setBody(existing.body);
        activeIdRef.current = existing.id;
      } else {
        setBody(defaultTemplate(current));
        activeIdRef.current = null;
      }
      lastDayRef.current = dateKey;
      initializedRef.current = true;
    }
  }, [dateKey, existing, current, defaultTemplate]);

  useEffect(() => {
    if (!initializedRef.current) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      if (activeIdRef.current) {
        upsertNote({ id: activeIdRef.current, body });
      } else if (body.trim() && body !== defaultTemplate(current)) {
        const tags = existing?.tags ?? [DAILY_TAG];
        const n = upsertNote({ title: dateKey, body, tags });
        activeIdRef.current = n.id;
      }
    }, 500);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [body, current, dateKey, existing, upsertNote, defaultTemplate]);

  const shift = useCallback(
    (days: number) => {
      const d = parseDateKey(dateKey);
      d.setDate(d.getDate() + days);
      setDateKey(toDateKey(d));
    },
    [dateKey],
  );

  const goToday = useCallback(() => setDateKey(toDateKey(new Date())), []);

  const onCreateFromLink = useCallback(
    (t: string) => {
      const n = upsertNote({ title: t, body: "", tags: [] });
      router.push(`/notes?id=${n.id}`);
    },
    [upsertNote, router],
  );

  const dailyNotes = useMemo(
    () =>
      spaceData.notes
        .filter((n) => /^\d{4}-\d{2}-\d{2}$/.test(n.title))
        .sort((a, b) => (a.title < b.title ? 1 : -1)),
    [spaceData.notes],
  );

  return (
    <>
      <AppHeader
        title="Daily"
        color="#0f9d58"
        backHref="/"
        subtitle={<span>{activeSpace.name} · journal</span>}
        actions={
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <button
              className="btn"
              type="button"
              onClick={() => shift(-1)}
              aria-label="Previous day"
            >
              <ChevronLeftIcon width={16} height={16} />
            </button>
            <button className="btn" type="button" onClick={goToday}>
              Today
            </button>
            <input
              type="date"
              value={dateKey}
              onChange={(e) => setDateKey(e.target.value)}
              style={{ fontSize: 13, padding: "4px 8px" }}
            />
            <button
              className="btn"
              type="button"
              onClick={() => shift(1)}
              aria-label="Next day"
            >
              <ChevronRightIcon width={16} height={16} />
            </button>
          </div>
        }
      />
      <main
        style={{
          display: "grid",
          gridTemplateColumns: "240px 1fr",
          gap: 0,
          height: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            overflow: "auto",
            padding: "0.75rem",
          }}
        >
          <div style={{ fontSize: 11, opacity: 0.6, padding: "0 4px 8px" }}>
            RECENT DAYS
          </div>
          {dailyNotes.length === 0 ? (
            <div className="muted" style={{ padding: "0 4px", fontSize: 13 }}>
              No journal entries yet.
            </div>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {dailyNotes.map((n) => {
                const active = n.title === dateKey;
                return (
                  <li key={n.id}>
                    <button
                      type="button"
                      onClick={() => setDateKey(n.title)}
                      style={{
                        width: "100%",
                        textAlign: "left",
                        background: active
                          ? "var(--accent-weak)"
                          : "transparent",
                        border: "none",
                        padding: "8px 10px",
                        borderRadius: 6,
                        cursor: "pointer",
                        color: active ? "var(--accent)" : "inherit",
                        fontSize: 13,
                      }}
                    >
                      <div style={{ fontWeight: 600 }}>{n.title}</div>
                      <div
                        style={{
                          fontSize: 11,
                          color: "var(--text-muted)",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {n.body
                          .replace(/[#*`>[\]]/g, "")
                          .replace(/\s+/g, " ")
                          .slice(0, 40) || "(empty)"}
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </aside>

        <section style={{ padding: "1.5rem", overflow: "auto" }}>
          <div
            style={{
              display: "flex",
              alignItems: "baseline",
              justifyContent: "space-between",
              marginBottom: 16,
            }}
          >
            <h1 style={{ margin: 0, fontSize: "1.6rem" }}>
              {friendly(current)}
              <span
                style={{
                  marginLeft: 10,
                  fontSize: 13,
                  color: "var(--text-muted)",
                  fontWeight: 400,
                }}
              >
                {dateKey}
              </span>
            </h1>
            {existing && (
              <button
                type="button"
                className="btn danger"
                onClick={() => {
                  if (confirm(`Delete journal entry for ${dateKey}?`)) {
                    deleteNote(existing.id);
                    activeIdRef.current = null;
                    setBody(defaultTemplate(current));
                  }
                }}
              >
                Delete entry
              </button>
            )}
          </div>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 20,
            }}
          >
            <SlashEditor
              value={body}
              onChange={setBody}
              placeholder="Start journaling… / for commands, [[ to link across days."
              extraTemplates={spaceData.templates.filter(
                (t) => t.target === "daily",
              )}
              style={{
                width: "100%",
                minHeight: "55vh",
                padding: 14,
                border: "1px solid var(--border)",
                borderRadius: 8,
                background: "transparent",
                fontSize: 14,
                lineHeight: 1.7,
                resize: "vertical",
                fontFamily:
                  "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
              }}
            />
            <div
              style={{
                minHeight: "55vh",
                padding: 14,
                border: "1px solid var(--border)",
                borderRadius: 8,
                overflowWrap: "anywhere",
              }}
            >
              {body.trim() ? (
                <Markdown
                  source={body}
                  index={index}
                  onCreateFromLink={onCreateFromLink}
                />
              ) : (
                <div className="muted" style={{ fontStyle: "italic" }}>
                  Nothing to preview yet.
                </div>
              )}
            </div>
          </div>
          {activeIdRef.current && (
            <Backlinks kind="note" id={activeIdRef.current} index={index} />
          )}
        </section>
      </main>
    </>
  );
}
