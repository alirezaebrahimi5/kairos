"use client";

/**
 * Lightweight toast notification system.
 *
 * Why a module-level sink?
 * -----------------------
 * The `bg()` helper in lib/store.tsx is module scope (not a hook) so
 * every fire-and-forget backend call can flow through a single error
 * funnel without each caller having to remember to wire a toast. We
 * register the dispatcher on mount and fall back to a console warning
 * if no provider is mounted yet (happens during SSR).
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

export type ToastKind = "info" | "success" | "error";

export type Toast = {
  id: string;
  kind: ToastKind;
  message: string;
  createdAt: number;
};

type ShowToast = (message: string, kind?: ToastKind) => void;

let externalShow: ShowToast | null = null;

/**
 * Imperative entry point callable from anywhere — including module-level
 * code (e.g. the optimistic write helpers in lib/store.tsx). Safe to call
 * before any provider has mounted; the message is logged instead.
 */
export function notify(message: string, kind: ToastKind = "info"): void {
  if (externalShow) {
    externalShow(message, kind);
    return;
  }
  if (typeof console !== "undefined") {
    const fn = kind === "error" ? console.warn : console.info;
    fn(`[kairos/toast] ${message}`);
  }
}

type ToastCtx = {
  toasts: Toast[];
  push: ShowToast;
  dismiss: (id: string) => void;
};

const Ctx = createContext<ToastCtx | null>(null);

export function useToast(): ToastCtx {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useToast must be used inside <ToastProvider>");
  return ctx;
}

const AUTO_DISMISS_MS = 4500;

function genId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `t-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const timers = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
    const timer = timers.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timers.current.delete(id);
    }
  }, []);

  const push = useCallback<ShowToast>(
    (message, kind = "info") => {
      const toast: Toast = {
        id: genId(),
        kind,
        message,
        createdAt: Date.now(),
      };
      setToasts((prev) => [...prev, toast]);
      const timer = setTimeout(() => dismiss(toast.id), AUTO_DISMISS_MS);
      timers.current.set(toast.id, timer);
    },
    [dismiss],
  );

  useEffect(() => {
    externalShow = push;
    return () => {
      if (externalShow === push) externalShow = null;
    };
  }, [push]);

  useEffect(() => {
    return () => {
      for (const timer of timers.current.values()) clearTimeout(timer);
      timers.current.clear();
    };
  }, []);

  const value = useMemo<ToastCtx>(() => ({ toasts, push, dismiss }), [
    toasts,
    push,
    dismiss,
  ]);

  return (
    <Ctx.Provider value={value}>
      {children}
      <Toaster toasts={toasts} onDismiss={dismiss} />
    </Ctx.Provider>
  );
}

function colorsFor(kind: ToastKind): { bg: string; fg: string; border: string } {
  if (kind === "error") {
    return {
      bg: "var(--surface)",
      fg: "var(--text)",
      border: "var(--danger)",
    };
  }
  if (kind === "success") {
    return {
      bg: "var(--surface)",
      fg: "var(--text)",
      border: "var(--success)",
    };
  }
  return {
    bg: "var(--surface)",
    fg: "var(--text)",
    border: "var(--border-strong)",
  };
}

function iconFor(kind: ToastKind): string {
  if (kind === "error") return "⚠️";
  if (kind === "success") return "✓";
  return "i";
}

function Toaster({
  toasts,
  onDismiss,
}: {
  toasts: Toast[];
  onDismiss: (id: string) => void;
}) {
  if (toasts.length === 0) return null;
  return (
    <div
      aria-live="polite"
      aria-atomic="true"
      style={{
        position: "fixed",
        bottom: 20,
        right: 20,
        display: "flex",
        flexDirection: "column-reverse",
        gap: 8,
        zIndex: 200,
        maxWidth: "min(420px, calc(100vw - 40px))",
      }}
    >
      {toasts.map((t) => {
        const c = colorsFor(t.kind);
        return (
          <div
            key={t.id}
            role="status"
            style={{
              display: "flex",
              alignItems: "flex-start",
              gap: 10,
              background: c.bg,
              color: c.fg,
              padding: "10px 12px",
              border: `1px solid ${c.border}`,
              borderLeftWidth: 4,
              borderRadius: "var(--radius-md)",
              boxShadow: "var(--shadow-md)",
              fontSize: 13,
              lineHeight: 1.4,
              animation: "kairos-toast-in 180ms ease-out",
            }}
          >
            <span
              aria-hidden
              style={{
                display: "inline-grid",
                placeItems: "center",
                width: 20,
                height: 20,
                borderRadius: 999,
                background: c.border,
                color: "#fff",
                fontSize: 11,
                fontWeight: 700,
                flexShrink: 0,
                marginTop: 1,
              }}
            >
              {iconFor(t.kind)}
            </span>
            <span style={{ flex: 1, wordBreak: "break-word" }}>{t.message}</span>
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              aria-label="Dismiss notification"
              style={{
                background: "transparent",
                border: "none",
                color: "var(--text-muted)",
                cursor: "pointer",
                fontSize: 16,
                lineHeight: 1,
                padding: 2,
              }}
            >
              ×
            </button>
          </div>
        );
      })}
      <style jsx global>{`
        @keyframes kairos-toast-in {
          from {
            opacity: 0;
            transform: translateY(8px);
          }
          to {
            opacity: 1;
            transform: translateY(0);
          }
        }
      `}</style>
    </div>
  );
}
