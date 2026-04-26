"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useStore } from "@/lib/store";

/**
 * Instant note capture from anywhere. Opens via ⇧⌘N / Shift+Ctrl+N, a
 * `kairos:capture` custom event, or the floating "+" button. The first line
 * becomes the title; `#tag` anywhere in the body populates the note's tags.
 *
 *  - ⌘↵ or ⌃↵   → save and stay in place
 *  - ⇧⌘↵ or ⇧⌃↵ → save and open the note
 *  - Esc         → close without saving (unless the body was emptied)
 */
export function QuickCapture() {
  const router = useRouter();
  const { upsertNote, activeSpace } = useStore();
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);
  const [body, setBody] = useState("");
  const [saved, setSaved] = useState<number | null>(null);
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.shiftKey && (e.key === "n" || e.key === "N")) {
        e.preventDefault();
        setOpen(true);
      } else if (e.key === "Escape" && open) {
        e.preventDefault();
        close();
      }
    }
    function onCapture() {
      setOpen(true);
    }
    window.addEventListener("keydown", onKey);
    window.addEventListener("kairos:capture", onCapture as EventListener);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("kairos:capture", onCapture as EventListener);
    };
  }, [open]);

  useEffect(() => {
    if (open) {
      setBody("");
      setSaved(null);
      const t = setTimeout(() => ref.current?.focus(), 20);
      return () => clearTimeout(t);
    }
  }, [open]);

  const close = () => setOpen(false);

  const save = (andOpen: boolean) => {
    const text = body.trim();
    if (!text) {
      close();
      return;
    }
    const firstLine = text.split("\n", 1)[0].slice(0, 120) || "Quick note";
    const tags = extractTags(text);
    const n = upsertNote({ title: firstLine, body: text, tags });
    setSaved(Date.now());
    if (andOpen) {
      close();
      router.push(`/notes?id=${n.id}`);
    } else {
      setBody("");
      ref.current?.focus();
    }
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    const mod = e.metaKey || e.ctrlKey;
    if (mod && e.key === "Enter") {
      e.preventDefault();
      save(e.shiftKey);
    } else if (e.key === "Escape") {
      e.preventDefault();
      close();
    }
  };

  if (!mounted) return null;

  return (
    <>
      <button
        type="button"
        aria-label="Quick capture"
        title="Quick capture (⇧⌘N)"
        onClick={() => setOpen(true)}
        style={{
          position: "fixed",
          right: 88,
          bottom: 24,
          width: 48,
          height: 48,
          borderRadius: 999,
          border: "1px solid var(--border)",
          background: "var(--surface)",
          color: "var(--text)",
          fontSize: 22,
          lineHeight: 1,
          cursor: "pointer",
          boxShadow: "0 10px 24px rgba(0,0,0,.25)",
          zIndex: 50,
        }}
      >
        ⚡
      </button>

      {open && (
        <div
          role="dialog"
          aria-modal="true"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) close();
          }}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,.45)",
            zIndex: 1100,
            display: "grid",
            placeItems: "start center",
            paddingTop: "14vh",
          }}
        >
          <div
            style={{
              width: "min(640px, calc(100% - 32px))",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 14,
              boxShadow: "0 30px 80px rgba(0,0,0,.4)",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                padding: "12px 16px",
                borderBottom: "1px solid var(--border)",
                display: "flex",
                alignItems: "center",
                gap: 10,
                fontSize: 12,
                color: "var(--text-muted)",
              }}
            >
              <span>⚡ Quick capture</span>
              <span>·</span>
              <span>{activeSpace.emoji} {activeSpace.name}</span>
              {saved && (
                <span style={{ color: "#16a34a" }}>
                  · saved at{" "}
                  {new Date(saved).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              )}
              <span style={{ marginLeft: "auto" }}>Esc to close</span>
            </div>
            <textarea
              ref={ref}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Capture a thought…  first line becomes the title. #tag anywhere."
              rows={8}
              style={{
                width: "100%",
                minHeight: 180,
                border: "none",
                padding: "18px 20px",
                background: "transparent",
                color: "var(--text)",
                fontSize: 15,
                lineHeight: 1.6,
                outline: "none",
                resize: "vertical",
                fontFamily:
                  "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
              }}
            />
            <div
              style={{
                display: "flex",
                gap: 8,
                padding: "10px 12px",
                borderTop: "1px solid var(--border)",
                alignItems: "center",
                fontSize: 12,
                color: "var(--text-muted)",
              }}
            >
              <span>
                <kbd>⌘↵</kbd> save · <kbd>⇧⌘↵</kbd> save & open
              </span>
              <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
                <button type="button" className="btn" onClick={close}>
                  Cancel
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => save(false)}
                >
                  Save
                </button>
                <button
                  type="button"
                  className="btn primary"
                  onClick={() => save(true)}
                >
                  Save & open
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

function extractTags(s: string): string[] {
  const out = new Set<string>();
  const re = /(^|\s)#([\p{L}\p{N}_-]+)/gu;
  let m: RegExpExecArray | null;
  while ((m = re.exec(s))) out.add(m[2].toLowerCase());
  return [...out];
}
