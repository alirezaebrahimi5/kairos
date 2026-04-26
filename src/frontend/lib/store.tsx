"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type {
  AppState,
  CalendarEvent,
  Doc,
  DriveItem,
  Mail,
  Note,
  Sheet,
  SlideDeck,
  Space,
  SpaceData,
  Template,
  Theme,
} from "./types";
import {
  backend,
  toDeck,
  toDoc,
  toDriveItem,
  toEvent,
  toMail,
  toNote,
  toSheet,
  toSpace,
  type ImportSpaceResult,
  type SpaceExport,
} from "./backend";
import { ApiError, forgetEtag, getApiBase } from "./api";
import { enqueueMutation } from "./mutationQueue";
import { notify } from "@/components/Toaster";

// Versioned storage key — bump when the on-disk shape breaks backwards
// compatibility so we don't try to parse stale payloads.
const STORAGE_KEY = "kairos.state.v2";

function uid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  // Deterministic fallback for the (very rare) SSR path without crypto.
  // Only used for placeholder state: real data always uses crypto.randomUUID
  // on the client.
  return "00000000-0000-4000-8000-" + Math.random().toString(16).slice(2, 14).padEnd(12, "0");
}

function isUuid(s: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s);
}

/**
 * Fire-and-forget wrapper. The store updates local state synchronously for
 * a snappy UI; the backend call happens in the background. On failure we
 * surface a toast so the user knows their write didn't stick — otherwise
 * optimistic UI silently lies to them.
 *
 * Failure modes:
 *
 *   - 401 (auth expired): the auth layer already redirected, so a toast
 *     would be redundant and noisy — skip it.
 *   - 409 stale write: the mutation queue already retried once with a
 *     fresh ETag. If the retry *also* failed we genuinely have a
 *     cross-tab / cross-device conflict, which is worth telling the
 *     user about. Otherwise 409s never reach this handler.
 *   - anything else: generic "couldn't save …" toast with whatever
 *     detail the server gave us.
 *
 * Future work: durable outbox + retry queue.
 */
function bg(p: Promise<unknown>, label: string): void {
  p.catch((e) => {
    console.warn(`[kairos] ${label} failed:`, e);
    if (e instanceof ApiError) {
      if (e.status === 401) {
        return;
      }
      if (e.status === 409) {
        notify(
          `Couldn't save ${humanizeLabel(label)} — another tab or device has newer changes. Reload to see the latest.`,
          "error",
        );
        return;
      }
    }
    const detail = errorMessage(e);
    notify(`Couldn't save ${humanizeLabel(label)}${detail ? ` — ${detail}` : ""}`, "error");
  });
}

/**
 * Schedule a mutating backend call via the per-resource coalescing
 * queue. Multiple calls for the same `(kind, id)` that arrive while
 * one is in flight are merged into a single follow-up request with
 * shallow-merged fields, eliminating the keystroke-level PATCH storm
 * that used to cause 409s on fast typing.
 */
function queueUpdate<P extends Record<string, unknown>, T>(
  key: string,
  patch: P,
  send: (patch: P) => Promise<T>,
  refetchUrl: string | null,
  label: string,
): void {
  bg(
    enqueueMutation<T>(key, patch, {
      send: (merged) => send(merged as P),
      refetch: refetchUrl
        ? async () => {
            const full = refetchUrl.startsWith("http")
              ? refetchUrl
              : `${getApiBase()}${refetchUrl}`;
            forgetEtag(full);
            // A plain GET through apiJson would re-cache the ETag,
            // but importing apiJson here creates a circular tangle.
            // We use `fetch` directly and just refresh the ETag.
            try {
              const res = await fetch(full, {
                credentials: "include",
                headers: { Accept: "application/json" },
              });
              const tag = res.headers.get("ETag");
              if (tag) {
                // Import lazily to avoid the cycle.
                const { rememberEtag } = await import("./api");
                rememberEtag(full, tag);
              }
            } catch {
              // Network blip — the retry will still fire and will
              // fail loudly if the resource is truly unreachable.
            }
          }
        : undefined,
    }),
    label,
  );
}

function humanizeLabel(label: string): string {
  // Turn "createDoc" / "updateDriveItem(abc)" into "create doc".
  const base = label.replace(/\(.*$/, "");
  return base
    .replace(/([A-Z])/g, " $1")
    .replace(/^\s+/, "")
    .toLowerCase();
}

function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message;
  if (typeof err === "string") return err;
  return "";
}

// ──────────────────────────────────────────────────────────────────
// Built-in templates (kept fully local for now)
// ──────────────────────────────────────────────────────────────────

function builtInTemplates(): Template[] {
  const now = Date.now();
  const mk = (t: Omit<Template, "id" | "createdAt" | "updatedAt">): Template => ({
    id: uid(),
    createdAt: now,
    updatedAt: now,
    builtIn: true,
    ...t,
  });
  return [
    mk({
      name: "Meeting notes",
      target: "doc",
      titlePattern: "{{date}} — Meeting",
      body:
        "# {{date}} — Meeting\n\n**Attendees:** \n**Agenda:**\n- \n\n## Discussion\n\n\n## Decisions\n- \n\n## Action items\n- [ ] \n",
      tags: ["meeting"],
    }),
    mk({
      name: "Weekly review",
      target: "doc",
      titlePattern: "{{date}} — Weekly review",
      body:
        "# Weekly review — {{date}}\n\n## Wins\n- \n\n## Challenges\n- \n\n## Next week\n- [ ] \n\n## Links\n- \n",
      tags: ["review"],
    }),
    mk({
      name: "Project brief",
      target: "doc",
      titlePattern: "Project — ",
      body:
        "# Project — \n\n**Owner:** \n**Status:** Draft\n\n## Goal\n\n\n## Success criteria\n- \n\n## Plan\n- [ ] \n\n## Open questions\n- \n",
      tags: ["project"],
    }),
    mk({ name: "Quick capture", target: "note", body: "" }),
    mk({
      name: "Idea",
      target: "note",
      titlePattern: "Idea — ",
      body: "## What\n\n\n## Why it matters\n\n\n## Next step\n- [ ] \n",
      tags: ["idea"],
    }),
    mk({
      name: "Book notes",
      target: "note",
      titlePattern: "Book — ",
      body:
        "**Author:** \n**Status:** Reading\n\n## Key ideas\n- \n\n## Quotes\n> \n\n## Actions\n- [ ] \n",
      tags: ["book"],
    }),
    mk({
      name: "Journal",
      target: "daily",
      body:
        "# {{date}}\n\n## 🎯 Focus\n- \n\n## 📝 Notes\n\n\n## ✅ Wins\n- \n\n## 🔗 Links\n- \n",
    }),
    mk({
      name: "Gratitude",
      target: "daily",
      body:
        "# {{date}}\n\n## 🙏 Three things I'm grateful for\n1. \n2. \n3. \n\n## 🌱 One thing I'll do differently\n- \n",
    }),
  ];
}

function emptySpaceData(): SpaceData {
  return {
    docs: [],
    sheets: [],
    decks: [],
    notes: [],
    drive: [],
    events: [],
    mail: [],
    templates: builtInTemplates(),
  };
}

// ──────────────────────────────────────────────────────────────────
// Initial / placeholder state
// ──────────────────────────────────────────────────────────────────

// Stable, deterministic value used by SSR and first client render. Real
// state arrives from the backend in a post-mount effect.
function placeholderState(): AppState {
  const personal: Space = {
    id: "00000000-0000-4000-8000-000000000001",
    name: "Personal",
    emoji: "🏡",
    color: "#1a73e8",
    createdAt: 0,
  };
  return {
    theme: "light",
    spaces: [personal],
    activeSpaceId: personal.id,
    dataBySpace: { [personal.id]: emptySpaceData() },
  };
}

type CachedState = {
  theme: Theme;
  activeSpaceId: string;
  templates: Record<string, Template[]>;
};

function loadCache(): CachedState | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as CachedState;
  } catch {
    return null;
  }
}

function saveCache(state: AppState): void {
  if (typeof window === "undefined") return;
  try {
    const templates: Record<string, Template[]> = {};
    for (const [sid, d] of Object.entries(state.dataBySpace)) {
      templates[sid] = d.templates;
    }
    const cached: CachedState = {
      theme: state.theme,
      activeSpaceId: state.activeSpaceId,
      templates,
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(cached));
  } catch {
    // ignore quota / serialization errors
  }
}

// ──────────────────────────────────────────────────────────────────
// Store context
// ──────────────────────────────────────────────────────────────────

type SyncStatus = "idle" | "connecting" | "online" | "offline";

type StoreCtx = {
  state: AppState;
  ready: boolean;
  sync: SyncStatus;
  theme: Theme;
  setTheme: (t: Theme) => void;
  toggleTheme: () => void;

  activeSpace: Space;
  spaceData: SpaceData;
  switchSpace: (id: string) => void;
  createSpace: (partial: Partial<Space>) => Space;
  updateSpace: (id: string, patch: Partial<Space>) => void;
  deleteSpace: (id: string) => void;
  exportActiveSpace: () => Promise<void>;
  importIntoActiveSpace: (payload: Partial<SpaceExport>) => Promise<ImportSpaceResult | null>;

  upsertDoc: (d: Partial<Doc> & { id?: string }) => Doc;
  deleteDoc: (id: string) => void;

  upsertSheet: (s: Partial<Sheet> & { id?: string }) => Sheet;
  deleteSheet: (id: string) => void;

  upsertDeck: (d: Partial<SlideDeck> & { id?: string }) => SlideDeck;
  deleteDeck: (id: string) => void;

  upsertNote: (n: Partial<Note> & { id?: string }) => Note;
  deleteNote: (id: string) => void;

  upsertDrive: (f: Partial<DriveItem> & { id?: string }) => DriveItem;
  deleteDrive: (id: string) => void;

  upsertEvent: (e: Partial<CalendarEvent> & { id?: string }) => CalendarEvent;
  deleteEvent: (id: string) => void;

  upsertMail: (m: Partial<Mail> & { id?: string }) => Mail;
  deleteMail: (id: string) => void;

  upsertTemplate: (t: Partial<Template> & { id?: string }) => Template;
  deleteTemplate: (id: string) => void;
};

const Ctx = createContext<StoreCtx | null>(null);

export function useStore(): StoreCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useStore must be used within <StoreProvider>");
  return ctx;
}

// ──────────────────────────────────────────────────────────────────
// Provider
// ──────────────────────────────────────────────────────────────────

export function StoreProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AppState>(() => placeholderState());
  const [ready, setReady] = useState(false);
  const [sync, setSync] = useState<SyncStatus>("connecting");
  const hydratedSpaces = useRef<Set<string>>(new Set());

  // ---------- load cached prefs + hydrate from backend ----------
  useEffect(() => {
    let cancelled = false;

    (async () => {
      const cache = loadCache();
      const health = await backend.health();
      if (cancelled) return;

      if (!health) {
        setSync("offline");
        // Offline: use placeholder state + cached prefs. Users still get a
        // working app, but nothing mutates will survive a reload.
        setState((s) => {
          const cachedTemplates = cache?.templates?.[s.activeSpaceId];
          const withTemplates = cachedTemplates
            ? { ...s.dataBySpace, [s.activeSpaceId]: { ...s.dataBySpace[s.activeSpaceId], templates: cachedTemplates } }
            : s.dataBySpace;
          return { ...s, theme: cache?.theme ?? s.theme, dataBySpace: withTemplates };
        });
        setReady(true);
        return;
      }

      setSync("online");
      let remote = await backend.listSpaces();

      if (remote.length === 0) {
        // Completely empty backend — seed a Personal space so we have
        // something to work with.
        const personal = await backend.createSpace({
          id: uid(),
          name: "Personal",
          emoji: "🏡",
          color: "#1a73e8",
        });
        remote = [personal];
      }

      if (cancelled) return;

      const spaces = remote.map(toSpace);
      const activeId =
        (cache?.activeSpaceId && spaces.find((s) => s.id === cache.activeSpaceId)?.id) ??
        spaces[0].id;

      const dataBySpace: Record<string, SpaceData> = {};
      for (const sp of spaces) {
        dataBySpace[sp.id] = {
          ...emptySpaceData(),
          templates: cache?.templates?.[sp.id] ?? builtInTemplates(),
        };
      }

      setState({
        theme: cache?.theme ?? "light",
        spaces,
        activeSpaceId: activeId,
        dataBySpace,
      });
      setReady(true);

      void hydrateSpace(activeId);
    })();

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ---------- per-space hydration ----------
  const hydrateSpace = useCallback(async (spaceId: string) => {
    if (hydratedSpaces.current.has(spaceId)) return;
    hydratedSpaces.current.add(spaceId);
    try {
      const [docs, notes, events, drive, mail, sheets, decks] = await Promise.all([
        backend.listDocs(spaceId),
        backend.listNotes(spaceId),
        backend.listEvents(spaceId),
        backend.listDrive(spaceId),
        backend.listMail(spaceId),
        backend.listSheets(spaceId),
        backend.listDecks(spaceId),
      ]);
      setState((s) => ({
        ...s,
        dataBySpace: {
          ...s.dataBySpace,
          [spaceId]: {
            ...s.dataBySpace[spaceId],
            docs: docs.map(toDoc),
            notes: notes.map(toNote),
            events: events.map(toEvent),
            drive: drive.map(toDriveItem),
            mail: mail.map(toMail),
            sheets: sheets.map(toSheet),
            decks: decks.map(toDeck),
          },
        },
      }));
      setSync("online");
    } catch (e) {
      console.warn("[kairos] hydrate failed", e);
      setSync("offline");
      hydratedSpaces.current.delete(spaceId);
    }
  }, []);

  // ---------- persist prefs cache ----------
  useEffect(() => {
    if (!ready) return;
    saveCache(state);
  }, [state, ready]);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.dataset.theme = state.theme;
    }
  }, [state.theme]);

  // ---------- theme ----------
  const setTheme = useCallback((theme: Theme) => {
    setState((s) => ({ ...s, theme }));
  }, []);
  const toggleTheme = useCallback(() => {
    setState((s) => ({ ...s, theme: s.theme === "light" ? "dark" : "light" }));
  }, []);

  // ---------- spaces ----------
  const switchSpace = useCallback(
    (id: string) => {
      setState((s) => {
        if (!s.spaces.find((x) => x.id === id)) return s;
        return { ...s, activeSpaceId: id };
      });
      void hydrateSpace(id);
    },
    [hydrateSpace],
  );

  const createSpace = useCallback((partial: Partial<Space>): Space => {
    const id = partial.id && isUuid(partial.id) ? partial.id : uid();
    const space: Space = {
      id,
      name: partial.name ?? "New Space",
      emoji: partial.emoji ?? "✨",
      color: partial.color ?? "#1a73e8",
      createdAt: Date.now(),
    };
    setState((s) => ({
      ...s,
      spaces: [...s.spaces, space],
      activeSpaceId: space.id,
      dataBySpace: { ...s.dataBySpace, [space.id]: emptySpaceData() },
    }));
    hydratedSpaces.current.add(space.id); // brand new — nothing to hydrate
    bg(
      backend.createSpace({
        id: space.id,
        name: space.name,
        emoji: space.emoji,
        color: space.color,
      }),
      `createSpace(${space.name})`,
    );
    return space;
  }, []);

  const updateSpace = useCallback((id: string, patch: Partial<Space>) => {
    setState((s) => ({
      ...s,
      spaces: s.spaces.map((sp) => (sp.id === id ? { ...sp, ...patch } : sp)),
    }));
    const backendPatch: { name?: string; emoji?: string; color?: string } = {};
    if (patch.name !== undefined) backendPatch.name = patch.name;
    if (patch.emoji !== undefined) backendPatch.emoji = patch.emoji;
    if (patch.color !== undefined) backendPatch.color = patch.color;
    if (Object.keys(backendPatch).length > 0) {
      queueUpdate(
        `space:${id}`,
        backendPatch,
        (p) => backend.updateSpace(id, p),
        `/api/v1/spaces/${id}`,
        `updateSpace(${id})`,
      );
    }
  }, []);

  const deleteSpace = useCallback((id: string) => {
    setState((s) => {
      if (s.spaces.length <= 1) return s;
      const remaining = s.spaces.filter((x) => x.id !== id);
      const nextActive =
        s.activeSpaceId === id ? remaining[0].id : s.activeSpaceId;
      const { [id]: _removed, ...rest } = s.dataBySpace;
      void _removed;
      return {
        ...s,
        spaces: remaining,
        activeSpaceId: nextActive,
        dataBySpace: rest,
      };
    });
    hydratedSpaces.current.delete(id);
    bg(backend.deleteSpace(id), `deleteSpace(${id})`);
  }, []);

  const exportActiveSpace = useCallback(async () => {
    const sp = state.spaces.find((s) => s.id === state.activeSpaceId);
    if (!sp) return;
    try {
      const data = await backend.exportSpace(sp.id);
      if (typeof window === "undefined") return;
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const safeName = sp.name.replace(/[^a-z0-9]+/gi, "-").toLowerCase() || "space";
      const today = new Date().toISOString().slice(0, 10);
      a.download = `kairos-${safeName}-${today}.json`;
      a.click();
      URL.revokeObjectURL(url);
      notify(`Exported ${sp.name}`, "success");
    } catch (e) {
      notify(
        `Export failed${e instanceof Error ? ` — ${e.message}` : ""}`,
        "error",
      );
    }
  }, [state.spaces, state.activeSpaceId]);

  const importIntoActiveSpace = useCallback(
    async (payload: Partial<SpaceExport>): Promise<ImportSpaceResult | null> => {
      const spaceId = state.activeSpaceId;
      const sp = state.spaces.find((s) => s.id === spaceId);
      if (!sp) return null;
      if (!payload || typeof payload !== "object") {
        notify("That doesn't look like a Kairos export", "error");
        return null;
      }
      try {
        const res = await backend.importSpace(spaceId, payload);
        // Force a fresh hydrate so imported rows appear in the UI.
        hydratedSpaces.current.delete(spaceId);
        await hydrateSpace(spaceId);
        const total = Object.values(res.imported).reduce(
          (a, b) => a + (b || 0),
          0,
        );
        const skipped = Object.values(res.skipped).reduce(
          (a, b) => a + (b || 0),
          0,
        );
        if (total === 0 && skipped === 0) {
          notify("Nothing to import from that file", "info");
        } else {
          notify(
            `Imported ${total} item${total === 1 ? "" : "s"} into ${sp.name}` +
              (skipped ? ` · skipped ${skipped} duplicates` : ""),
            "success",
          );
        }
        return res;
      } catch (e) {
        notify(
          `Import failed${e instanceof Error ? ` — ${e.message}` : ""}`,
          "error",
        );
        return null;
      }
    },
    [state.spaces, state.activeSpaceId, hydrateSpace],
  );

  // ---------- collection helpers ----------
  function mutateSpace(
    s: AppState,
    spaceId: string,
    fn: (d: SpaceData) => SpaceData,
  ): AppState {
    const cur = s.dataBySpace[spaceId] ?? emptySpaceData();
    return {
      ...s,
      dataBySpace: { ...s.dataBySpace, [spaceId]: fn(cur) },
    };
  }

  // ---------- docs ----------
  const upsertDoc = useCallback((d: Partial<Doc> & { id?: string }): Doc => {
    const now = Date.now();
    let result!: Doc;
    let isNew = false;
    let spaceId = "";
    setState((s) => {
      const active = s.activeSpaceId;
      spaceId = active;
      const existing = (s.dataBySpace[active]?.docs ?? []).find((x) => x.id === d.id);
      isNew = !existing;
      result = existing
        ? { ...existing, ...d, id: existing.id, updatedAt: now }
        : {
            id: d.id && isUuid(d.id) ? d.id : uid(),
            title: d.title ?? "Untitled document",
            content: d.content ?? "",
            createdAt: now,
            updatedAt: now,
          };
      return mutateSpace(s, active, (data) => ({
        ...data,
        docs: existing
          ? data.docs.map((x) => (x.id === existing.id ? result : x))
          : [result, ...data.docs],
      }));
    });
    if (isNew) {
      bg(
        backend.createDoc({
          id: result.id,
          space_id: spaceId,
          title: result.title,
          content: result.content,
        }),
        "createDoc",
      );
    } else {
      const patch: { title?: string; content?: string } = {};
      if (d.title !== undefined) patch.title = d.title;
      if (d.content !== undefined) patch.content = d.content;
      if (Object.keys(patch).length > 0) {
        queueUpdate(
          `doc:${result.id}`,
          patch,
          (p) => backend.updateDoc(result.id, p),
          `/api/v1/docs/${result.id}`,
          `updateDoc(${result.id})`,
        );
      }
    }
    return result;
  }, []);

  const deleteDoc = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        docs: d.docs.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteDoc(id), `deleteDoc(${id})`);
  }, []);

  // ---------- sheets ----------
  const upsertSheet = useCallback((d: Partial<Sheet> & { id?: string }): Sheet => {
    const now = Date.now();
    let result!: Sheet;
    let isNew = false;
    let spaceId = "";
    setState((s) => {
      const active = s.activeSpaceId;
      spaceId = active;
      const existing = (s.dataBySpace[active]?.sheets ?? []).find((x) => x.id === d.id);
      isNew = !existing;
      result = existing
        ? { ...existing, ...d, id: existing.id, updatedAt: now }
        : {
            id: d.id && isUuid(d.id) ? d.id : uid(),
            title: d.title ?? "Untitled sheet",
            rows: d.rows ?? 20,
            cols: d.cols ?? 8,
            cells: d.cells ?? {},
            createdAt: now,
            updatedAt: now,
          };
      return mutateSpace(s, active, (data) => ({
        ...data,
        sheets: existing
          ? data.sheets.map((x) => (x.id === existing.id ? result : x))
          : [result, ...data.sheets],
      }));
    });
    if (isNew) {
      bg(
        backend.createSheet({
          id: result.id,
          space_id: spaceId,
          title: result.title,
          rows: result.rows,
          cols: result.cols,
        }),
        "createSheet",
      );
      if (Object.keys(result.cells).length > 0) {
        bg(
          backend.updateSheet(result.id, { cells: result.cells }),
          "createSheet(cells)",
        );
      }
    } else {
      const patch: {
        title?: string;
        rows?: number;
        cols?: number;
        cells?: Record<string, string>;
      } = {};
      if (d.title !== undefined) patch.title = d.title;
      if (d.rows !== undefined) patch.rows = d.rows;
      if (d.cols !== undefined) patch.cols = d.cols;
      if (d.cells !== undefined) patch.cells = d.cells;
      if (Object.keys(patch).length > 0) {
        queueUpdate(
          `sheet:${result.id}`,
          patch,
          (p) => backend.updateSheet(result.id, p),
          `/api/v1/sheets/${result.id}`,
          `updateSheet(${result.id})`,
        );
      }
    }
    return result;
  }, []);

  const deleteSheet = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        sheets: d.sheets.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteSheet(id), `deleteSheet(${id})`);
  }, []);

  // ---------- decks ----------
  const upsertDeck = useCallback(
    (d: Partial<SlideDeck> & { id?: string }): SlideDeck => {
      const now = Date.now();
      let result!: SlideDeck;
      let isNew = false;
      let spaceId = "";
      setState((s) => {
        const active = s.activeSpaceId;
        spaceId = active;
        const existing = (s.dataBySpace[active]?.decks ?? []).find(
          (x) => x.id === d.id,
        );
        isNew = !existing;
        result = existing
          ? { ...existing, ...d, id: existing.id, updatedAt: now }
          : {
              id: d.id && isUuid(d.id) ? d.id : uid(),
              title: d.title ?? "Untitled deck",
              slides: d.slides ?? [],
              createdAt: now,
              updatedAt: now,
            };
        return mutateSpace(s, active, (data) => ({
          ...data,
          decks: existing
            ? data.decks.map((x) => (x.id === existing.id ? result : x))
            : [result, ...data.decks],
        }));
      });
      if (isNew) {
        bg(
          (async () => {
            await backend.createDeck({
              id: result.id,
              space_id: spaceId,
              title: result.title,
            });
            // Backend adds a default title slide; we ignore that for now —
            // it will be picked up on next hydrate.
          })(),
          "createDeck",
        );
      } else if (d.title !== undefined) {
        queueUpdate(
          `deck:${result.id}`,
          { title: d.title },
          (p) => backend.updateDeck(result.id, p),
          `/api/v1/decks/${result.id}`,
          `updateDeck(${result.id})`,
        );
      }
      return result;
    },
    [],
  );

  const deleteDeck = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        decks: d.decks.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteDeck(id), `deleteDeck(${id})`);
  }, []);

  // ---------- notes ----------
  const upsertNote = useCallback((d: Partial<Note> & { id?: string }): Note => {
    const now = Date.now();
    let result!: Note;
    let isNew = false;
    let spaceId = "";
    setState((s) => {
      const active = s.activeSpaceId;
      spaceId = active;
      const existing = (s.dataBySpace[active]?.notes ?? []).find((x) => x.id === d.id);
      isNew = !existing;
      result = existing
        ? { ...existing, ...d, id: existing.id, updatedAt: now }
        : {
            id: d.id && isUuid(d.id) ? d.id : uid(),
            title: d.title ?? "Untitled note",
            body: d.body ?? "",
            tags: d.tags ?? [],
            createdAt: now,
            updatedAt: now,
          };
      return mutateSpace(s, active, (data) => ({
        ...data,
        notes: existing
          ? data.notes.map((x) => (x.id === existing.id ? result : x))
          : [result, ...data.notes],
      }));
    });
    if (isNew) {
      bg(
        backend.createNote({
          id: result.id,
          space_id: spaceId,
          title: result.title,
          body: result.body,
          tags: result.tags,
        }),
        "createNote",
      );
    } else {
      const patch: { title?: string; body?: string; tags?: string[] } = {};
      if (d.title !== undefined) patch.title = d.title;
      if (d.body !== undefined) patch.body = d.body;
      if (d.tags !== undefined) patch.tags = d.tags;
      if (Object.keys(patch).length > 0) {
        queueUpdate(
          `note:${result.id}`,
          patch,
          (p) => backend.updateNote(result.id, p),
          `/api/v1/notes/${result.id}`,
          `updateNote(${result.id})`,
        );
      }
    }
    return result;
  }, []);

  const deleteNote = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        notes: d.notes.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteNote(id), `deleteNote(${id})`);
  }, []);

  // ---------- drive ----------
  const upsertDrive = useCallback(
    (d: Partial<DriveItem> & { id?: string }): DriveItem => {
      const now = Date.now();
      let result!: DriveItem;
      let isNew = false;
      let spaceId = "";
      setState((s) => {
        const active = s.activeSpaceId;
        spaceId = active;
        const existing = (s.dataBySpace[active]?.drive ?? []).find(
          (x) => x.id === d.id,
        );
        isNew = !existing;
        result = existing
          ? { ...existing, ...d, id: existing.id, updatedAt: now }
          : {
              id: d.id && isUuid(d.id) ? d.id : uid(),
              name: d.name ?? "Untitled",
              kind: d.kind ?? "file",
              parentId: d.parentId ?? null,
              mime: d.mime,
              size: d.size,
              content: d.content,
              createdAt: now,
              updatedAt: now,
            };
        return mutateSpace(s, active, (data) => ({
          ...data,
          drive: existing
            ? data.drive.map((x) => (x.id === existing.id ? result : x))
            : [result, ...data.drive],
        }));
      });
      if (isNew) {
        if (result.kind === "folder") {
          bg(
            backend.createFolder({
              id: result.id,
              space_id: spaceId,
              name: result.name,
              parent_id: result.parentId,
            }),
            "createFolder",
          );
        } else {
          bg(
            backend.createFile({
              id: result.id,
              space_id: spaceId,
              name: result.name,
              parent_id: result.parentId,
              content: result.content ?? "",
              mime_type: result.mime ?? "text/plain",
            }),
            "createFile",
          );
        }
      } else {
        const patch: {
          name?: string;
          parent_id?: string | null;
          move?: boolean;
          content?: string;
          mime_type?: string;
        } = {};
        if (d.name !== undefined) patch.name = d.name;
        if (d.parentId !== undefined) {
          patch.parent_id = d.parentId;
          patch.move = true;
        }
        if (d.content !== undefined) patch.content = d.content;
        if (d.mime !== undefined) patch.mime_type = d.mime;
        if (Object.keys(patch).length > 0) {
          queueUpdate(
            `drive:${result.id}`,
            patch,
            (p) => backend.updateDriveItem(result.id, p),
            `/api/v1/drive/${result.id}`,
            `updateDriveItem(${result.id})`,
          );
        }
      }
      return result;
    },
    [],
  );

  const deleteDrive = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => {
        // Cascade: drop children of deleted folders from local state too
        // (backend already does this via ON DELETE CASCADE).
        const toRemove = new Set<string>([id]);
        let changed = true;
        while (changed) {
          changed = false;
          for (const item of d.drive) {
            if (item.parentId && toRemove.has(item.parentId) && !toRemove.has(item.id)) {
              toRemove.add(item.id);
              changed = true;
            }
          }
        }
        return {
          ...d,
          drive: d.drive.filter((x) => !toRemove.has(x.id)),
        };
      }),
    );
    bg(backend.deleteDriveItem(id), `deleteDriveItem(${id})`);
  }, []);

  // ---------- events ----------
  const upsertEvent = useCallback(
    (d: Partial<CalendarEvent> & { id?: string }): CalendarEvent => {
      let result!: CalendarEvent;
      let isNew = false;
      let spaceId = "";
      setState((s) => {
        const active = s.activeSpaceId;
        spaceId = active;
        const existing = (s.dataBySpace[active]?.events ?? []).find(
          (x) => x.id === d.id,
        );
        isNew = !existing;
        result = existing
          ? { ...existing, ...d, id: existing.id }
          : {
              id: d.id && isUuid(d.id) ? d.id : uid(),
              title: d.title ?? "Untitled event",
              description: d.description,
              start: d.start ?? new Date().toISOString(),
              end:
                d.end ??
                new Date(Date.now() + 60 * 60 * 1000).toISOString(),
              color: d.color ?? "#1a73e8",
              location: d.location,
              allDay: d.allDay,
            };
        return mutateSpace(s, active, (data) => ({
          ...data,
          events: existing
            ? data.events.map((x) => (x.id === existing.id ? result : x))
            : [result, ...data.events],
        }));
      });
      if (isNew) {
        bg(
          backend.createEvent({
            id: result.id,
            space_id: spaceId,
            title: result.title,
            starts_at: result.start,
            ends_at: result.end,
            description: result.description ?? "",
            location: result.location ?? "",
            color: result.color,
            all_day: result.allDay ?? false,
          }),
          "createEvent",
        );
      } else {
        const patch: {
          title?: string;
          starts_at?: string;
          ends_at?: string;
          description?: string;
          location?: string;
          color?: string;
          all_day?: boolean;
        } = {};
        if (d.title !== undefined) patch.title = d.title;
        if (d.start !== undefined) patch.starts_at = d.start;
        if (d.end !== undefined) patch.ends_at = d.end;
        if (d.description !== undefined) patch.description = d.description;
        if (d.location !== undefined) patch.location = d.location;
        if (d.color !== undefined) patch.color = d.color;
        if (d.allDay !== undefined) patch.all_day = d.allDay;
        if (Object.keys(patch).length > 0) {
          queueUpdate(
            `event:${result.id}`,
            patch,
            (p) => backend.updateEvent(result.id, p),
            `/api/v1/events/${result.id}`,
            `updateEvent(${result.id})`,
          );
        }
      }
      return result;
    },
    [],
  );

  const deleteEvent = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        events: d.events.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteEvent(id), `deleteEvent(${id})`);
  }, []);

  // ---------- mail ----------
  const upsertMail = useCallback((d: Partial<Mail> & { id?: string }): Mail => {
    let result!: Mail;
    let isNew = false;
    let spaceId = "";
    setState((s) => {
      const active = s.activeSpaceId;
      spaceId = active;
      const existing = (s.dataBySpace[active]?.mail ?? []).find((x) => x.id === d.id);
      isNew = !existing;
      result = existing
        ? { ...existing, ...d, id: existing.id }
        : {
            id: d.id && isUuid(d.id) ? d.id : uid(),
            from: d.from ?? "you@kairos.app",
            to: d.to ?? "",
            subject: d.subject ?? "(no subject)",
            body: d.body ?? "",
            date: d.date ?? Date.now(),
            read: d.read ?? false,
            starred: d.starred ?? false,
            folder: d.folder ?? "inbox",
          };
      return mutateSpace(s, active, (data) => ({
        ...data,
        mail: existing
          ? data.mail.map((x) => (x.id === existing.id ? result : x))
          : [result, ...data.mail],
      }));
    });
    if (isNew) {
      const createFn =
        result.folder === "sent" ? backend.sendMail : backend.draftMail;
      bg(
        createFn.call(backend, {
          id: result.id,
          space_id: spaceId,
          sender: result.from,
          recipient: result.to,
          subject: result.subject,
          body: result.body,
        }),
        "createMail",
      );
    } else {
      const patch: {
        subject?: string;
        body?: string;
        recipient?: string;
        read?: boolean;
        starred?: boolean;
        folder?: Mail["folder"];
      } = {};
      if (d.subject !== undefined) patch.subject = d.subject;
      if (d.body !== undefined) patch.body = d.body;
      if (d.to !== undefined) patch.recipient = d.to;
      if (d.read !== undefined) patch.read = d.read;
      if (d.starred !== undefined) patch.starred = d.starred;
      if (d.folder !== undefined) patch.folder = d.folder;
      if (Object.keys(patch).length > 0) {
        queueUpdate(
          `mail:${result.id}`,
          patch,
          (p) => backend.updateMail(result.id, p),
          `/api/v1/mail/${result.id}`,
          `updateMail(${result.id})`,
        );
      }
    }
    return result;
  }, []);

  const deleteMail = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        mail: d.mail.filter((x) => x.id !== id),
      })),
    );
    bg(backend.deleteMail(id), `deleteMail(${id})`);
  }, []);

  // ---------- templates (local-only for now — see ROADMAP.md) ----------
  const upsertTemplate = useCallback(
    (d: Partial<Template> & { id?: string }): Template => {
      const now = Date.now();
      let result!: Template;
      setState((s) => {
        const active = s.activeSpaceId;
        const existing = (s.dataBySpace[active]?.templates ?? []).find(
          (x) => x.id === d.id,
        );
        result = existing
          ? { ...existing, ...d, id: existing.id, updatedAt: now }
          : {
              id: d.id && isUuid(d.id) ? d.id : uid(),
              name: d.name ?? "Untitled template",
              target: d.target ?? "note",
              titlePattern: d.titlePattern,
              body: d.body ?? "",
              tags: d.tags,
              builtIn: false,
              createdAt: now,
              updatedAt: now,
            };
        return mutateSpace(s, active, (data) => ({
          ...data,
          templates: existing
            ? data.templates.map((x) => (x.id === existing.id ? result : x))
            : [result, ...data.templates],
        }));
      });
      return result;
    },
    [],
  );

  const deleteTemplate = useCallback((id: string) => {
    setState((s) =>
      mutateSpace(s, s.activeSpaceId, (d) => ({
        ...d,
        templates: d.templates.filter((x) => x.id !== id),
      })),
    );
  }, []);

  const value = useMemo<StoreCtx>(() => {
    const activeSpace =
      state.spaces.find((s) => s.id === state.activeSpaceId) ?? state.spaces[0];
    const spaceData =
      state.dataBySpace[activeSpace.id] ?? emptySpaceData();
    return {
      state,
      ready,
      sync,
      theme: state.theme,
      setTheme,
      toggleTheme,
      activeSpace,
      spaceData,
      switchSpace,
      createSpace,
      updateSpace,
      deleteSpace,
      exportActiveSpace,
      importIntoActiveSpace,
      upsertDoc,
      deleteDoc,
      upsertSheet,
      deleteSheet,
      upsertDeck,
      deleteDeck,
      upsertNote,
      deleteNote,
      upsertDrive,
      deleteDrive,
      upsertEvent,
      deleteEvent,
      upsertMail,
      deleteMail,
      upsertTemplate,
      deleteTemplate,
    };
  }, [
    state,
    ready,
    sync,
    setTheme,
    toggleTheme,
    switchSpace,
    createSpace,
    updateSpace,
    deleteSpace,
    exportActiveSpace,
    importIntoActiveSpace,
    upsertDoc,
    deleteDoc,
    upsertSheet,
    deleteSheet,
    upsertDeck,
    deleteDeck,
    upsertNote,
    deleteNote,
    upsertDrive,
    deleteDrive,
    upsertEvent,
    deleteEvent,
    upsertMail,
    deleteMail,
    upsertTemplate,
    deleteTemplate,
  ]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
