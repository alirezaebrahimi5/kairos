"use client";

import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { TrashIcon } from "@/components/Icons";
import { Backlinks } from "@/components/Backlinks";
import { useLinkIndex } from "@/lib/useLinkIndex";
import { RichDocEditor } from "@/components/RichDocEditor";

function DocEditorInner() {
  const params = useSearchParams();
  const id = params.get("id") ?? "";
  const router = useRouter();
  const { spaceData, upsertDoc, deleteDoc, ready, activeSpace } = useStore();
  const app = getApp("docs")!;
  const index = useLinkIndex();

  const doc = useMemo(
    () => spaceData.docs.find((d) => d.id === id),
    [spaceData.docs, id],
  );

  const [title, setTitle] = useState(doc?.title ?? "");
  const [content, setContent] = useState(doc?.content ?? "");
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const loadedRef = useRef(false);

  useEffect(() => {
    if (doc && !loadedRef.current) {
      setTitle(doc.title);
      setContent(doc.content);
      loadedRef.current = true;
    }
  }, [doc]);

  useEffect(() => {
    if (!loadedRef.current || !doc) return;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      upsertDoc({ id: doc.id, title, content });
      setSavedAt(Date.now());
    }, 500);
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
    };
  }, [title, content, doc, upsertDoc]);

  useEffect(() => {
    if (ready && !doc) {
      router.replace("/docs");
    }
  }, [ready, doc, router]);

  if (!doc) {
    return (
      <main style={{ padding: "2rem", textAlign: "center" }}>
        <p className="muted">Loading…</p>
      </main>
    );
  }

  return (
    <>
      <AppHeader
        title={title || "Untitled"}
        icon={app.icon}
        color={app.color}
        backHref="/docs"
        subtitle={
          <span>
            {savedAt
              ? `Saved ${new Date(savedAt).toLocaleTimeString()}`
              : "All changes saved"}{" "}
            · {activeSpace.name}
          </span>
        }
        actions={
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <button
              className="btn danger"
              type="button"
              onClick={() => {
                if (confirm(`Delete "${doc.title}"?`)) {
                  deleteDoc(doc.id);
                  router.replace("/docs");
                }
              }}
            >
              <TrashIcon width={16} height={16} /> Delete
            </button>
          </div>
        }
      />
      <main
        style={{
          maxWidth: 900,
          margin: "0 auto",
          padding: "2rem 1.5rem 6rem",
        }}
      >
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Untitled document"
          aria-label="Document title"
          style={{
            width: "100%",
            fontSize: "2rem",
            fontWeight: 600,
            border: "none",
            padding: "0.5rem 0",
            background: "transparent",
            marginBottom: "0.75rem",
            color: "var(--text)",
          }}
        />
        <RichDocEditor
          value={content}
          onChange={setContent}
          placeholder="Start writing… use the toolbar to format."
        />
        <Backlinks kind="doc" id={doc.id} index={index} />
      </main>
    </>
  );
}

export default function DocEditorPage() {
  // `useSearchParams()` requires a Suspense boundary in the App Router so the
  // parent shell can prerender statically while the params hook hydrates on
  // the client.
  return (
    <Suspense
      fallback={
        <main style={{ padding: "2rem", textAlign: "center" }}>
          <p className="muted">Loading…</p>
        </main>
      }
    >
      <DocEditorInner />
    </Suspense>
  );
}
