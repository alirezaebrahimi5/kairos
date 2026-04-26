"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useStore } from "@/lib/store";
import { useAuth } from "@/lib/auth";
import { APPS } from "@/lib/apps";
import {
  ChevronDownIcon,
  CheckIcon,
  CloseIcon,
  HomeIcon,
  MoonIcon,
  PlusIcon,
  SunIcon,
  TrashIcon,
  WaffleIcon,
} from "./Icons";

const EMOJI_CHOICES = ["🏡", "💼", "🎓", "🎨", "🚀", "🧪", "❤️", "🌱", "🧘", "🎯"];
const COLOR_CHOICES = [
  "#1a73e8",
  "#34a853",
  "#ea4335",
  "#fbbc04",
  "#a142f4",
  "#12b5cb",
  "#f29900",
  "#e91e63",
];

export function TopBar() {
  const {
    theme,
    toggleTheme,
    state,
    activeSpace,
    switchSpace,
    createSpace,
    updateSpace,
    deleteSpace,
    importIntoActiveSpace,
  } = useStore();
  const { user, authRequired, logout } = useAuth();
  const pathname = usePathname();

  const [spaceMenuOpen, setSpaceMenuOpen] = useState(false);
  const [appMenuOpen, setAppMenuOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [importing, setImporting] = useState(false);
  const [spaceDialog, setSpaceDialog] = useState<
    null | { mode: "create" } | { mode: "edit"; id: string }
  >(null);

  const spaceMenuRef = useRef<HTMLDivElement | null>(null);
  const appMenuRef = useRef<HTMLDivElement | null>(null);
  const userMenuRef = useRef<HTMLDivElement | null>(null);
  const importInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      const t = e.target as Node;
      if (spaceMenuRef.current && !spaceMenuRef.current.contains(t)) {
        setSpaceMenuOpen(false);
      }
      if (appMenuRef.current && !appMenuRef.current.contains(t)) {
        setAppMenuOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(t)) {
        setUserMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const showUserMenu = authRequired && user && !user.anonymous;
  const userInitial = (user?.displayName || user?.email || "?").trim().charAt(0).toUpperCase();

  return (
    <>
      <header
        style={{
          position: "sticky",
          top: 0,
          zIndex: 50,
          display: "flex",
          alignItems: "center",
          gap: "0.75rem",
          padding: "0.625rem 1rem",
          background: "var(--bg)",
          borderBottom: "1px solid var(--border)",
          backdropFilter: "saturate(1.2) blur(4px)",
        }}
      >
        <Link
          href="/"
          className="btn ghost"
          style={{ padding: "0.35rem 0.5rem", gap: "0.5rem" }}
          aria-label="Home"
        >
          <div
            style={{
              width: 28,
              height: 28,
              borderRadius: 8,
              background:
                "linear-gradient(135deg, var(--brand-blue), var(--brand-purple))",
              display: "grid",
              placeItems: "center",
              color: "#fff",
              fontWeight: 700,
              fontSize: 14,
            }}
          >
            K
          </div>
          <strong style={{ letterSpacing: 0.2, fontSize: "1rem" }}>
            Kairos
          </strong>
        </Link>

        <div ref={spaceMenuRef} style={{ position: "relative" }}>
          <button
            type="button"
            className="btn ghost"
            onClick={() => setSpaceMenuOpen((v) => !v)}
            aria-haspopup="menu"
            aria-expanded={spaceMenuOpen}
            style={{
              paddingLeft: "0.5rem",
              borderRadius: 999,
              border: "1px solid var(--border)",
            }}
          >
            <span
              style={{
                width: 22,
                height: 22,
                borderRadius: 999,
                display: "grid",
                placeItems: "center",
                background: activeSpace.color,
                color: "#fff",
                fontSize: 13,
              }}
            >
              {activeSpace.emoji}
            </span>
            <span style={{ fontWeight: 500 }}>{activeSpace.name}</span>
            <ChevronDownIcon width={16} height={16} />
          </button>

          {spaceMenuOpen ? (
            <div
              role="menu"
              className="card"
              style={{
                position: "absolute",
                top: "calc(100% + 6px)",
                left: 0,
                minWidth: 260,
                padding: 6,
                boxShadow: "var(--shadow-lg)",
                zIndex: 60,
              }}
            >
              <div
                style={{
                  fontSize: 12,
                  color: "var(--text-muted)",
                  padding: "6px 10px",
                }}
              >
                Switch space
              </div>
              {state.spaces.map((sp) => (
                <div
                  key={sp.id}
                  role="menuitem"
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 8,
                    padding: "8px 10px",
                    borderRadius: 8,
                    cursor: "pointer",
                    background:
                      sp.id === activeSpace.id ? "var(--bg-hover)" : "transparent",
                  }}
                  onClick={() => {
                    switchSpace(sp.id);
                    setSpaceMenuOpen(false);
                  }}
                >
                  <span
                    style={{
                      width: 26,
                      height: 26,
                      borderRadius: 999,
                      background: sp.color,
                      color: "#fff",
                      display: "grid",
                      placeItems: "center",
                    }}
                  >
                    {sp.emoji}
                  </span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 500 }}>{sp.name}</div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {Object.keys(state.dataBySpace[sp.id] ?? {}).length
                        ? "Active"
                        : "Empty"}
                    </div>
                  </div>
                  {sp.id === activeSpace.id ? (
                    <CheckIcon width={16} height={16} />
                  ) : null}
                  <button
                    type="button"
                    className="btn icon"
                    aria-label={`Edit ${sp.name}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      setSpaceDialog({ mode: "edit", id: sp.id });
                      setSpaceMenuOpen(false);
                    }}
                    style={{ width: 28, height: 28 }}
                    title="Edit space"
                  >
                    <svg
                      width={14}
                      height={14}
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={1.8}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M12 20h9" />
                      <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4z" />
                    </svg>
                  </button>
                </div>
              ))}
              <div
                style={{
                  borderTop: "1px solid var(--border)",
                  margin: "6px 0",
                }}
              />
              <button
                type="button"
                className="btn ghost"
                style={{ width: "100%", justifyContent: "flex-start" }}
                onClick={() => {
                  setSpaceDialog({ mode: "create" });
                  setSpaceMenuOpen(false);
                }}
              >
                <PlusIcon width={16} height={16} />
                New space
              </button>
              <button
                type="button"
                className="btn ghost"
                style={{ width: "100%", justifyContent: "flex-start" }}
                onClick={async () => {
                  setSpaceMenuOpen(false);
                  try {
                    const { backend } = await import("@/lib/backend");
                    const data = await backend.exportSpace(activeSpace.id);
                    const blob = new Blob([JSON.stringify(data, null, 2)], {
                      type: "application/json",
                    });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    const stamp = new Date().toISOString().replace(/[:.]/g, "-");
                    a.href = url;
                    a.download = `kairos-${activeSpace.name.replace(/\s+/g, "_")}-${stamp}.json`;
                    document.body.appendChild(a);
                    a.click();
                    a.remove();
                    URL.revokeObjectURL(url);
                  } catch (err) {
                    console.warn("[kairos] export failed", err);
                    window.alert(
                      "Export failed — is the backend running? See console for details.",
                    );
                  }
                }}
                title="Download a JSON snapshot of this space"
              >
                <svg
                  width={16}
                  height={16}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="7 10 12 15 17 10" />
                  <line x1="12" y1="15" x2="12" y2="3" />
                </svg>
                Export space
              </button>
              <button
                type="button"
                className="btn ghost"
                style={{ width: "100%", justifyContent: "flex-start" }}
                disabled={importing}
                onClick={() => {
                  setSpaceMenuOpen(false);
                  importInputRef.current?.click();
                }}
                title="Merge a previously exported JSON into this space"
              >
                <svg
                  width={16}
                  height={16}
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.8}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                  <polyline points="17 8 12 3 7 8" />
                  <line x1="12" y1="3" x2="12" y2="15" />
                </svg>
                {importing ? "Importing…" : "Import into space"}
              </button>
            </div>
          ) : null}
          <input
            ref={importInputRef}
            type="file"
            accept="application/json,.json"
            style={{ display: "none" }}
            onChange={async (e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (!file) return;
              setImporting(true);
              try {
                const text = await file.text();
                const parsed = JSON.parse(text);
                await importIntoActiveSpace(parsed);
              } catch (err) {
                const { notify } = await import("@/components/Toaster");
                notify(
                  `Import failed${err instanceof Error ? ` — ${err.message}` : ""}`,
                  "error",
                );
              } finally {
                setImporting(false);
              }
            }}
          />
        </div>

        <div style={{ flex: 1 }} />

        <button
          type="button"
          className="btn ghost"
          onClick={() =>
            window.dispatchEvent(new CustomEvent("kairos:palette"))
          }
          title="Search & commands (⌘K)"
          style={{
            gap: 8,
            paddingLeft: 10,
            paddingRight: 10,
            border: "1px solid var(--border)",
            borderRadius: 999,
            color: "var(--text-muted)",
          }}
        >
          <svg
            width={14}
            height={14}
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="M21 21l-4.3-4.3" />
          </svg>
          <span style={{ fontSize: 13 }}>Search</span>
          <kbd
            style={{
              fontSize: 10,
              padding: "1px 5px",
              border: "1px solid var(--border)",
              borderRadius: 4,
              background: "var(--surface-alt)",
            }}
          >
            ⌘K
          </kbd>
        </button>

        {pathname !== "/" ? (
          <Link href="/" className="btn icon" aria-label="Home" title="Home">
            <HomeIcon />
          </Link>
        ) : null}

        <button
          type="button"
          className="btn icon"
          aria-label="Toggle theme"
          title={theme === "light" ? "Switch to dark" : "Switch to light"}
          onClick={toggleTheme}
        >
          {theme === "light" ? <MoonIcon /> : <SunIcon />}
        </button>

        {showUserMenu ? (
          <div ref={userMenuRef} style={{ position: "relative" }}>
            <button
              type="button"
              className="btn icon"
              aria-label="Account"
              aria-haspopup="menu"
              aria-expanded={userMenuOpen}
              onClick={() => setUserMenuOpen((v) => !v)}
              title={user?.email ?? "Account"}
              style={{
                width: 32,
                height: 32,
                borderRadius: 999,
                background: "var(--surface-alt, var(--bg-elev-2))",
                color: "var(--text)",
                fontWeight: 600,
              }}
            >
              {userInitial}
            </button>
            {userMenuOpen ? (
              <div
                role="menu"
                className="card"
                style={{
                  position: "absolute",
                  top: "calc(100% + 6px)",
                  right: 0,
                  minWidth: 220,
                  padding: 6,
                  boxShadow: "var(--shadow-lg)",
                  zIndex: 60,
                }}
              >
                <div style={{ padding: "6px 10px" }}>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>
                    {user?.displayName || user?.email}
                  </div>
                  {user?.displayName ? (
                    <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                      {user.email}
                    </div>
                  ) : null}
                </div>
                <div style={{ borderTop: "1px solid var(--border)", margin: "4px 0" }} />
                <button
                  type="button"
                  className="btn ghost"
                  style={{ width: "100%", justifyContent: "flex-start" }}
                  onClick={() => {
                    setUserMenuOpen(false);
                    void logout();
                  }}
                >
                  Sign out
                </button>
              </div>
            ) : null}
          </div>
        ) : null}

        <div ref={appMenuRef} style={{ position: "relative" }}>
          <button
            type="button"
            className="btn icon"
            aria-label="App launcher"
            onClick={() => setAppMenuOpen((v) => !v)}
            title="Apps"
          >
            <WaffleIcon />
          </button>
          {appMenuOpen ? (
            <div
              className="card"
              style={{
                position: "absolute",
                top: "calc(100% + 6px)",
                right: 0,
                padding: 12,
                boxShadow: "var(--shadow-lg)",
                zIndex: 60,
              }}
            >
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(3, 80px)",
                  gap: 4,
                }}
              >
                {APPS.map((app) => (
                  <Link
                    key={app.id}
                    href={app.href}
                    onClick={() => setAppMenuOpen(false)}
                    style={{
                      display: "flex",
                      flexDirection: "column",
                      alignItems: "center",
                      gap: 6,
                      padding: "10px 6px",
                      borderRadius: 10,
                      color: "var(--text)",
                      textDecoration: "none",
                      textAlign: "center",
                    }}
                    className="app-launch-tile"
                  >
                    <div
                      style={{
                        width: 40,
                        height: 40,
                        borderRadius: 12,
                        background: `${app.color}22`,
                        color: app.color,
                        display: "grid",
                        placeItems: "center",
                      }}
                    >
                      {app.icon}
                    </div>
                    <span style={{ fontSize: 12 }}>{app.name}</span>
                  </Link>
                ))}
              </div>
              <style jsx>{`
                .app-launch-tile:hover {
                  background: var(--bg-hover);
                }
              `}</style>
            </div>
          ) : null}
        </div>
      </header>

      {spaceDialog ? (
        <SpaceDialog
          mode={spaceDialog.mode}
          space={
            spaceDialog.mode === "edit"
              ? state.spaces.find((s) => s.id === spaceDialog.id) ?? null
              : null
          }
          onClose={() => setSpaceDialog(null)}
          onSubmit={(payload, id) => {
            if (spaceDialog.mode === "create") {
              createSpace(payload);
            } else if (id) {
              updateSpace(id, payload);
            }
            setSpaceDialog(null);
          }}
          onDelete={
            spaceDialog.mode === "edit" && state.spaces.length > 1
              ? (id) => {
                  deleteSpace(id);
                  setSpaceDialog(null);
                }
              : undefined
          }
        />
      ) : null}
    </>
  );
}

function SpaceDialog({
  mode,
  space,
  onClose,
  onSubmit,
  onDelete,
}: {
  mode: "create" | "edit";
  space: { id: string; name: string; emoji: string; color: string } | null;
  onClose: () => void;
  onSubmit: (
    payload: { name: string; emoji: string; color: string },
    id?: string
  ) => void;
  onDelete?: (id: string) => void;
}) {
  const [name, setName] = useState(space?.name ?? "");
  const [emoji, setEmoji] = useState(space?.emoji ?? EMOJI_CHOICES[0]);
  const [color, setColor] = useState(space?.color ?? COLOR_CHOICES[0]);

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
        style={{
          width: "min(440px, 92vw)",
          boxShadow: "var(--shadow-lg)",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div
          className="spread"
          style={{ marginBottom: "0.75rem" }}
        >
          <h3 style={{ margin: 0 }}>
            {mode === "create" ? "Create space" : "Edit space"}
          </h3>
          <button className="btn icon" onClick={onClose} aria-label="Close">
            <CloseIcon />
          </button>
        </div>
        <div className="stack">
          <label className="stack" style={{ gap: 4 }}>
            <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Name
            </span>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Studies"
              autoFocus
            />
          </label>
          <div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6 }}>
              Emoji
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {EMOJI_CHOICES.map((e) => (
                <button
                  key={e}
                  type="button"
                  onClick={() => setEmoji(e)}
                  style={{
                    width: 34,
                    height: 34,
                    borderRadius: 8,
                    border:
                      emoji === e
                        ? "2px solid var(--accent)"
                        : "1px solid var(--border)",
                    background: "var(--surface)",
                  }}
                  aria-label={`Emoji ${e}`}
                >
                  {e}
                </button>
              ))}
            </div>
          </div>
          <div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6 }}>
              Color
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {COLOR_CHOICES.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setColor(c)}
                  style={{
                    width: 28,
                    height: 28,
                    borderRadius: 999,
                    background: c,
                    border:
                      color === c
                        ? "3px solid var(--text)"
                        : "2px solid transparent",
                  }}
                  aria-label={`Color ${c}`}
                />
              ))}
            </div>
          </div>
          <div className="spread" style={{ marginTop: 12 }}>
            {onDelete && space ? (
              <button
                className="btn danger"
                onClick={() => onDelete(space.id)}
                type="button"
              >
                <TrashIcon width={16} height={16} />
                Delete
              </button>
            ) : (
              <span />
            )}
            <div className="row">
              <button className="btn ghost" onClick={onClose} type="button">
                Cancel
              </button>
              <button
                className="btn primary"
                type="button"
                disabled={!name.trim()}
                onClick={() =>
                  onSubmit(
                    { name: name.trim() || "Space", emoji, color },
                    space?.id
                  )
                }
              >
                {mode === "create" ? "Create" : "Save"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
