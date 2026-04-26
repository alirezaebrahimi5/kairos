"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import type { Slide } from "@/lib/types";
import { PlusIcon, TrashIcon } from "@/components/Icons";
import { SlideCanvas } from "@/components/SlideCanvas";

const BG_CHOICES = [
  "#1a73e8",
  "#34a853",
  "#ea4335",
  "#fbbc04",
  "#a142f4",
  "#12b5cb",
  "#202124",
  "#ffffff",
];

function uid(): string {
  return (
    Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
  ).toUpperCase();
}

function DeckEditorInner() {
  const params = useSearchParams();
  const id = params.get("id") ?? "";
  const router = useRouter();
  const { spaceData, upsertDeck, deleteDeck, ready } = useStore();
  const app = getApp("slides")!;

  const deck = useMemo(
    () => spaceData.decks.find((d) => d.id === id),
    [spaceData.decks, id]
  );

  const [title, setTitle] = useState(deck?.title ?? "");
  const [slides, setSlides] = useState<Slide[]>(deck?.slides ?? []);
  const [activeIdx, setActiveIdx] = useState(0);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const loadedRef = useRef(false);

  useEffect(() => {
    if (deck && !loadedRef.current) {
      setTitle(deck.title);
      setSlides(deck.slides);
      loadedRef.current = true;
    }
  }, [deck]);

  useEffect(() => {
    if (!loadedRef.current || !deck) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      upsertDeck({ id: deck.id, title, slides });
    }, 400);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [title, slides, deck, upsertDeck]);

  useEffect(() => {
    if (ready && !deck) router.replace("/slides");
  }, [ready, deck, router]);

  if (!deck) {
    return (
      <main style={{ padding: "2rem", textAlign: "center" }}>
        <p className="muted">Loading…</p>
      </main>
    );
  }

  const current = slides[activeIdx];
  const isDark = (color: string) => {
    if (!/^#([0-9a-f]{6})$/i.test(color)) return true;
    const r = parseInt(color.slice(1, 3), 16);
    const g = parseInt(color.slice(3, 5), 16);
    const b = parseInt(color.slice(5, 7), 16);
    return r * 0.299 + g * 0.587 + b * 0.114 < 180;
  };

  function updateSlide(patch: Partial<Slide>) {
    setSlides((prev) =>
      prev.map((s, i) => (i === activeIdx ? { ...s, ...patch } : s))
    );
  }

  function addSlide() {
    const s: Slide = {
      id: uid(),
      title: "New slide",
      body: "",
      background: current?.background ?? "#1a73e8",
    };
    setSlides((prev) => [...prev, s]);
    setActiveIdx(slides.length);
  }

  function removeSlide(idx: number) {
    if (slides.length <= 1) return;
    setSlides((prev) => prev.filter((_, i) => i !== idx));
    setActiveIdx((i) => Math.max(0, i - (idx <= i ? 1 : 0)));
  }

  return (
    <>
      <AppHeader
        title={title || "Untitled"}
        icon={app.icon}
        color={app.color}
        backHref="/slides"
        actions={
          <button
            className="btn danger"
            type="button"
            onClick={() => {
              if (confirm(`Delete "${deck.title}"?`)) {
                deleteDeck(deck.id);
                router.replace("/slides");
              }
            }}
          >
            <TrashIcon width={16} height={16} /> Delete
          </button>
        }
      />
      <main
        style={{
          display: "grid",
          gridTemplateColumns: "200px 1fr",
          height: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            padding: "0.75rem",
            overflow: "auto",
            background: "var(--surface)",
          }}
        >
          {slides.map((s, i) => (
            <div
              key={s.id}
              style={{ position: "relative", marginBottom: 10 }}
            >
              <button
                type="button"
                onClick={() => setActiveIdx(i)}
                style={{
                  width: "100%",
                  aspectRatio: "16 / 9",
                  background: s.background,
                  color: isDark(s.background) ? "#fff" : "#111",
                  borderRadius: 8,
                  border:
                    activeIdx === i
                      ? "2px solid var(--accent)"
                      : "1px solid var(--border)",
                  padding: 8,
                  textAlign: "left",
                  cursor: "pointer",
                  overflow: "hidden",
                  fontSize: 10,
                  display: "flex",
                  flexDirection: "column",
                  justifyContent: "center",
                }}
              >
                <div
                  style={{
                    fontWeight: 700,
                    fontSize: 10,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  {s.title || "(untitled)"}
                </div>
                <div
                  style={{
                    fontSize: 8,
                    opacity: 0.8,
                    display: "-webkit-box",
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: "vertical",
                    overflow: "hidden",
                  }}
                >
                  {s.body}
                </div>
              </button>
              <div
                style={{
                  position: "absolute",
                  top: 4,
                  right: 4,
                  background: "rgba(0,0,0,0.4)",
                  color: "#fff",
                  borderRadius: 999,
                  padding: "1px 6px",
                  fontSize: 10,
                }}
              >
                {i + 1}
              </div>
              {slides.length > 1 ? (
                <button
                  type="button"
                  aria-label="Remove slide"
                  className="btn icon"
                  onClick={() => removeSlide(i)}
                  style={{
                    position: "absolute",
                    bottom: 4,
                    right: 4,
                    width: 22,
                    height: 22,
                    background: "rgba(0,0,0,0.4)",
                    color: "#fff",
                  }}
                >
                  <TrashIcon width={12} height={12} />
                </button>
              ) : null}
            </div>
          ))}
          <button
            className="btn"
            type="button"
            onClick={addSlide}
            style={{ width: "100%", justifyContent: "center" }}
          >
            <PlusIcon width={16} height={16} /> Add slide
          </button>
        </aside>

        <section
          style={{
            padding: "1.5rem",
            display: "flex",
            flexDirection: "column",
            gap: 12,
            overflow: "auto",
          }}
        >
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Deck title"
            style={{
              border: "none",
              background: "transparent",
              fontSize: "1.2rem",
              fontWeight: 600,
              padding: 0,
            }}
          />
          {current ? (
            <>
              <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                <input
                  value={current.title}
                  onChange={(e) => updateSlide({ title: e.target.value })}
                  placeholder="Slide title"
                  style={{
                    flex: 1,
                    border: "none",
                    background: "transparent",
                    fontSize: "1.3rem",
                    fontWeight: 600,
                    padding: 0,
                    color: "var(--text)",
                  }}
                />
              </div>
              <SlideCanvas slide={current} onChange={(patch) => updateSlide(patch)} />
              <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Background:
                </span>
                {BG_CHOICES.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => updateSlide({ background: c })}
                    aria-label={`Background ${c}`}
                    style={{
                      width: 24,
                      height: 24,
                      borderRadius: 999,
                      background: c,
                      border:
                        current.background === c
                          ? "3px solid var(--text)"
                          : "2px solid var(--border)",
                    }}
                  />
                ))}
              </div>
            </>
          ) : null}
        </section>
      </main>
    </>
  );
}

export default function DeckEditorPage() {
  return (
    <Suspense
      fallback={
        <main style={{ padding: "2rem", textAlign: "center" }}>
          <p className="muted">Loading…</p>
        </main>
      }
    >
      <DeckEditorInner />
    </Suspense>
  );
}
