"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useStore } from "@/lib/store";
import { backend, type BackendChatAction } from "@/lib/backend";

type ChatTurn = {
  id: string;
  role: "user" | "bot";
  text: string;
  actions?: BackendChatAction[];
  intent?: string;
};

const SUGGESTIONS = [
  "Create a note titled Ideas",
  "What's on my calendar this week?",
  "Add event tomorrow 3pm design review",
  "Summary of this space",
  "List my docs",
];

export function Chatbot() {
  const store = useStore();
  const [mounted, setMounted] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [online, setOnline] = useState<"checking" | "up" | "down">("checking");
  const [turns, setTurns] = useState<ChatTurn[]>([
    {
      id: "init",
      role: "bot",
      text:
        "Hi, I'm Kairos Assistant. I can create notes, docs, events, drafts and more — just ask. Try one of the chips below.",
    },
  ]);
  const scrollerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const h = await backend.health();
      if (!cancelled) setOnline(h ? "up" : "down");
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!scrollerRef.current) return;
    scrollerRef.current.scrollTop = scrollerRef.current.scrollHeight;
  }, [turns, open]);

  const mirrorActionToStore = useCallback(
    (action: BackendChatAction) => {
      const r = (action.result ?? {}) as Record<string, string>;
      const args = action.args ?? {};
      switch (action.tool) {
        case "note_create":
          store.upsertNote({
            id: r.id,
            title: String(args.title ?? "Untitled note"),
            body: "",
            tags: (args.tags as string[] | undefined) ?? [],
          });
          break;
        case "doc_create":
          store.upsertDoc({
            id: r.id,
            title: String(args.title ?? "Untitled document"),
            content: "",
          });
          break;
        case "event_create":
          store.upsertEvent({
            id: r.id,
            title: String(args.title ?? "Untitled event"),
            start: String(args.starts_at ?? new Date().toISOString()),
            end: String(
              args.ends_at ??
                new Date(Date.now() + 60 * 60 * 1000).toISOString(),
            ),
            color: store.activeSpace.color,
          });
          break;
        case "mail_draft":
          store.upsertMail({
            id: r.id,
            from: "you@kairos.app",
            to: String(args.to ?? ""),
            subject: String(args.subject ?? "(no subject)"),
            body: String(args.body ?? ""),
            date: Date.now(),
            read: true,
            starred: false,
            folder: "drafts",
          });
          break;
        default:
          break;
      }
    },
    [store],
  );

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || sending) return;
      const userTurn: ChatTurn = {
        id: crypto.randomUUID(),
        role: "user",
        text,
      };
      setTurns((t) => [...t, userTurn]);
      setInput("");
      setSending(true);
      try {
        const spaceId = store.activeSpace.id;
        const res = await backend.chat(spaceId, text);
        res.actions.forEach(mirrorActionToStore);
        setTurns((t) => [
          ...t,
          {
            id: crypto.randomUUID(),
            role: "bot",
            text: res.reply,
            actions: res.actions,
            intent: res.intent,
          },
        ]);
        setOnline("up");
      } catch (e) {
        setTurns((t) => [
          ...t,
          {
            id: crypto.randomUUID(),
            role: "bot",
            text:
              "I couldn't reach the backend. Make sure the API is running on http://127.0.0.1:8000.",
          },
        ]);
        setOnline("down");
        void e;
      } finally {
        setSending(false);
      }
    },
    [mirrorActionToStore, sending, store.activeSpace.id],
  );

  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send(input);
    }
  };

  const statusColor = useMemo(() => {
    if (online === "up") return "#34a853";
    if (online === "down") return "#ea4335";
    return "#fbbc04";
  }, [online]);

  if (!mounted) return null;

  return (
    <>
      {!open && (
        <button
          aria-label="Open Kairos Assistant"
          onClick={() => setOpen(true)}
          style={{
            position: "fixed",
            right: 20,
            bottom: 20,
            width: 56,
            height: 56,
            borderRadius: 28,
            border: "none",
            background:
              "linear-gradient(135deg, #1a73e8 0%, #8e44ad 60%, #ea4335 100%)",
            color: "#fff",
            fontSize: 22,
            cursor: "pointer",
            boxShadow: "0 10px 30px rgba(0,0,0,0.25)",
            zIndex: 50,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <path
              d="M12 3C7.03 3 3 6.58 3 11c0 2.1.9 4.02 2.4 5.47L4 21l4.8-1.57c1 .37 2.07.57 3.2.57 4.97 0 9-3.58 9-8s-4.03-8-9-8z"
              fill="currentColor"
            />
          </svg>
        </button>
      )}

      {open && (
        <div
          style={{
            position: "fixed",
            right: 20,
            bottom: 20,
            width: 380,
            maxWidth: "calc(100vw - 40px)",
            height: 560,
            maxHeight: "calc(100vh - 40px)",
            borderRadius: 16,
            background: "var(--surface, #fff)",
            color: "var(--text, #111)",
            border: "1px solid var(--border, #e5e7eb)",
            boxShadow: "0 20px 50px rgba(0,0,0,0.25)",
            zIndex: 50,
            display: "flex",
            flexDirection: "column",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              padding: "12px 14px",
              display: "flex",
              alignItems: "center",
              gap: 10,
              borderBottom: "1px solid var(--border, #e5e7eb)",
              background:
                "linear-gradient(135deg, rgba(26,115,232,0.08), rgba(142,68,173,0.08))",
            }}
          >
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 16,
                background:
                  "linear-gradient(135deg, #1a73e8, #8e44ad, #ea4335)",
                color: "#fff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 700,
              }}
            >
              K
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontWeight: 600, fontSize: 14 }}>
                Kairos Assistant
              </div>
              <div
                style={{
                  fontSize: 11,
                  opacity: 0.7,
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: 4,
                    background: statusColor,
                    display: "inline-block",
                  }}
                />
                {online === "up"
                  ? "Backend connected"
                  : online === "down"
                  ? "Backend offline"
                  : "Connecting…"}
                {" · "}
                {store.activeSpace.emoji} {store.activeSpace.name}
              </div>
            </div>
            <button
              aria-label="Close"
              onClick={() => setOpen(false)}
              style={{
                background: "transparent",
                border: "none",
                fontSize: 20,
                cursor: "pointer",
                color: "inherit",
                opacity: 0.7,
              }}
            >
              ×
            </button>
          </div>

          <div
            ref={scrollerRef}
            style={{
              flex: 1,
              overflowY: "auto",
              padding: 14,
              display: "flex",
              flexDirection: "column",
              gap: 10,
            }}
          >
            {turns.map((t) => (
              <div
                key={t.id}
                style={{
                  alignSelf: t.role === "user" ? "flex-end" : "flex-start",
                  maxWidth: "85%",
                  padding: "8px 12px",
                  borderRadius: 14,
                  background:
                    t.role === "user"
                      ? "var(--accent, #1a73e8)"
                      : "var(--surface-alt, #f3f4f6)",
                  color: t.role === "user" ? "#fff" : "inherit",
                  whiteSpace: "pre-wrap",
                  fontSize: 13,
                  lineHeight: 1.45,
                  border:
                    t.role === "bot"
                      ? "1px solid var(--border, #e5e7eb)"
                      : "none",
                }}
              >
                {t.text}
                {t.intent && t.role === "bot" && (
                  <div
                    style={{
                      marginTop: 6,
                      fontSize: 10,
                      opacity: 0.55,
                      fontFamily:
                        "ui-monospace, SFMono-Regular, Menlo, monospace",
                    }}
                  >
                    intent: {t.intent}
                    {t.actions && t.actions.length > 0
                      ? ` · tool: ${t.actions.map((a) => a.tool).join(", ")}`
                      : ""}
                  </div>
                )}
              </div>
            ))}
            {sending && (
              <div
                style={{
                  alignSelf: "flex-start",
                  padding: "8px 12px",
                  borderRadius: 14,
                  background: "var(--surface-alt, #f3f4f6)",
                  border: "1px solid var(--border, #e5e7eb)",
                  fontSize: 13,
                  opacity: 0.7,
                }}
              >
                Thinking…
              </div>
            )}
          </div>

          {turns.length <= 1 && (
            <div
              style={{
                padding: "0 14px 10px",
                display: "flex",
                flexWrap: "wrap",
                gap: 6,
              }}
            >
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => void send(s)}
                  style={{
                    padding: "6px 10px",
                    borderRadius: 999,
                    border: "1px solid var(--border, #e5e7eb)",
                    background: "transparent",
                    color: "inherit",
                    fontSize: 12,
                    cursor: "pointer",
                  }}
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <div
            style={{
              padding: 10,
              borderTop: "1px solid var(--border, #e5e7eb)",
              display: "flex",
              gap: 8,
              alignItems: "flex-end",
            }}
          >
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKey}
              placeholder="Ask Kairos…"
              rows={1}
              style={{
                flex: 1,
                resize: "none",
                maxHeight: 120,
                padding: "10px 12px",
                borderRadius: 12,
                border: "1px solid var(--border, #e5e7eb)",
                background: "var(--surface-alt, #f9fafb)",
                color: "inherit",
                font: "inherit",
                fontSize: 13,
                outline: "none",
              }}
            />
            <button
              onClick={() => void send(input)}
              disabled={sending || !input.trim()}
              style={{
                padding: "10px 14px",
                borderRadius: 12,
                border: "none",
                background:
                  sending || !input.trim()
                    ? "var(--surface-alt, #e5e7eb)"
                    : "var(--accent, #1a73e8)",
                color:
                  sending || !input.trim()
                    ? "var(--text-muted, #6b7280)"
                    : "#fff",
                cursor:
                  sending || !input.trim() ? "not-allowed" : "pointer",
                fontWeight: 600,
                fontSize: 13,
              }}
            >
              Send
            </button>
          </div>
        </div>
      )}
    </>
  );
}
