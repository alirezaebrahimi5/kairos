"use client";

/**
 * Trash bin — a safety net for every deleted doc, note, event, drive
 * item, sheet and deck across the active space. Items live here until
 * the user explicitly restores or purges them.
 *
 * Mail isn't listed here: it already has its own in-app Trash folder
 * with native two-step delete semantics (soft-delete first, then hard
 * delete on the second delete). Duplicating it would only confuse.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { notify } from "@/components/Toaster";
import { backend, type BackendTrashItem, type TrashKind } from "@/lib/backend";
import { useStore } from "@/lib/store";

const KIND_META: Record<TrashKind, { label: string; icon: string; color: string }> = {
  doc: { label: "Doc", icon: "📄", color: "#1a73e8" },
  note: { label: "Note", icon: "🗒️", color: "#f29900" },
  event: { label: "Event", icon: "📅", color: "#a142f4" },
  drive: { label: "Drive", icon: "📦", color: "#12b5cb" },
  sheet: { label: "Sheet", icon: "🧮", color: "#34a853" },
  deck: { label: "Slides", icon: "🖥️", color: "#fbbc04" },
};

type FilterKind = "all" | TrashKind;

export default function TrashPage() {
  const { activeSpace } = useStore();
  const [items, setItems] = useState<BackendTrashItem[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState<FilterKind>("all");

  const refresh = useCallback(async () => {
    try {
      const list = await backend.listTrash(activeSpace.id);
      setItems(list);
    } catch (e) {
      notify(
        `Couldn't load trash${e instanceof Error ? ` — ${e.message}` : ""}`,
        "error",
      );
      setItems([]);
    }
  }, [activeSpace.id]);

  useEffect(() => {
    setItems(null);
    void refresh();
  }, [refresh]);

  const filtered = useMemo(() => {
    if (!items) return [];
    if (filter === "all") return items;
    return items.filter((i) => i.kind === filter);
  }, [items, filter]);

  const countsByKind = useMemo(() => {
    const by: Record<string, number> = {};
    for (const i of items ?? []) by[i.kind] = (by[i.kind] ?? 0) + 1;
    return by;
  }, [items]);

  const handleRestore = async (item: BackendTrashItem) => {
    setBusy(item.id);
    try {
      await backend.restoreTrashItem(item.id);
      notify(`Restored “${item.title || KIND_META[item.kind].label}”`, "success");
      setItems((prev) => (prev ?? []).filter((i) => i.id !== item.id));
    } catch (e) {
      notify(
        `Restore failed${e instanceof Error ? ` — ${e.message}` : ""}`,
        "error",
      );
    } finally {
      setBusy(null);
    }
  };

  const handlePurge = async (item: BackendTrashItem) => {
    if (
      typeof window !== "undefined" &&
      !window.confirm(
        `Permanently delete “${item.title || KIND_META[item.kind].label}”? This can't be undone.`,
      )
    ) {
      return;
    }
    setBusy(item.id);
    try {
      await backend.purgeTrashItem(item.id);
      setItems((prev) => (prev ?? []).filter((i) => i.id !== item.id));
      notify("Deleted forever", "info");
    } catch (e) {
      notify(
        `Delete failed${e instanceof Error ? ` — ${e.message}` : ""}`,
        "error",
      );
    } finally {
      setBusy(null);
    }
  };

  const handleEmpty = async () => {
    if (!items || items.length === 0) return;
    if (
      typeof window !== "undefined" &&
      !window.confirm(
        `Permanently delete all ${items.length} items from trash? This can't be undone.`,
      )
    ) {
      return;
    }
    setBusy("__empty__");
    try {
      const res = await backend.emptyTrash(activeSpace.id);
      notify(`Emptied trash — ${res.purged} items removed`, "info");
      setItems([]);
    } catch (e) {
      notify(
        `Empty trash failed${e instanceof Error ? ` — ${e.message}` : ""}`,
        "error",
      );
    } finally {
      setBusy(null);
    }
  };

  const isLoading = items === null;
  const isEmpty = !isLoading && (items?.length ?? 0) === 0;

  return (
    <>
      <AppHeader
        title="Trash"
        color="#6b7079"
        backHref="/"
        subtitle={
          isLoading
            ? "Loading…"
            : `${items?.length ?? 0} items · ${activeSpace.name}`
        }
        actions={
          !isEmpty && !isLoading ? (
            <button
              type="button"
              className="btn danger"
              onClick={handleEmpty}
              disabled={busy === "__empty__"}
            >
              {busy === "__empty__" ? "Emptying…" : "Empty trash"}
            </button>
          ) : null
        }
      />

      <main style={{ padding: "1.5rem", maxWidth: 960, margin: "0 auto" }}>
        {!isEmpty && !isLoading ? (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              gap: 6,
              marginBottom: 16,
            }}
          >
            <FilterChip
              active={filter === "all"}
              onClick={() => setFilter("all")}
            >
              All{" "}
              <span style={{ opacity: 0.55 }}>{items?.length ?? 0}</span>
            </FilterChip>
            {(
              Object.keys(KIND_META) as TrashKind[]
            ).map((k) =>
              countsByKind[k] ? (
                <FilterChip
                  key={k}
                  active={filter === k}
                  onClick={() => setFilter(k)}
                >
                  {KIND_META[k].icon} {KIND_META[k].label}{" "}
                  <span style={{ opacity: 0.55 }}>{countsByKind[k]}</span>
                </FilterChip>
              ) : null,
            )}
          </div>
        ) : null}

        {isLoading ? (
          <div className="empty-state">Loading trash…</div>
        ) : isEmpty ? (
          <div className="empty-state">
            <div style={{ fontSize: 32, marginBottom: 8 }}>🗑️</div>
            <div style={{ fontWeight: 600, marginBottom: 4 }}>
              Trash is empty
            </div>
            <div style={{ color: "var(--text-muted)" }}>
              Anything you delete from Docs, Notes, Calendar, Drive,
              Sheets or Slides will land here for safekeeping.
            </div>
          </div>
        ) : (
          <ul
            style={{
              listStyle: "none",
              padding: 0,
              margin: 0,
              display: "flex",
              flexDirection: "column",
              gap: 6,
            }}
          >
            {filtered.map((item) => (
              <TrashRow
                key={item.id}
                item={item}
                busy={busy === item.id}
                onRestore={() => handleRestore(item)}
                onPurge={() => handlePurge(item)}
              />
            ))}
          </ul>
        )}
      </main>
    </>
  );
}

function TrashRow({
  item,
  busy,
  onRestore,
  onPurge,
}: {
  item: BackendTrashItem;
  busy: boolean;
  onRestore: () => void;
  onPurge: () => void;
}) {
  const meta = KIND_META[item.kind];
  const when = new Date(item.deleted_at);
  return (
    <li
      style={{
        display: "flex",
        alignItems: "center",
        gap: 12,
        padding: "10px 14px",
        borderRadius: 10,
        border: "1px solid var(--border)",
        background: "var(--surface)",
      }}
    >
      <span
        aria-hidden
        style={{
          width: 32,
          height: 32,
          borderRadius: 8,
          background: `${meta.color}22`,
          color: meta.color,
          display: "grid",
          placeItems: "center",
          fontSize: 16,
          flexShrink: 0,
        }}
      >
        {meta.icon}
      </span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div
          style={{
            fontWeight: 500,
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {item.title || `(untitled ${meta.label.toLowerCase()})`}
        </div>
        <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
          {meta.label} · deleted {formatRelative(when)}
        </div>
      </div>
      <button
        type="button"
        className="btn ghost"
        onClick={onRestore}
        disabled={busy}
        title="Restore"
      >
        {busy ? "…" : "Restore"}
      </button>
      <button
        type="button"
        className="btn danger"
        onClick={onPurge}
        disabled={busy}
        title="Delete forever"
      >
        Delete
      </button>
    </li>
  );
}

function FilterChip({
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
        padding: "4px 10px",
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

function formatRelative(d: Date): string {
  const now = Date.now();
  const diff = now - d.getTime();
  const minutes = Math.floor(diff / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return d.toLocaleDateString();
}
