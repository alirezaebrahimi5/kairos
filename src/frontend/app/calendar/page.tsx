"use client";

import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import type { CalendarEvent } from "@/lib/types";
import {
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  PlusIcon,
  TrashIcon,
} from "@/components/Icons";

const COLORS = [
  "#1a73e8",
  "#34a853",
  "#ea4335",
  "#fbbc04",
  "#a142f4",
  "#12b5cb",
  "#f29900",
];

function startOfMonth(d: Date) {
  return new Date(d.getFullYear(), d.getMonth(), 1);
}
function sameDay(a: Date, b: Date) {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}
function toLocalInput(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(
    d.getDate()
  )}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function CalendarPage() {
  const app = getApp("calendar")!;
  const { spaceData, upsertEvent, deleteEvent } = useStore();
  const [cursor, setCursor] = useState<Date>(() => new Date());
  const [selected, setSelected] = useState<Date | null>(null);
  const [dialog, setDialog] = useState<
    null | { mode: "create"; date: Date } | { mode: "edit"; event: CalendarEvent }
  >(null);

  const grid = useMemo(() => {
    const first = startOfMonth(cursor);
    const startWeekday = first.getDay();
    const cells: Date[] = [];
    for (let i = 0; i < 42; i++) {
      cells.push(
        new Date(first.getFullYear(), first.getMonth(), i - startWeekday + 1)
      );
    }
    return cells;
  }, [cursor]);

  const eventsByDay = useMemo(() => {
    const map = new Map<string, CalendarEvent[]>();
    for (const e of spaceData.events) {
      const d = new Date(e.start);
      const k = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
      const arr = map.get(k) ?? [];
      arr.push(e);
      map.set(k, arr);
    }
    return map;
  }, [spaceData.events]);

  const monthLabel = cursor.toLocaleString(undefined, {
    month: "long",
    year: "numeric",
  });

  return (
    <>
      <AppHeader
        title="Calendar"
        icon={app.icon}
        color={app.color}
        actions={
          <button
            type="button"
            className="btn primary"
            onClick={() =>
              setDialog({ mode: "create", date: selected ?? new Date() })
            }
          >
            <PlusIcon width={16} height={16} /> New event
          </button>
        }
      />
      <main style={{ maxWidth: 1200, margin: "0 auto", padding: "1.5rem" }}>
        <div
          className="spread"
          style={{ marginBottom: "1rem", gap: "0.75rem" }}
        >
          <div className="row">
            <button
              className="btn icon"
              aria-label="Previous"
              onClick={() =>
                setCursor(
                  new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1)
                )
              }
            >
              <ChevronLeftIcon />
            </button>
            <button
              className="btn icon"
              aria-label="Next"
              onClick={() =>
                setCursor(
                  new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1)
                )
              }
            >
              <ChevronRightIcon />
            </button>
            <button
              className="btn ghost"
              onClick={() => setCursor(new Date())}
            >
              Today
            </button>
            <h2 style={{ margin: 0, marginLeft: 12, fontSize: "1.25rem" }}>
              {monthLabel}
            </h2>
          </div>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(7, 1fr)",
            gap: 1,
            background: "var(--border)",
            border: "1px solid var(--border)",
            borderRadius: 12,
            overflow: "hidden",
          }}
        >
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => (
            <div
              key={d}
              style={{
                padding: "8px 10px",
                background: "var(--bg-elev-2)",
                fontSize: 12,
                color: "var(--text-muted)",
                textTransform: "uppercase",
                letterSpacing: 0.4,
              }}
            >
              {d}
            </div>
          ))}
          {grid.map((day, i) => {
            const inMonth = day.getMonth() === cursor.getMonth();
            const isToday = sameDay(day, new Date());
            const isSelected = selected && sameDay(day, selected);
            const key = `${day.getFullYear()}-${day.getMonth()}-${day.getDate()}`;
            const evts = eventsByDay.get(key) ?? [];
            return (
              <button
                key={i}
                onClick={() => setSelected(day)}
                onDoubleClick={() => setDialog({ mode: "create", date: day })}
                style={{
                  background: "var(--surface)",
                  minHeight: 110,
                  padding: 8,
                  border: "none",
                  textAlign: "left",
                  cursor: "pointer",
                  display: "flex",
                  flexDirection: "column",
                  gap: 4,
                  outline: isSelected
                    ? "2px solid var(--accent)"
                    : "none",
                  outlineOffset: -2,
                  opacity: inMonth ? 1 : 0.45,
                }}
              >
                <div
                  style={{
                    width: 26,
                    height: 26,
                    borderRadius: 999,
                    display: "grid",
                    placeItems: "center",
                    fontSize: 13,
                    fontWeight: isToday ? 700 : 500,
                    background: isToday ? "var(--accent)" : "transparent",
                    color: isToday ? "#fff" : "var(--text)",
                  }}
                >
                  {day.getDate()}
                </div>
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 2,
                    overflow: "hidden",
                  }}
                >
                  {evts.slice(0, 3).map((e) => (
                    <div
                      key={e.id}
                      onClick={(ev) => {
                        ev.stopPropagation();
                        setDialog({ mode: "edit", event: e });
                      }}
                      style={{
                        background: e.color,
                        color: "#fff",
                        padding: "2px 6px",
                        borderRadius: 6,
                        fontSize: 11,
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                    >
                      {new Date(e.start).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}{" "}
                      {e.title}
                    </div>
                  ))}
                  {evts.length > 3 ? (
                    <div
                      style={{
                        fontSize: 11,
                        color: "var(--text-muted)",
                      }}
                    >
                      +{evts.length - 3} more
                    </div>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>

        {selected ? (
          <section style={{ marginTop: "1.5rem" }}>
            <div className="spread" style={{ marginBottom: "0.5rem" }}>
              <h3 style={{ margin: 0 }}>
                {selected.toLocaleDateString(undefined, {
                  weekday: "long",
                  month: "long",
                  day: "numeric",
                })}
              </h3>
              <button
                className="btn"
                type="button"
                onClick={() => setDialog({ mode: "create", date: selected })}
              >
                <PlusIcon width={16} height={16} /> Add event
              </button>
            </div>
            <div className="stack">
              {(eventsByDay.get(
                `${selected.getFullYear()}-${selected.getMonth()}-${selected.getDate()}`
              ) ?? []).length === 0 ? (
                <div className="muted">No events on this day.</div>
              ) : (
                (
                  eventsByDay.get(
                    `${selected.getFullYear()}-${selected.getMonth()}-${selected.getDate()}`
                  ) ?? []
                )
                  .sort(
                    (a, b) =>
                      new Date(a.start).getTime() -
                      new Date(b.start).getTime()
                  )
                  .map((e) => (
                    <button
                      key={e.id}
                      onClick={() => setDialog({ mode: "edit", event: e })}
                      className="card"
                      style={{
                        textAlign: "left",
                        borderLeft: `4px solid ${e.color}`,
                        cursor: "pointer",
                        background: "var(--surface)",
                      }}
                    >
                      <div style={{ fontWeight: 600 }}>{e.title}</div>
                      <div
                        style={{ fontSize: 12, color: "var(--text-muted)" }}
                      >
                        {new Date(e.start).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}{" "}
                        →{" "}
                        {new Date(e.end).toLocaleTimeString([], {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                        {e.location ? ` · ${e.location}` : ""}
                      </div>
                      {e.description ? (
                        <div style={{ marginTop: 6, fontSize: 13 }}>
                          {e.description}
                        </div>
                      ) : null}
                    </button>
                  ))
              )}
            </div>
          </section>
        ) : null}
      </main>

      {dialog ? (
        <EventDialog
          initial={
            dialog.mode === "create"
              ? {
                  title: "",
                  description: "",
                  start: new Date(dialog.date).toISOString(),
                  end: new Date(
                    dialog.date.getTime() + 60 * 60 * 1000
                  ).toISOString(),
                  color: COLORS[0],
                  location: "",
                }
              : dialog.event
          }
          onClose={() => setDialog(null)}
          onSave={(payload) => {
            if (dialog.mode === "edit") {
              upsertEvent({ id: dialog.event.id, ...payload });
            } else {
              upsertEvent(payload);
            }
            setDialog(null);
          }}
          onDelete={
            dialog.mode === "edit"
              ? () => {
                  deleteEvent(dialog.event.id);
                  setDialog(null);
                }
              : undefined
          }
        />
      ) : null}
    </>
  );
}

function EventDialog({
  initial,
  onClose,
  onSave,
  onDelete,
}: {
  initial: Omit<CalendarEvent, "id"> | CalendarEvent;
  onClose: () => void;
  onSave: (payload: Omit<CalendarEvent, "id">) => void;
  onDelete?: () => void;
}) {
  const [title, setTitle] = useState(initial.title);
  const [description, setDescription] = useState(initial.description ?? "");
  const [location, setLocation] = useState(initial.location ?? "");
  const [start, setStart] = useState(toLocalInput(initial.start));
  const [end, setEnd] = useState(toLocalInput(initial.end));
  const [color, setColor] = useState(initial.color);

  return (
    <div
      role="dialog"
      aria-modal="true"
      style={{
        position: "fixed",
        inset: 0,
        background: "var(--scrim)",
        display: "grid",
        placeItems: "center",
        zIndex: 100,
      }}
      onClick={onClose}
    >
      <div
        className="card"
        style={{ width: "min(480px, 94vw)", boxShadow: "var(--shadow-lg)" }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="spread" style={{ marginBottom: "0.75rem" }}>
          <h3 style={{ margin: 0 }}>
            {onDelete ? "Edit event" : "New event"}
          </h3>
          <button className="btn icon" onClick={onClose}>
            <CloseIcon />
          </button>
        </div>
        <div className="stack">
          <input
            autoFocus
            placeholder="Add title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            style={{ fontSize: "1.1rem", fontWeight: 500 }}
          />
          <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
            <label className="stack" style={{ gap: 4, flex: 1, minWidth: 160 }}>
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Starts
              </span>
              <input
                type="datetime-local"
                value={start}
                onChange={(e) => setStart(e.target.value)}
              />
            </label>
            <label className="stack" style={{ gap: 4, flex: 1, minWidth: 160 }}>
              <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Ends
              </span>
              <input
                type="datetime-local"
                value={end}
                onChange={(e) => setEnd(e.target.value)}
              />
            </label>
          </div>
          <input
            placeholder="Location (optional)"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
          />
          <textarea
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={3}
          />
          <div>
            <div
              style={{
                fontSize: 12,
                color: "var(--text-muted)",
                marginBottom: 6,
              }}
            >
              Color
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              {COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setColor(c)}
                  aria-label={`Color ${c}`}
                  style={{
                    width: 24,
                    height: 24,
                    borderRadius: 999,
                    background: c,
                    border:
                      color === c
                        ? "3px solid var(--text)"
                        : "2px solid transparent",
                  }}
                />
              ))}
            </div>
          </div>
          <div className="spread" style={{ marginTop: 12 }}>
            {onDelete ? (
              <button
                className="btn danger"
                type="button"
                onClick={onDelete}
              >
                <TrashIcon width={16} height={16} /> Delete
              </button>
            ) : (
              <span />
            )}
            <div className="row">
              <button className="btn ghost" type="button" onClick={onClose}>
                Cancel
              </button>
              <button
                className="btn primary"
                type="button"
                disabled={!title.trim()}
                onClick={() =>
                  onSave({
                    title: title.trim(),
                    description: description.trim(),
                    location: location.trim(),
                    start: new Date(start).toISOString(),
                    end: new Date(end).toISOString(),
                    color,
                  })
                }
              >
                Save
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
