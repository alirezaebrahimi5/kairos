"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useStore } from "@/lib/store";
import { APPS } from "@/lib/apps";
import { parseTasks } from "@/lib/tasks";
import { backend, type SearchHit } from "@/lib/backend";

type ItemKind =
  | "app"
  | "action"
  | "space"
  | "note"
  | "doc"
  | "event"
  | "mail"
  | "drive"
  | "tag"
  | "task"
  | "template";

type Item = {
  id: string;
  group: string;
  kind: ItemKind;
  icon: string;
  title: string;
  subtitle?: string;
  tags?: string[];
  spaceName?: string;
  action: () => void;
  score?: number;
};

/**
 * Lightweight global command palette, invoked with ⌘K / Ctrl+K / "/".
 * Fuzzy-searches across spaces + all entities (docs / notes / events / mail /
 * drive items / slides / sheets / decks) and exposes a set of quick actions
 * (create note, jump to daily, toggle theme, switch space, …).
 */
export function CommandPalette() {
  const router = useRouter();
  const store = useStore();
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [cursor, setCursor] = useState(0);
  const [serverHits, setServerHits] = useState<SearchHit[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const spaceIdForSearch = store.activeSpace.id;
  useEffect(() => {
    if (!open) {
      setServerHits([]);
      return;
    }
    const trimmed = q.trim();
    if (trimmed.length < 3) {
      setServerHits([]);
      return;
    }
    let cancelled = false;
    const t = setTimeout(async () => {
      try {
        const hits = await backend.search(spaceIdForSearch, trimmed);
        if (!cancelled) setServerHits(hits);
      } catch {
        if (!cancelled) setServerHits([]);
      }
    }, 180);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [open, q, spaceIdForSearch]);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === "Escape" && open) {
        setOpen(false);
      }
    }
    function onEvent() {
      setOpen((o) => !o);
    }
    window.addEventListener("keydown", onKey);
    window.addEventListener("kairos:palette", onEvent as EventListener);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("kairos:palette", onEvent as EventListener);
    };
  }, [open]);

  useEffect(() => {
    if (open) {
      setQ("");
      setCursor(0);
      const t = setTimeout(() => inputRef.current?.focus(), 10);
      return () => clearTimeout(t);
    }
  }, [open]);

  const items = useMemo<Item[]>(() => {
    if (!open) return [];
    const out: Item[] = [];
    const push = (i: Item) => out.push(i);
    const spaceName = store.activeSpace.name;

    for (const app of APPS) {
      push({
        id: `app:${app.id}`,
        group: "Apps",
        kind: "app",
        icon: "🚀",
        title: `Open ${app.name}`,
        subtitle: app.description,
        action: () => router.push(app.href),
      });
    }

    push({
      id: "go:home",
      group: "Apps",
      kind: "app",
      icon: "🏠",
      title: "Go home",
      action: () => router.push("/"),
    });
    push({
      id: "go:daily",
      group: "Apps",
      kind: "app",
      icon: "📅",
      title: "Open today's note (Daily)",
      action: () => router.push("/daily"),
    });
    push({
      id: "go:graph",
      group: "Apps",
      kind: "app",
      icon: "🕸️",
      title: "Open Graph view",
      action: () => router.push("/graph"),
    });
    push({
      id: "go:tags",
      group: "Apps",
      kind: "app",
      icon: "🏷️",
      title: "Browse Tags",
      action: () => router.push("/tags"),
    });
    push({
      id: "go:tasks",
      group: "Apps",
      kind: "app",
      icon: "✅",
      title: "Open Tasks",
      action: () => router.push("/tasks"),
    });

    push({
      id: "action:new-note",
      group: "Actions",
      kind: "action",
      icon: "➕",
      title: "New note",
      subtitle: "Create a blank note in the current space",
      action: () => {
        const n = store.upsertNote({ title: "Untitled note", body: "", tags: [] });
        router.push(`/notes?id=${n.id}`);
      },
    });
    push({
      id: "action:new-doc",
      group: "Actions",
      kind: "action",
      icon: "📝",
      title: "New document",
      action: () => {
        const d = store.upsertDoc({ title: "Untitled document", content: "" });
        router.push(`/docs/edit?id=${d.id}`);
      },
    });
    push({
      id: "action:quick-capture",
      group: "Actions",
      kind: "action",
      icon: "⚡",
      title: "Quick capture",
      subtitle: "Drop a note without navigating away",
      action: () => window.dispatchEvent(new CustomEvent("kairos:capture")),
    });
    push({
      id: "action:new-event",
      group: "Actions",
      kind: "action",
      icon: "⏰",
      title: "New event",
      action: () => router.push("/calendar"),
    });
    push({
      id: "action:theme",
      group: "Actions",
      kind: "action",
      icon: store.theme === "dark" ? "☀️" : "🌙",
      title: `Switch to ${store.theme === "dark" ? "light" : "dark"} theme`,
      action: () => store.toggleTheme(),
    });

    for (const s of store.state.spaces) {
      if (s.id === store.activeSpace.id) continue;
      push({
        id: `space:${s.id}`,
        group: "Spaces",
        kind: "space",
        icon: s.emoji,
        title: `Switch to ${s.name}`,
        spaceName: s.name,
        action: () => store.switchSpace(s.id),
      });
    }

    for (const n of store.spaceData.notes) {
      push({
        id: `note:${n.id}`,
        group: "Notes",
        kind: "note",
        icon: "🗒️",
        title: n.title || "Untitled",
        subtitle: n.body.slice(0, 80),
        tags: n.tags,
        spaceName,
        action: () => router.push(`/notes?id=${n.id}`),
      });
    }
    for (const d of store.spaceData.docs) {
      push({
        id: `doc:${d.id}`,
        group: "Docs",
        kind: "doc",
        icon: "📄",
        title: d.title || "Untitled",
        subtitle: d.content.slice(0, 80),
        spaceName,
        action: () => router.push(`/docs/edit?id=${d.id}`),
      });
    }
    for (const e of store.spaceData.events) {
      push({
        id: `event:${e.id}`,
        group: "Events",
        kind: "event",
        icon: "📆",
        title: e.title,
        subtitle: new Date(e.start).toLocaleString(),
        spaceName,
        action: () => router.push("/calendar"),
      });
    }
    for (const m of store.spaceData.mail) {
      push({
        id: `mail:${m.id}`,
        group: "Mail",
        kind: "mail",
        icon: m.starred ? "⭐" : "✉️",
        title: m.subject || "(no subject)",
        subtitle: `${m.from} → ${m.to}`,
        spaceName,
        action: () => router.push("/mail"),
      });
    }
    for (const f of store.spaceData.drive) {
      push({
        id: `drive:${f.id}`,
        group: "Drive",
        kind: "drive",
        icon: f.kind === "folder" ? "📁" : "📎",
        title: f.name,
        spaceName,
        action: () => router.push("/drive"),
      });
    }
    for (const t of store.spaceData.templates) {
      push({
        id: `tpl:${t.id}`,
        group: "Templates",
        kind: "template",
        icon: t.builtIn ? "✨" : "📐",
        title: t.name,
        subtitle: `${t.target} template`,
        tags: t.tags,
        spaceName,
        action: () => router.push("/templates"),
      });
    }

    const tasks = parseTasks(store.spaceData.notes, store.spaceData.docs);
    for (const t of tasks.slice(0, 80)) {
      push({
        id: `task:${t.id}`,
        group: "Tasks",
        kind: "task",
        icon: t.status === "done" ? "☑️" : "☐",
        title: t.text.slice(0, 80),
        subtitle: `${t.source.kind}: ${t.source.title}${t.due ? ` · ⏰ ${t.due}` : ""}`,
        tags: t.tags,
        spaceName,
        action: () =>
          router.push(
            t.source.kind === "doc"
              ? `/docs/edit?id=${t.source.id}`
              : `/notes?id=${t.source.id}`,
          ),
      });
    }

    const tagCounts = new Map<string, number>();
    for (const n of store.spaceData.notes) {
      for (const tg of n.tags) tagCounts.set(tg, (tagCounts.get(tg) ?? 0) + 1);
    }
    const inlineRe = /(^|\s)#([\p{L}\p{N}_-]+)/gu;
    const harvest = (s: string) => {
      let m: RegExpExecArray | null;
      while ((m = inlineRe.exec(s)))
        tagCounts.set(m[2], (tagCounts.get(m[2]) ?? 0) + 1);
    };
    for (const n of store.spaceData.notes) harvest(n.body);
    for (const d of store.spaceData.docs) harvest(d.content);
    for (const [tag, n] of tagCounts) {
      push({
        id: `tag:${tag}`,
        group: "Tags",
        kind: "tag",
        icon: "🏷️",
        title: `#${tag}`,
        subtitle: `${n} reference${n === 1 ? "" : "s"}`,
        action: () => router.push(`/tags?tag=${encodeURIComponent(tag)}`),
      });
    }

    const seen = new Set<string>();
    for (const it of out) seen.add(it.id);
    for (const h of serverHits) {
      const key = `${h.kind}:${h.id}`;
      if (seen.has(key)) continue;
      const icon =
        h.kind === "doc"
          ? "📄"
          : h.kind === "note"
            ? "🗒️"
            : h.kind === "event"
              ? "📆"
              : h.kind === "mail"
                ? "✉️"
                : h.kind === "drive"
                  ? "📎"
                  : h.kind === "sheet"
                    ? "📊"
                    : "🎞️";
      const route =
        h.kind === "doc"
          ? `/docs/edit?id=${h.id}`
          : h.kind === "note"
            ? `/notes?id=${h.id}`
            : h.kind === "event"
              ? "/calendar"
              : h.kind === "mail"
                ? "/mail"
                : h.kind === "drive"
                  ? "/drive"
                  : h.kind === "sheet"
                    ? "/sheets"
                    : "/slides";
      push({
        id: key,
        group: "Server results",
        kind: h.kind as ItemKind,
        icon,
        title: h.title || "Untitled",
        subtitle: h.snippet,
        spaceName,
        action: () => router.push(route),
      });
    }

    return out;
  }, [open, router, store, serverHits]);

  const scored = useMemo(() => {
    const { text, filters } = parseQuery(q);
    const needle = text.toLowerCase();

    const applyFilters = (i: Item): boolean => {
      if (filters.kind.length && !filters.kind.includes(i.kind)) return false;
      if (filters.onlyActions && i.kind !== "action") return false;
      if (filters.tags.length) {
        const tags = (i.tags ?? []).map((x) => x.toLowerCase());
        for (const t of filters.tags)
          if (!tags.includes(t.toLowerCase())) return false;
      }
      if (filters.space) {
        const s = (i.spaceName ?? "").toLowerCase();
        if (!s.includes(filters.space.toLowerCase())) return false;
      }
      return true;
    };

    const pool = items.filter(applyFilters);
    if (!needle) {
      return pool.slice(0, 80);
    }
    return pool
      .map((i) => ({ ...i, score: fuzzyScore(needle, i.title, i.subtitle) }))
      .filter((i) => (i.score ?? 0) > 0)
      .sort((a, b) => (b.score ?? 0) - (a.score ?? 0))
      .slice(0, 80);
  }, [items, q]);

  useEffect(() => {
    setCursor(0);
  }, [q, open]);

  useEffect(() => {
    if (!listRef.current) return;
    const el = listRef.current.querySelector<HTMLElement>(
      `[data-cursor="${cursor}"]`,
    );
    el?.scrollIntoView({ block: "nearest" });
  }, [cursor]);

  if (!mounted || !open) return null;

  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setCursor((c) => Math.min(scored.length - 1, c + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setCursor((c) => Math.max(0, c - 1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const item = scored[cursor];
      if (item) {
        item.action();
        setOpen(false);
      }
    }
  };

  const groups: Record<string, Item[]> = {};
  for (const i of scored) {
    if (!groups[i.group]) groups[i.group] = [];
    groups[i.group].push(i);
  }

  let runningIndex = -1;

  return (
    <div
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) setOpen(false);
      }}
      style={{
        position: "fixed",
        inset: 0,
        background: "rgba(0,0,0,0.45)",
        backdropFilter: "blur(4px)",
        zIndex: 60,
        display: "flex",
        alignItems: "flex-start",
        justifyContent: "center",
        paddingTop: "15vh",
      }}
    >
      <div
        style={{
          width: 620,
          maxWidth: "calc(100vw - 32px)",
          maxHeight: "70vh",
          background: "var(--surface)",
          color: "var(--text)",
          border: "1px solid var(--border)",
          borderRadius: 14,
          boxShadow: "0 30px 80px rgba(0,0,0,0.35)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            padding: "14px 16px",
            borderBottom: "1px solid var(--border)",
            display: "flex",
            alignItems: "center",
            gap: 10,
          }}
        >
          <span style={{ opacity: 0.6 }}>🔎</span>
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={onKey}
            placeholder="Search or run — try  tag:work  kind:note  in:Personal  #idea  > actions"
            style={{
              flex: 1,
              border: "none",
              background: "transparent",
              outline: "none",
              fontSize: 16,
              color: "inherit",
            }}
          />
          <kbd
            style={{
              fontSize: 11,
              padding: "2px 6px",
              border: "1px solid var(--border)",
              borderRadius: 4,
              color: "var(--text-muted)",
            }}
          >
            Esc
          </kbd>
        </div>

        <div
          ref={listRef}
          style={{ overflowY: "auto", padding: 8, flex: 1 }}
        >
          {scored.length === 0 ? (
            <div
              style={{
                padding: "2rem 1rem",
                textAlign: "center",
                color: "var(--text-muted)",
              }}
            >
              No matches.
            </div>
          ) : (
            Object.entries(groups).map(([group, arr]) => (
              <div key={group} style={{ marginBottom: 6 }}>
                <div
                  style={{
                    fontSize: 11,
                    letterSpacing: 1,
                    textTransform: "uppercase",
                    color: "var(--text-muted)",
                    padding: "6px 10px 2px",
                  }}
                >
                  {group}
                </div>
                {arr.map((i) => {
                  runningIndex++;
                  const active = runningIndex === cursor;
                  const myIndex = runningIndex;
                  return (
                    <button
                      key={i.id}
                      data-cursor={myIndex}
                      type="button"
                      onMouseEnter={() => setCursor(myIndex)}
                      onClick={() => {
                        i.action();
                        setOpen(false);
                      }}
                      style={{
                        width: "100%",
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        padding: "8px 10px",
                        border: "none",
                        background: active
                          ? "var(--accent-weak)"
                          : "transparent",
                        color: "inherit",
                        textAlign: "left",
                        cursor: "pointer",
                        borderRadius: 8,
                      }}
                    >
                      <span style={{ fontSize: 16, width: 22, textAlign: "center" }}>
                        {i.icon}
                      </span>
                      <span style={{ flex: 1, minWidth: 0 }}>
                        <div
                          style={{
                            fontWeight: 500,
                            whiteSpace: "nowrap",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                          }}
                        >
                          {i.title}
                        </div>
                        {i.subtitle && (
                          <div
                            style={{
                              fontSize: 12,
                              color: "var(--text-muted)",
                              whiteSpace: "nowrap",
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                            }}
                          >
                            {i.subtitle}
                          </div>
                        )}
                      </span>
                    </button>
                  );
                })}
              </div>
            ))
          )}
        </div>

        <div
          style={{
            borderTop: "1px solid var(--border)",
            padding: "8px 12px",
            fontSize: 11,
            color: "var(--text-muted)",
            display: "flex",
            gap: 12,
          }}
        >
          <span>
            <kbd>↑↓</kbd> navigate
          </span>
          <span>
            <kbd>↵</kbd> open
          </span>
          <span>
            <kbd>⌘K</kbd> toggle
          </span>
        </div>
      </div>
    </div>
  );
}

/**
 * Tiny subsequence-based fuzzy scorer. Higher = better. Returns 0 when the
 * needle cannot be matched as a subsequence of either the title or subtitle.
 *
 * Heuristics (additive):
 *   +10 if needle is a substring of the title
 *   +5  if needle is a substring of the subtitle
 *   +3  if the title starts with the needle
 *   +1 per matched subsequence character in the title
 */
type ParsedQuery = {
  text: string;
  filters: {
    kind: ItemKind[];
    tags: string[];
    space?: string;
    onlyActions: boolean;
  };
};

const KIND_ALIASES: Record<string, ItemKind> = {
  note: "note",
  notes: "note",
  doc: "doc",
  docs: "doc",
  event: "event",
  events: "event",
  mail: "mail",
  email: "mail",
  drive: "drive",
  file: "drive",
  tag: "tag",
  task: "task",
  tasks: "task",
  template: "template",
  templates: "template",
  action: "action",
  app: "app",
  space: "space",
};

/**
 * Parse a palette query into free-text plus structured filters. Supported
 * operators — all case-insensitive, all whitespace-separated:
 *
 *   tag:foo           → only items carrying that tag
 *   #foo              → shorthand for tag:foo
 *   kind:note         → only notes (alias: notes/docs/event/etc.)
 *   in:"My space"     → only things in a matching space
 *   > something       → actions only (useful for "> delete", "> theme", …)
 */
function parseQuery(raw: string): ParsedQuery {
  const filters: ParsedQuery["filters"] = {
    kind: [],
    tags: [],
    onlyActions: false,
  };
  let text = raw.trim();
  if (text.startsWith(">")) {
    filters.onlyActions = true;
    text = text.slice(1).trimStart();
  }
  const tokens = text.match(/(?:[^\s"]+|"[^"]*")+/g) ?? [];
  const keep: string[] = [];
  for (const t of tokens) {
    const unq = t.replace(/^"|"$/g, "");
    if (unq.startsWith("#") && unq.length > 1) {
      filters.tags.push(unq.slice(1).toLowerCase());
      continue;
    }
    const [k, ...rest] = unq.split(":");
    const v = rest.join(":");
    if (v && k && (k === "tag" || k === "tags")) {
      filters.tags.push(v.toLowerCase());
      continue;
    }
    if (v && k === "kind") {
      const resolved = KIND_ALIASES[v.toLowerCase()];
      if (resolved) filters.kind.push(resolved);
      continue;
    }
    if (v && k === "in") {
      filters.space = v;
      continue;
    }
    keep.push(t);
  }
  return { text: keep.join(" "), filters };
}

function fuzzyScore(needle: string, title: string, subtitle?: string): number {
  const t = title.toLowerCase();
  const s = (subtitle ?? "").toLowerCase();
  let score = 0;
  if (t.includes(needle)) score += 10;
  if (s.includes(needle)) score += 5;
  if (t.startsWith(needle)) score += 3;

  let ti = 0;
  for (const ch of needle) {
    const found = t.indexOf(ch, ti);
    if (found === -1) {
      return t.includes(needle) || s.includes(needle) ? score : 0;
    }
    score += 1;
    ti = found + 1;
  }
  return score;
}
