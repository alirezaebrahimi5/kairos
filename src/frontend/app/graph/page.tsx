"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { useStore } from "@/lib/store";
import { useLinkIndex } from "@/lib/useLinkIndex";
import { CloseIcon } from "@/components/Icons";
import { Markdown } from "@/components/Markdown";

type GraphNode = {
  id: string;
  kind: "doc" | "note" | "unresolved";
  label: string;
  entityId?: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
};

type GraphEdge = { a: string; b: string };

/**
 * A lightweight force-directed graph over the (doc + note) link network.
 *
 * Simulation: classic Fruchterman-Reingold inspired loop
 *   - repulsion between every pair of nodes (O(n²))
 *   - spring attraction along each edge
 *   - weak centering gravity so disconnected clusters don't drift away
 *   - per-frame velocity damping
 *
 * Performance notes:
 *   - the animation loop is mounted ONCE and reads all live state through refs,
 *     so React re-renders (hover, drag) don't cancel the rAF.
 *   - simulation coordinates are always in CSS pixels; the canvas is scaled via
 *     `ctx.scale(dpr, dpr)` so we don't ever need to think in backing-buffer
 *     space. Using `canvas.width` directly (which is in device pixels) would
 *     push the centering force to 2× the visible area on retina displays —
 *     nodes would all drift off-screen.
 */
export default function GraphPage() {
  const { spaceData, activeSpace, upsertNote } = useStore();
  const index = useLinkIndex();
  const router = useRouter();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [hoverId, setHoverId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const hoverRef = useRef<string | null>(null);
  const dragRef = useRef<string | null>(null);
  const selectedRef = useRef<string | null>(null);
  const downAtRef = useRef<{ x: number; y: number; t: number } | null>(null);
  const didDragRef = useRef(false);
  const sizeRef = useRef({ w: 0, h: 0 });

  const { nodes, edges } = useMemo(() => {
    const ns: GraphNode[] = [];
    const es: GraphEdge[] = [];
    const seen = new Set<string>();
    const cx = 400;
    const cy = 300;
    const r = 260;
    const total = spaceData.docs.length + spaceData.notes.length;
    let i = 0;

    const push = (
      id: string,
      kind: GraphNode["kind"],
      label: string,
      entityId?: string,
    ) => {
      if (seen.has(id)) return;
      seen.add(id);
      const angle = total > 0 ? (i / Math.max(1, total)) * 2 * Math.PI : 0;
      ns.push({
        id,
        kind,
        label,
        entityId,
        x: cx + Math.cos(angle) * r + (Math.random() - 0.5) * 20,
        y: cy + Math.sin(angle) * r + (Math.random() - 0.5) * 20,
        vx: 0,
        vy: 0,
        r: kind === "unresolved" ? 5 : 8,
      });
      i++;
    };

    for (const d of spaceData.docs)
      push(`doc:${d.id}`, "doc", d.title || "Untitled", d.id);
    for (const n of spaceData.notes)
      push(`note:${n.id}`, "note", n.title || "Untitled", n.id);

    for (const [src, outs] of index.outgoing) {
      for (const tgt of outs) {
        if (tgt.startsWith("unresolved:")) {
          push(tgt, "unresolved", tgt.replace("unresolved:", ""));
        }
        es.push({ a: src, b: tgt });
      }
    }
    return { nodes: ns, edges: es };
  }, [spaceData.docs, spaceData.notes, index]);

  const simRef = useRef<{ nodes: GraphNode[]; edges: GraphEdge[] } | null>(null);
  useEffect(() => {
    const existing = simRef.current;
    if (existing) {
      // Merge: preserve positions of nodes we've already laid out.
      const prev = new Map(existing.nodes.map((n) => [n.id, n]));
      simRef.current = {
        nodes: nodes.map((n) => {
          const p = prev.get(n.id);
          return p ? { ...n, x: p.x, y: p.y, vx: p.vx, vy: p.vy } : { ...n };
        }),
        edges,
      };
    } else {
      simRef.current = {
        nodes: nodes.map((n) => ({ ...n })),
        edges,
      };
    }
  }, [nodes, edges]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      canvas.style.width = `${rect.width}px`;
      canvas.style.height = `${rect.height}px`;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.scale(dpr, dpr);
      sizeRef.current = { w: rect.width, h: rect.height };
      if (simRef.current) {
        for (const n of simRef.current.nodes) {
          n.x = Math.min(Math.max(40, n.x), Math.max(80, rect.width - 40));
          n.y = Math.min(Math.max(40, n.y), Math.max(80, rect.height - 40));
        }
      }
    };
    resize();
    window.addEventListener("resize", resize);

    let raf = 0;
    let alpha = 1;

    const step = () => {
      const sim = simRef.current;
      const { w, h } = sizeRef.current;
      if (!sim || w <= 0 || h <= 0) {
        raf = requestAnimationFrame(step);
        return;
      }
      const cx = w / 2;
      const cy = h / 2;
      const ns = sim.nodes;
      const es = sim.edges;
      const dragId = dragRef.current;
      const hoverId = hoverRef.current;

      const repulse = 1400;
      const spring = 0.02;
      const springLen = 110;
      const gravity = 0.008;
      const damping = 0.85;

      for (const n of ns) {
        if (n.id !== dragId) {
          n.vx = 0;
          n.vy = 0;
        }
      }

      for (let a = 0; a < ns.length; a++) {
        for (let b = a + 1; b < ns.length; b++) {
          const A = ns[a];
          const B = ns[b];
          let dx = B.x - A.x;
          let dy = B.y - A.y;
          let d2 = dx * dx + dy * dy;
          if (d2 < 0.01) {
            dx = Math.random() - 0.5;
            dy = Math.random() - 0.5;
            d2 = 0.01;
          }
          const force = repulse / d2;
          const d = Math.sqrt(d2);
          const fx = (dx / d) * force;
          const fy = (dy / d) * force;
          A.vx -= fx * alpha;
          A.vy -= fy * alpha;
          B.vx += fx * alpha;
          B.vy += fy * alpha;
        }
      }

      const idx = new Map<string, GraphNode>();
      for (const n of ns) idx.set(n.id, n);
      for (const e of es) {
        const A = idx.get(e.a);
        const B = idx.get(e.b);
        if (!A || !B) continue;
        const dx = B.x - A.x;
        const dy = B.y - A.y;
        const d = Math.sqrt(dx * dx + dy * dy) || 0.01;
        const f = (d - springLen) * spring;
        const fx = (dx / d) * f;
        const fy = (dy / d) * f;
        A.vx += fx * alpha;
        A.vy += fy * alpha;
        B.vx -= fx * alpha;
        B.vy -= fy * alpha;
      }

      for (const n of ns) {
        if (n.id === dragId) continue;
        n.vx += (cx - n.x) * gravity * alpha;
        n.vy += (cy - n.y) * gravity * alpha;
        n.vx *= damping;
        n.vy *= damping;
        n.x += n.vx;
        n.y += n.vy;
        // keep nodes inside the visible canvas
        if (n.x < n.r + 2) {
          n.x = n.r + 2;
          n.vx = 0;
        } else if (n.x > w - n.r - 2) {
          n.x = w - n.r - 2;
          n.vx = 0;
        }
        if (n.y < n.r + 2) {
          n.y = n.r + 2;
          n.vy = 0;
        } else if (n.y > h - n.r - 2) {
          n.y = h - n.r - 2;
          n.vy = 0;
        }
      }

      alpha = Math.max(0.05, alpha * 0.995);

      ctx.clearRect(0, 0, w, h);
      const isDark =
        typeof document !== "undefined" &&
        document.documentElement.dataset.theme === "dark";

      ctx.strokeStyle = isDark ? "rgba(255,255,255,0.18)" : "rgba(0,0,0,0.18)";
      ctx.lineWidth = 1;
      for (const e of es) {
        const A = idx.get(e.a);
        const B = idx.get(e.b);
        if (!A || !B) continue;
        ctx.beginPath();
        ctx.moveTo(A.x, A.y);
        ctx.lineTo(B.x, B.y);
        ctx.stroke();
      }

      const selectedId = selectedRef.current;
      for (const n of ns) {
        const hovered = hoverId === n.id || dragId === n.id;
        const selected = selectedId === n.id;
        const bump = selected ? 3 : hovered ? 2 : 0;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + bump, 0, Math.PI * 2);
        ctx.fillStyle =
          n.kind === "doc"
            ? "#1a73e8"
            : n.kind === "note"
            ? "#f29900"
            : isDark
            ? "#666"
            : "#bbb";
        ctx.fill();
        if (selected) {
          ctx.strokeStyle = "#a142f4";
          ctx.lineWidth = 3;
          ctx.stroke();
        } else if (hovered) {
          ctx.strokeStyle = isDark ? "#fff" : "#111";
          ctx.lineWidth = 2;
          ctx.stroke();
        }
      }

      const tipId = dragId || hoverId;
      if (tipId) {
        const n = idx.get(tipId);
        if (n) {
          const padding = 6;
          ctx.font = "12px system-ui, sans-serif";
          const text = n.label || "(untitled)";
          const tw = ctx.measureText(text).width + padding * 2;
          const th = 22;
          const bx = Math.min(w - tw - 4, n.x + 10);
          const by = Math.max(4, n.y - th / 2);
          ctx.fillStyle = isDark
            ? "rgba(0,0,0,0.85)"
            : "rgba(255,255,255,0.95)";
          ctx.strokeStyle = isDark
            ? "rgba(255,255,255,0.2)"
            : "rgba(0,0,0,0.15)";
          ctx.lineWidth = 1;
          roundRect(ctx, bx, by, tw, th, 6);
          ctx.fill();
          ctx.stroke();
          ctx.fillStyle = isDark ? "#fff" : "#111";
          ctx.textBaseline = "middle";
          ctx.fillText(text, bx + padding, by + th / 2);
        }
      }

      raf = requestAnimationFrame(step);
    };
    raf = requestAnimationFrame(step);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
    };
  }, []);

  const toLocal = (evt: React.MouseEvent<HTMLCanvasElement>) => {
    const rect = evt.currentTarget.getBoundingClientRect();
    return { x: evt.clientX - rect.left, y: evt.clientY - rect.top };
  };

  const hitTest = (px: number, py: number): GraphNode | null => {
    const sim = simRef.current;
    if (!sim) return null;
    for (let i = sim.nodes.length - 1; i >= 0; i--) {
      const n = sim.nodes[i];
      const dx = n.x - px;
      const dy = n.y - py;
      const hit = n.r + 6;
      if (dx * dx + dy * dy <= hit * hit) return n;
    }
    return null;
  };

  const setHover = (id: string | null) => {
    hoverRef.current = id;
    setHoverId(id);
  };

  const selectNode = useCallback((id: string | null) => {
    selectedRef.current = id;
    setSelectedId(id);
  }, []);

  const openNode = useCallback(
    (n: GraphNode) => {
      if (n.kind === "doc" && n.entityId) router.push(`/docs/edit?id=${n.entityId}`);
      else if (n.kind === "note" && n.entityId)
        router.push(`/notes?id=${n.entityId}`);
    },
    [router],
  );

  const totalLinks = useMemo(() => {
    let s = 0;
    for (const v of index.outgoing.values()) s += v.size;
    return s;
  }, [index]);

  const selectedNode = useMemo(() => {
    if (!selectedId) return null;
    return simRef.current?.nodes.find((n) => n.id === selectedId) ?? null;
  }, [selectedId]);

  return (
    <>
      <AppHeader
        title="Graph"
        color="#a142f4"
        backHref="/"
        subtitle={
          <span>
            {nodes.length} nodes · {totalLinks} links · {activeSpace.name}
          </span>
        }
      />
      <main
        style={{
          padding: 0,
          height: "calc(100vh - 53px - 65px)",
          position: "relative",
          display: "grid",
          gridTemplateColumns: selectedId ? "1fr 360px" : "1fr",
          transition: "grid-template-columns 180ms ease",
        }}
      >
        <div style={{ position: "relative", overflow: "hidden" }}>
          <canvas
            ref={canvasRef}
            style={{
              width: "100%",
              height: "100%",
              display: "block",
              cursor: dragRef.current
                ? "grabbing"
                : hoverId
                ? "grab"
                : "default",
              background:
                "radial-gradient(ellipse at center, var(--surface) 0%, var(--bg) 100%)",
              touchAction: "none",
            }}
            onMouseMove={(e) => {
              const { x, y } = toLocal(e);
              if (dragRef.current && simRef.current) {
                if (downAtRef.current) {
                  const dx = x - downAtRef.current.x;
                  const dy = y - downAtRef.current.y;
                  if (dx * dx + dy * dy > 9) didDragRef.current = true;
                }
                const n = simRef.current.nodes.find(
                  (nn) => nn.id === dragRef.current,
                );
                if (n) {
                  n.x = x;
                  n.y = y;
                  n.vx = 0;
                  n.vy = 0;
                }
                return;
              }
              const hit = hitTest(x, y);
              setHover(hit?.id ?? null);
            }}
            onMouseDown={(e) => {
              const { x, y } = toLocal(e);
              const hit = hitTest(x, y);
              downAtRef.current = { x, y, t: Date.now() };
              didDragRef.current = false;
              if (hit) {
                dragRef.current = hit.id;
                setHover(hit.id);
              }
            }}
            onMouseUp={(e) => {
              const wasDragging = didDragRef.current;
              const draggedId = dragRef.current;
              dragRef.current = null;
              didDragRef.current = false;
              downAtRef.current = null;
              if (wasDragging) return;
              const { x, y } = toLocal(e);
              const hit = hitTest(x, y);
              if (hit) selectNode(hit.id);
              else if (!draggedId) selectNode(null);
            }}
            onMouseLeave={() => {
              dragRef.current = null;
              didDragRef.current = false;
              downAtRef.current = null;
              setHover(null);
            }}
            onDoubleClick={(e) => {
              const { x, y } = toLocal(e);
              const hit = hitTest(x, y);
              if (!hit || !hit.entityId) return;
              openNode(hit);
            }}
          />
          <Legend />
        </div>
        {selectedNode && (
          <DetailsSidebar
            node={selectedNode}
            docs={spaceData.docs}
            notes={spaceData.notes}
            index={index}
            onClose={() => selectNode(null)}
            onOpen={() => openNode(selectedNode)}
            onCreateFromUnresolved={(title) => {
              const n = upsertNote({ title, body: "", tags: [] });
              router.push(`/notes?id=${n.id}`);
            }}
            onJump={(key) => selectNode(key)}
          />
        )}
      </main>
    </>
  );
}

function DetailsSidebar({
  node,
  docs,
  notes,
  index,
  onClose,
  onOpen,
  onCreateFromUnresolved,
  onJump,
}: {
  node: GraphNode;
  docs: import("@/lib/types").Doc[];
  notes: import("@/lib/types").Note[];
  index: import("@/lib/links").LinkIndex;
  onClose: () => void;
  onOpen: () => void;
  onCreateFromUnresolved: (title: string) => void;
  onJump: (key: string) => void;
}) {
  const doc = node.kind === "doc" ? docs.find((d) => d.id === node.entityId) : null;
  const note =
    node.kind === "note" ? notes.find((n) => n.id === node.entityId) : null;

  const body = doc?.content ?? note?.body ?? "";
  const title = doc?.title ?? note?.title ?? node.label;

  const outKeys = index.outgoing.get(node.id);
  const inKeys = index.incoming.get(node.id);

  const resolve = (key: string): { kind: string; label: string; key: string } => {
    if (key.startsWith("doc:")) {
      const d = docs.find((x) => `doc:${x.id}` === key);
      return { kind: "doc", label: d?.title || "Untitled", key };
    }
    if (key.startsWith("note:")) {
      const n = notes.find((x) => `note:${x.id}` === key);
      return { kind: "note", label: n?.title || "Untitled", key };
    }
    return {
      kind: "unresolved",
      label: key.replace("unresolved:", ""),
      key,
    };
  };

  const kindBadge =
    node.kind === "doc"
      ? { label: "Doc", bg: "#1a73e822", fg: "#1a73e8" }
      : node.kind === "note"
      ? { label: "Note", bg: "#f2990022", fg: "#f29900" }
      : { label: "Unresolved", bg: "#99999922", fg: "#888" };

  return (
    <aside
      style={{
        borderLeft: "1px solid var(--border)",
        background: "var(--surface)",
        overflow: "auto",
        padding: "1rem",
        display: "flex",
        flexDirection: "column",
        gap: 14,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 8,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <span
            style={{
              display: "inline-block",
              fontSize: 11,
              padding: "2px 8px",
              borderRadius: 999,
              background: kindBadge.bg,
              color: kindBadge.fg,
              fontWeight: 600,
              marginBottom: 6,
              textTransform: "uppercase",
              letterSpacing: 0.5,
            }}
          >
            {kindBadge.label}
          </span>
          <h2
            style={{
              margin: 0,
              fontSize: "1.1rem",
              wordBreak: "break-word",
            }}
          >
            {title || "Untitled"}
          </h2>
        </div>
        <button
          type="button"
          className="btn icon"
          aria-label="Close preview"
          onClick={onClose}
        >
          <CloseIcon width={16} height={16} />
        </button>
      </div>

      {note?.tags && note.tags.length > 0 && (
        <div style={{ display: "flex", gap: 4, flexWrap: "wrap" }}>
          {note.tags.map((t) => (
            <span key={t} className="chip">
              {t}
            </span>
          ))}
        </div>
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 8,
          fontSize: 12,
        }}
      >
        <Stat label="Linked to" value={outKeys?.size ?? 0} />
        <Stat label="Linked from" value={inKeys?.size ?? 0} />
      </div>

      <div style={{ display: "flex", gap: 6 }}>
        {node.kind === "unresolved" ? (
          <button
            type="button"
            className="btn primary"
            style={{ flex: 1 }}
            onClick={() => onCreateFromUnresolved(node.label)}
          >
            Create note “{node.label}”
          </button>
        ) : (
          <button
            type="button"
            className="btn primary"
            style={{ flex: 1 }}
            onClick={onOpen}
          >
            Open full detail →
          </button>
        )}
      </div>

      {node.kind !== "unresolved" && (
        <section>
          <h3
            style={{
              margin: "0 0 6px",
              fontSize: 12,
              letterSpacing: 0.5,
              textTransform: "uppercase",
              color: "var(--text-muted)",
            }}
          >
            Preview
          </h3>
          <div
            style={{
              maxHeight: 260,
              overflow: "auto",
              padding: 10,
              border: "1px solid var(--border)",
              borderRadius: 8,
              background: "var(--bg)",
              fontSize: 13,
              lineHeight: 1.55,
            }}
          >
            {body.trim() ? (
              <Markdown source={body} index={index} />
            ) : (
              <span className="muted" style={{ fontStyle: "italic" }}>
                (empty)
              </span>
            )}
          </div>
        </section>
      )}

      {outKeys && outKeys.size > 0 && (
        <LinkList
          title="Links out"
          items={[...outKeys].map(resolve)}
          onJump={onJump}
        />
      )}
      {inKeys && inKeys.size > 0 && (
        <LinkList
          title="Backlinks"
          items={[...inKeys].map(resolve)}
          onJump={onJump}
        />
      )}
    </aside>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div
      style={{
        border: "1px solid var(--border)",
        borderRadius: 8,
        padding: "8px 10px",
        background: "var(--bg)",
      }}
    >
      <div
        style={{
          fontSize: 10,
          color: "var(--text-muted)",
          letterSpacing: 0.5,
          textTransform: "uppercase",
        }}
      >
        {label}
      </div>
      <div style={{ fontSize: 18, fontWeight: 600 }}>{value}</div>
    </div>
  );
}

function LinkList({
  title,
  items,
  onJump,
}: {
  title: string;
  items: { kind: string; label: string; key: string }[];
  onJump: (key: string) => void;
}) {
  return (
    <section>
      <h3
        style={{
          margin: "0 0 6px",
          fontSize: 12,
          letterSpacing: 0.5,
          textTransform: "uppercase",
          color: "var(--text-muted)",
        }}
      >
        {title} ({items.length})
      </h3>
      <ul
        style={{
          listStyle: "none",
          padding: 0,
          margin: 0,
          display: "flex",
          flexDirection: "column",
          gap: 2,
        }}
      >
        {items.map((it) => (
          <li key={it.key}>
            <button
              type="button"
              onClick={() => onJump(it.key)}
              style={{
                width: "100%",
                textAlign: "left",
                border: "none",
                background: "transparent",
                padding: "6px 8px",
                borderRadius: 6,
                cursor: "pointer",
                color: "inherit",
                fontSize: 13,
                display: "flex",
                alignItems: "center",
                gap: 8,
              }}
              className="link-row"
            >
              <span aria-hidden>
                {it.kind === "doc" ? "📄" : it.kind === "note" ? "🗒️" : "⬚"}
              </span>
              <span
                style={{
                  flex: 1,
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                {it.label}
              </span>
            </button>
          </li>
        ))}
      </ul>
      <style jsx>{`
        .link-row:hover {
          background: var(--accent-weak);
        }
      `}</style>
    </section>
  );
}

function Legend() {
  const item = (color: string, label: string) => (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
      <span
        style={{
          width: 10,
          height: 10,
          borderRadius: 999,
          background: color,
          display: "inline-block",
        }}
      />
      {label}
    </span>
  );
  return (
    <div
      style={{
        position: "absolute",
        top: 12,
        right: 12,
        background: "var(--surface)",
        border: "1px solid var(--border)",
        borderRadius: 10,
        padding: "8px 12px",
        fontSize: 12,
        display: "flex",
        gap: 14,
        alignItems: "center",
        boxShadow: "0 6px 20px rgba(0,0,0,0.08)",
      }}
    >
      {item("#1a73e8", "Doc")}
      {item("#f29900", "Note")}
      {item("#bbb", "Unresolved")}
      <span style={{ opacity: 0.6 }}>
        · drag to move · dbl-click to open
      </span>
    </div>
  );
}

function roundRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}
