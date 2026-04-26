"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { PlusIcon, SearchIcon, TrashIcon } from "@/components/Icons";
import { Markdown } from "@/components/Markdown";
import { Backlinks } from "@/components/Backlinks";
import { useLinkIndex } from "@/lib/useLinkIndex";
import { TemplatePicker } from "@/components/TemplatePicker";
import { SlashEditor } from "@/components/SlashEditor";
import { renderTemplate, renderTitle } from "@/lib/templates";

type ViewMode = "edit" | "split" | "preview";

export default function NotesPage() {
  const app = getApp("notes")!;
  const router = useRouter();
  const params = useSearchParams();
  const urlId = params.get("id");
  const { spaceData, upsertNote, deleteNote } = useStore();
  const index = useLinkIndex();

  const [activeId, setActiveId] = useState<string | null>(
    urlId ?? spaceData.notes[0]?.id ?? null,
  );
  const [q, setQ] = useState("");
  const [mode, setMode] = useState<ViewMode>("split");
  const [picking, setPicking] = useState(false);

  useEffect(() => {
    if (urlId && urlId !== activeId) setActiveId(urlId);
  }, [urlId, activeId]);

  const sorted = useMemo(
    () => [...spaceData.notes].sort((a, b) => b.updatedAt - a.updatedAt),
    [spaceData.notes],
  );

  const filtered = useMemo(() => {
    if (!q.trim()) return sorted;
    const needle = q.toLowerCase();
    return sorted.filter(
      (n) =>
        n.title.toLowerCase().includes(needle) ||
        n.body.toLowerCase().includes(needle) ||
        n.tags.join(" ").toLowerCase().includes(needle),
    );
  }, [sorted, q]);

  const active = useMemo(
    () => spaceData.notes.find((n) => n.id === activeId) ?? null,
    [spaceData.notes, activeId],
  );

  const [title, setTitle] = useState(active?.title ?? "");
  const [body, setBody] = useState(active?.body ?? "");
  const [tags, setTags] = useState<string>(active?.tags.join(", ") ?? "");
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (active && active.id !== lastIdRef.current) {
      setTitle(active.title);
      setBody(active.body);
      setTags(active.tags.join(", "));
      lastIdRef.current = active.id;
    }
    if (!active) lastIdRef.current = null;
  }, [active]);

  useEffect(() => {
    if (!active) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      upsertNote({
        id: active.id,
        title,
        body,
        tags: tags
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
      });
    }, 400);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [title, body, tags, active, upsertNote]);

  const onCreateFromLink = useCallback(
    (t: string) => {
      const n = upsertNote({ title: t, body: "", tags: [] });
      setActiveId(n.id);
      router.replace(`/notes?id=${n.id}`);
    },
    [upsertNote, router],
  );

  return (
    <>
      <AppHeader
        title="Notes"
        icon={app.icon}
        color={app.color}
        actions={
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <ModeToggle value={mode} onChange={setMode} />
            <button
              className="btn primary"
              type="button"
              onClick={() => setPicking(true)}
            >
              <PlusIcon width={16} height={16} /> New note
            </button>
          </div>
        }
      />
      <TemplatePicker
        target="note"
        open={picking}
        onClose={() => setPicking(false)}
        onPick={(tpl) => {
          setPicking(false);
          const n = upsertNote({
            title: tpl
              ? renderTitle(tpl, { title: "Untitled note" }) || "Untitled note"
              : "Untitled note",
            body: tpl ? renderTemplate(tpl.body) : "",
            tags: tpl?.tags ?? [],
          });
          setActiveId(n.id);
          router.replace(`/notes?id=${n.id}`);
        }}
      />
      <main
        data-split="true"
        style={{
          display: "grid",
          gridTemplateColumns: "320px 1fr",
          minHeight: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            overflow: "auto",
          }}
        >
          <div
            style={{
              position: "sticky",
              top: 0,
              padding: "0.75rem",
              background: "var(--surface)",
              borderBottom: "1px solid var(--border)",
              zIndex: 1,
            }}
          >
            <div style={{ position: "relative" }}>
              <SearchIcon
                style={{
                  position: "absolute",
                  left: 10,
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "var(--text-muted)",
                }}
              />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search notes…"
                style={{ width: "100%", paddingLeft: 36 }}
              />
            </div>
          </div>
          {filtered.length === 0 ? (
            <div className="empty-state">No notes.</div>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {filtered.map((n) => (
                <li key={n.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setActiveId(n.id);
                      router.replace(`/notes?id=${n.id}`);
                    }}
                    style={{
                      width: "100%",
                      textAlign: "left",
                      padding: "0.75rem 1rem",
                      background:
                        activeId === n.id
                          ? "var(--accent-weak)"
                          : "transparent",
                      border: "none",
                      borderBottom: "1px solid var(--border)",
                      cursor: "pointer",
                    }}
                  >
                    <div style={{ fontWeight: 600 }}>
                      {n.title || "Untitled"}
                    </div>
                    <div
                      style={{
                        fontSize: 12,
                        color: "var(--text-muted)",
                        whiteSpace: "nowrap",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                      }}
                    >
                      {n.body.slice(0, 80) || "(empty)"}
                    </div>
                    {n.tags.length > 0 ? (
                      <div
                        style={{
                          display: "flex",
                          gap: 4,
                          flexWrap: "wrap",
                          marginTop: 6,
                        }}
                      >
                        {n.tags.map((t) => (
                          <span key={t} className="chip">
                            {t}
                          </span>
                        ))}
                      </div>
                    ) : null}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section style={{ padding: "1.5rem", overflow: "auto" }}>
          {active ? (
            <div className="stack">
              <div className="spread">
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Title"
                  style={{
                    fontSize: "1.5rem",
                    fontWeight: 600,
                    border: "none",
                    background: "transparent",
                    flex: 1,
                  }}
                />
                <button
                  className="btn danger"
                  type="button"
                  onClick={() => {
                    if (confirm(`Delete "${active.title}"?`)) {
                      deleteNote(active.id);
                      setActiveId(null);
                      router.replace("/notes");
                    }
                  }}
                >
                  <TrashIcon width={16} height={16} /> Delete
                </button>
              </div>
              <input
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="Tags (comma-separated)"
                style={{ fontSize: 13 }}
              />
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: mode === "split" ? "1fr 1fr" : "1fr",
                  gap: mode === "split" ? 20 : 0,
                }}
              >
                {(mode === "edit" || mode === "split") && (
                  <SlashEditor
                    value={body}
                    onChange={setBody}
                    placeholder="Take a note… / for commands, [[ to link, # to tag."
                    extraTemplates={spaceData.templates.filter(
                      (t) => t.target === "note",
                    )}
                    style={{
                      minHeight: "50vh",
                      width: "100%",
                      fontSize: "1rem",
                      lineHeight: 1.6,
                      resize: "vertical",
                      padding: mode === "split" ? 12 : undefined,
                      border:
                        mode === "split"
                          ? "1px solid var(--border)"
                          : undefined,
                      borderRadius: mode === "split" ? 8 : undefined,
                      background: "transparent",
                      fontFamily:
                        "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
                    }}
                  />
                )}
                {(mode === "preview" || mode === "split") && (
                  <div
                    style={{
                      minHeight: "50vh",
                      padding: mode === "split" ? 12 : 0,
                      border:
                        mode === "split"
                          ? "1px solid var(--border)"
                          : undefined,
                      borderRadius: mode === "split" ? 8 : undefined,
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
                )}
              </div>
              <Backlinks kind="note" id={active.id} index={index} />
            </div>
          ) : (
            <div className="empty-state">
              Select a note or create a new one.
            </div>
          )}
        </section>
      </main>
    </>
  );
}

function ModeToggle({
  value,
  onChange,
}: {
  value: ViewMode;
  onChange: (v: ViewMode) => void;
}) {
  const opts: { v: ViewMode; label: string }[] = [
    { v: "edit", label: "Edit" },
    { v: "split", label: "Split" },
    { v: "preview", label: "Preview" },
  ];
  return (
    <div
      role="tablist"
      style={{
        display: "inline-flex",
        border: "1px solid var(--border)",
        borderRadius: 8,
        overflow: "hidden",
      }}
    >
      {opts.map((o) => (
        <button
          key={o.v}
          type="button"
          role="tab"
          aria-selected={value === o.v}
          onClick={() => onChange(o.v)}
          style={{
            padding: "6px 10px",
            fontSize: 13,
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
  );
}
