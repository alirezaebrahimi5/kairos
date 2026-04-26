"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { useStore } from "@/lib/store";
import {
  classifyDue,
  parseTasks,
  toggleTaskInBody,
  type Task,
  type TaskStatus,
} from "@/lib/tasks";

type StatusFilter = "all" | TaskStatus;
type SourceFilter = "all" | "doc" | "note";

/**
 * A workspace-wide inbox for every `- [ ]` across every note and doc in the
 * active space. Toggling a checkbox here writes the change back into the
 * source body at the exact line, so the markdown remains the source of truth.
 */
export default function TasksPage() {
  const { spaceData, upsertNote, upsertDoc, activeSpace } = useStore();

  const tasks = useMemo(
    () => parseTasks(spaceData.notes, spaceData.docs),
    [spaceData.notes, spaceData.docs],
  );

  const [q, setQ] = useState("");
  const [status, setStatus] = useState<StatusFilter>("pending");
  const [source, setSource] = useState<SourceFilter>("all");
  const [tag, setTag] = useState<string | null>(null);

  const allTags = useMemo(() => {
    const set = new Map<string, number>();
    for (const t of tasks) for (const tag of t.tags)
      set.set(tag, (set.get(tag) ?? 0) + 1);
    return [...set.entries()].sort((a, b) => b[1] - a[1]);
  }, [tasks]);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return tasks
      .filter((t) => (status === "all" ? true : t.status === status))
      .filter((t) => (source === "all" ? true : t.source.kind === source))
      .filter((t) => (tag ? t.tags.includes(tag) : true))
      .filter((t) =>
        needle
          ? t.text.toLowerCase().includes(needle) ||
            t.source.title.toLowerCase().includes(needle)
          : true,
      )
      .sort((a, b) => {
        if (a.status !== b.status) return a.status === "pending" ? -1 : 1;
        const ad = a.dueTs ?? Infinity;
        const bd = b.dueTs ?? Infinity;
        if (ad !== bd) return ad - bd;
        return a.source.title.localeCompare(b.source.title);
      });
  }, [tasks, q, status, source, tag]);

  const groups = useMemo(() => {
    const by = new Map<string, Task[]>();
    for (const t of filtered) {
      const key =
        t.status === "done"
          ? "Done"
          : sectionFor(classifyDue(t.dueTs));
      if (!by.has(key)) by.set(key, []);
      by.get(key)!.push(t);
    }
    const order = ["Overdue", "Today", "This week", "Later", "No due date", "Done"];
    return order
      .filter((k) => by.has(k))
      .map((k) => ({ key: k, items: by.get(k)! }));
  }, [filtered]);

  const counts = useMemo(() => {
    let pending = 0;
    let done = 0;
    for (const t of tasks) {
      if (t.status === "done") done++;
      else pending++;
    }
    return { pending, done, total: tasks.length };
  }, [tasks]);

  const toggle = (t: Task) => {
    if (t.source.kind === "note") {
      const src = spaceData.notes.find((x) => x.id === t.source.id);
      if (!src) return;
      upsertNote({
        id: src.id,
        body: toggleTaskInBody(src.body, t.source.lineIndex),
      });
    } else {
      const src = spaceData.docs.find((x) => x.id === t.source.id);
      if (!src) return;
      upsertDoc({
        id: src.id,
        content: toggleTaskInBody(src.content, t.source.lineIndex),
      });
    }
  };

  return (
    <>
      <AppHeader
        title="Tasks"
        color="#16a34a"
        backHref="/"
        subtitle={
          <span>
            {counts.pending} pending · {counts.done} done · {activeSpace.name}
          </span>
        }
      />
      <main
        style={{
          display: "grid",
          gridTemplateColumns: "260px 1fr",
          gap: 0,
          minHeight: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
        className="tasks-main"
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            padding: "1rem",
            overflow: "auto",
            display: "flex",
            flexDirection: "column",
            gap: 12,
          }}
        >
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search tasks…"
            style={{ width: "100%" }}
          />
          <Segmented
            label="Status"
            value={status}
            onChange={(v) => setStatus(v as StatusFilter)}
            options={[
              { v: "pending", label: "Pending" },
              { v: "done", label: "Done" },
              { v: "all", label: "All" },
            ]}
          />
          <Segmented
            label="Source"
            value={source}
            onChange={(v) => setSource(v as SourceFilter)}
            options={[
              { v: "all", label: "All" },
              { v: "note", label: "Notes" },
              { v: "doc", label: "Docs" },
            ]}
          />
          <div>
            <div
              style={{
                fontSize: 11,
                letterSpacing: 0.6,
                textTransform: "uppercase",
                color: "var(--text-muted)",
                marginBottom: 6,
              }}
            >
              Tags
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
              <TagChip active={tag === null} onClick={() => setTag(null)}>
                any
              </TagChip>
              {allTags.map(([t, n]) => (
                <TagChip
                  key={t}
                  active={tag === t}
                  onClick={() => setTag(tag === t ? null : t)}
                >
                  #{t}{" "}
                  <span style={{ opacity: 0.55, fontSize: 11 }}>{n}</span>
                </TagChip>
              ))}
            </div>
          </div>
          <div
            style={{
              marginTop: "auto",
              fontSize: 12,
              color: "var(--text-muted)",
              lineHeight: 1.5,
            }}
          >
            Tip — add tasks anywhere with{" "}
            <code>- [ ] text</code>. Use{" "}
            <code>#tag</code> to classify and{" "}
            <code>@today</code>, <code>@tomorrow</code> or{" "}
            <code>@2026-05-01</code> to schedule.
          </div>
        </aside>

        <section style={{ padding: "1.5rem", overflow: "auto" }}>
          {filtered.length === 0 ? (
            <div className="empty-state">
              {tasks.length === 0
                ? "No tasks yet. Add some with `- [ ] task`."
                : "No tasks match those filters."}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
              {groups.map((g) => (
                <div key={g.key}>
                  <h2
                    style={{
                      margin: "0 0 10px",
                      fontSize: 14,
                      textTransform: "uppercase",
                      letterSpacing: 0.6,
                      color: "var(--text-muted)",
                    }}
                  >
                    {g.key} ({g.items.length})
                  </h2>
                  <ul
                    style={{
                      listStyle: "none",
                      padding: 0,
                      margin: 0,
                      display: "flex",
                      flexDirection: "column",
                      gap: 2,
                    }}
                  >
                    {g.items.map((t) => (
                      <TaskRow key={t.id} task={t} onToggle={toggle} />
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </section>
      </main>
      <style jsx>{`
        @media (max-width: 900px) {
          .tasks-main {
            grid-template-columns: 1fr !important;
          }
        }
      `}</style>
    </>
  );
}

function TaskRow({
  task,
  onToggle,
}: {
  task: Task;
  onToggle: (t: Task) => void;
}) {
  const href =
    task.source.kind === "doc"
      ? `/docs/edit?id=${task.source.id}`
      : `/notes?id=${task.source.id}`;
  const dueKlass = classifyDue(task.dueTs);
  const dueColor =
    dueKlass === "overdue"
      ? "#dc2626"
      : dueKlass === "today"
      ? "#f59e0b"
      : "var(--text-muted)";
  return (
    <li
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "8px 10px",
        borderRadius: 8,
        border: "1px solid var(--border)",
        background:
          task.status === "done" ? "var(--surface-alt)" : "var(--surface)",
      }}
    >
      <input
        type="checkbox"
        checked={task.status === "done"}
        onChange={() => onToggle(task)}
        style={{
          width: 18,
          height: 18,
          accentColor: "#16a34a",
          cursor: "pointer",
        }}
      />
      <span
        style={{
          flex: 1,
          minWidth: 0,
          textDecoration: task.status === "done" ? "line-through" : "none",
          color:
            task.status === "done"
              ? "var(--text-muted)"
              : "var(--text)",
          wordBreak: "break-word",
        }}
      >
        {stripMetaChrome(task.text)}
      </span>
      {task.tags.map((t) => (
        <Link
          key={t}
          href={`/tags?tag=${encodeURIComponent(t)}`}
          style={{
            fontSize: 11,
            padding: "1px 8px",
            borderRadius: 999,
            background: "var(--accent-weak)",
            color: "var(--accent)",
            textDecoration: "none",
          }}
        >
          #{t}
        </Link>
      ))}
      {task.due && (
        <span
          style={{
            fontSize: 11,
            color: dueColor,
            fontWeight: 600,
            whiteSpace: "nowrap",
          }}
        >
          ⏰ {task.due}
        </span>
      )}
      <Link
        href={href}
        style={{
          fontSize: 12,
          color: "var(--text-muted)",
          textDecoration: "none",
          whiteSpace: "nowrap",
        }}
        title={`Open ${task.source.kind}`}
      >
        {task.source.kind === "doc" ? "📄" : "🗒️"}{" "}
        <span
          style={{
            maxWidth: 160,
            display: "inline-block",
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
            verticalAlign: "bottom",
          }}
        >
          {task.source.title}
        </span>
      </Link>
    </li>
  );
}

function Segmented({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  options: { v: string; label: string }[];
}) {
  return (
    <div>
      <div
        style={{
          fontSize: 11,
          letterSpacing: 0.6,
          textTransform: "uppercase",
          color: "var(--text-muted)",
          marginBottom: 4,
        }}
      >
        {label}
      </div>
      <div
        role="tablist"
        style={{
          display: "inline-flex",
          border: "1px solid var(--border)",
          borderRadius: 8,
          overflow: "hidden",
          width: "100%",
        }}
      >
        {options.map((o) => (
          <button
            key={o.v}
            type="button"
            role="tab"
            aria-selected={value === o.v}
            onClick={() => onChange(o.v)}
            style={{
              flex: 1,
              padding: "5px 8px",
              fontSize: 12,
              border: "none",
              background:
                value === o.v ? "var(--accent-weak)" : "transparent",
              color: value === o.v ? "var(--accent)" : "var(--text)",
              cursor: "pointer",
            }}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function TagChip({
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
        fontSize: 12,
        padding: "2px 8px",
        borderRadius: 999,
        border: "1px solid var(--border)",
        background: active ? "var(--accent-weak)" : "var(--surface)",
        color: active ? "var(--accent)" : "inherit",
        cursor: "pointer",
      }}
    >
      {children}
    </button>
  );
}

function sectionFor(k: ReturnType<typeof classifyDue>): string {
  if (k === "overdue") return "Overdue";
  if (k === "today") return "Today";
  if (k === "soon") return "This week";
  if (k === "later") return "Later";
  return "No due date";
}

function stripMetaChrome(text: string): string {
  return text
    .replace(/@(today|tomorrow|yesterday|\d{4}-\d{2}-\d{2})/gi, "")
    .replace(/(^|\s)#[\p{L}\p{N}_-]+/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}
