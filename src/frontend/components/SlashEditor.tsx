"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Template } from "@/lib/types";
import { renderTemplate } from "@/lib/templates";

type Insert = {
  text: string;
  cursorOffset?: number;
};

type Command = {
  id: string;
  label: string;
  hint?: string;
  icon?: string;
  build: () => Insert;
};

/**
 * A drop-in replacement for a `<textarea>` that detects `/` at word start and
 * opens a contextual command palette. Picking a command inserts the matching
 * snippet and places the caret where it should land. Designed to stay close to
 * an ordinary textarea so existing editing flows (selection, scrollbars,
 * styling) continue to work.
 */
export function SlashEditor({
  value,
  onChange,
  placeholder,
  style,
  className,
  extraTemplates = [],
  textareaRef,
  onKeyDown,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  style?: React.CSSProperties;
  className?: string;
  extraTemplates?: Template[];
  textareaRef?: React.MutableRefObject<HTMLTextAreaElement | null>;
  onKeyDown?: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
}) {
  const internalRef = useRef<HTMLTextAreaElement | null>(null);
  const ta = textareaRef ?? internalRef;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [anchor, setAnchor] = useState<{ left: number; top: number } | null>(
    null,
  );
  const [slashStart, setSlashStart] = useState<number | null>(null);
  const [selected, setSelected] = useState(0);

  const commands = useMemo<Command[]>(() => {
    const base: Command[] = [
      cmd("h1", "Heading 1", "# title", "H1", () => lineInsert("# ")),
      cmd("h2", "Heading 2", "## subtitle", "H2", () => lineInsert("## ")),
      cmd("h3", "Heading 3", "### section", "H3", () => lineInsert("### ")),
      cmd("ul", "Bullet list", "- item", "•", () => lineInsert("- ")),
      cmd("ol", "Numbered list", "1. item", "1.", () => lineInsert("1. ")),
      cmd("task", "Task", "- [ ] todo", "☐", () => lineInsert("- [ ] ")),
      cmd("quote", "Quote", "> text", "”", () => lineInsert("> ")),
      cmd("code", "Code block", "```lang", "</>", () => ({
        text: "```\n\n```\n",
        cursorOffset: 4,
      })),
      cmd("divider", "Divider", "---", "—", () => ({ text: "\n---\n\n" })),
      cmd("table", "Table", "2×3 table", "⊞", () => ({
        text: "| Col A | Col B |\n| --- | --- |\n|  |  |\n",
        cursorOffset: 24,
      })),
      cmd("link", "Link", "[text](url)", "🔗", () => ({
        text: "[text](https://)",
        cursorOffset: 1,
      })),
      cmd("wiki", "Wiki link", "[[Page]]", "⟦⟧", () => ({
        text: "[[]]",
        cursorOffset: 2,
      })),
      cmd("tag", "Tag", "#tag", "#", () => ({ text: "#" })),
      cmd(
        "date",
        "Today's date",
        isoDate(),
        "📅",
        () => ({ text: isoDate() }),
      ),
      cmd(
        "datetime",
        "Date and time",
        now(),
        "⏱",
        () => ({ text: now() }),
      ),
      cmd(
        "callout",
        "Callout",
        "> [!note]",
        "💡",
        () => ({
          text: "> [!note] \n> \n",
          cursorOffset: 10,
        }),
      ),
    ];
    const tpl: Command[] = extraTemplates.map((t) => ({
      id: `tpl:${t.id}`,
      label: t.name,
      hint: `Template${t.builtIn ? " · built-in" : ""}`,
      icon: "✨",
      build: () => ({ text: renderTemplate(t.body) }),
    }));
    return [...base, ...tpl];
  }, [extraTemplates]);

  const filtered = useMemo(() => {
    const n = query.trim().toLowerCase();
    if (!n) return commands;
    return commands.filter(
      (c) =>
        c.id.toLowerCase().includes(n) ||
        c.label.toLowerCase().includes(n) ||
        (c.hint ?? "").toLowerCase().includes(n),
    );
  }, [commands, query]);

  useEffect(() => {
    setSelected(0);
  }, [query, open]);

  const closeMenu = () => {
    setOpen(false);
    setQuery("");
    setSlashStart(null);
    setAnchor(null);
  };

  const onChangeInternal = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const el = e.currentTarget;
    const v = el.value;
    onChange(v);
    const caret = el.selectionStart;

    // if we're inside an active slash query, keep it synced
    if (slashStart !== null) {
      if (caret < slashStart || v[slashStart] !== "/") {
        closeMenu();
        return;
      }
      const q = v.slice(slashStart + 1, caret);
      if (/\s|\n/.test(q)) {
        closeMenu();
        return;
      }
      setQuery(q);
      return;
    }

    // otherwise, detect a fresh slash (at start of line or after whitespace)
    if (caret > 0 && v[caret - 1] === "/") {
      const prev = caret >= 2 ? v[caret - 2] : "";
      if (!prev || /\s/.test(prev) || prev === "\n") {
        setSlashStart(caret - 1);
        setQuery("");
        setOpen(true);
        queueMicrotask(() => positionAnchor(el));
      }
    }
  };

  const positionAnchor = (el: HTMLTextAreaElement) => {
    // Use a lightweight "caret coordinates" trick: render a hidden mirror div
    // that mirrors textarea styling, up to the caret, and measure where a
    // zero-width marker lands. Good enough for cursor menus.
    const rect = el.getBoundingClientRect();
    const mirror = ensureMirror(el);
    const style = window.getComputedStyle(el);
    for (const prop of MIRROR_PROPS) {
      mirror.style[prop as any] = style[prop as any];
    }
    mirror.style.width = el.clientWidth + "px";
    const beforeText = el.value.slice(0, el.selectionStart);
    mirror.textContent = beforeText;
    const marker = document.createElement("span");
    marker.textContent = "\u200b";
    mirror.appendChild(marker);
    const m = marker.getBoundingClientRect();
    setAnchor({
      left: m.left - rect.left - el.scrollLeft,
      top: m.top - rect.top - el.scrollTop + 20,
    });
  };

  const applyCommand = (c: Command) => {
    if (slashStart === null) return;
    const el = ta.current;
    if (!el) return;
    const caret = el.selectionStart;
    const before = value.slice(0, slashStart);
    const after = value.slice(caret);
    const ins = c.build();
    const insertion = ins.text;
    const nextValue = before + insertion + after;
    onChange(nextValue);
    const nextCaret =
      before.length + (ins.cursorOffset ?? insertion.length);
    closeMenu();
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(nextCaret, nextCaret);
    });
  };

  const onTaKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (open && filtered.length) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setSelected((i) => Math.min(i + 1, filtered.length - 1));
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setSelected((i) => Math.max(i - 1, 0));
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        applyCommand(filtered[selected]);
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        closeMenu();
        return;
      }
    }
    onKeyDown?.(e);
  };

  return (
    <div style={{ position: "relative" }}>
      <textarea
        ref={(el) => {
          ta.current = el;
        }}
        value={value}
        onChange={onChangeInternal}
        onKeyDown={onTaKeyDown}
        placeholder={placeholder}
        className={className}
        style={style}
      />
      {open && filtered.length > 0 && anchor && (
        <div
          role="listbox"
          style={{
            position: "absolute",
            left: Math.max(8, Math.min(anchor.left, 400)),
            top: anchor.top,
            width: 280,
            maxHeight: 320,
            overflow: "auto",
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: 10,
            boxShadow: "0 16px 40px rgba(0,0,0,.25)",
            zIndex: 40,
            padding: 4,
          }}
        >
          <div
            style={{
              fontSize: 11,
              color: "var(--text-muted)",
              padding: "6px 8px 4px",
              letterSpacing: 0.5,
              textTransform: "uppercase",
            }}
          >
            /{query}
          </div>
          {filtered.map((c, i) => (
            <button
              type="button"
              key={c.id}
              onMouseEnter={() => setSelected(i)}
              onMouseDown={(e) => {
                e.preventDefault();
                applyCommand(c);
              }}
              style={{
                display: "flex",
                width: "100%",
                alignItems: "center",
                gap: 8,
                padding: "6px 8px",
                border: "none",
                background:
                  i === selected ? "var(--accent-weak)" : "transparent",
                color: "inherit",
                cursor: "pointer",
                borderRadius: 6,
                textAlign: "left" as const,
              }}
            >
              <span
                style={{
                  width: 24,
                  height: 24,
                  display: "grid",
                  placeItems: "center",
                  fontSize: 12,
                  color: "var(--text-muted)",
                  background: "var(--surface-alt)",
                  borderRadius: 6,
                }}
              >
                {c.icon ?? "/"}
              </span>
              <span style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 500 }}>{c.label}</div>
                {c.hint && (
                  <div
                    style={{
                      fontSize: 11,
                      color: "var(--text-muted)",
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                    }}
                  >
                    {c.hint}
                  </div>
                )}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function cmd(
  id: string,
  label: string,
  hint: string,
  icon: string,
  build: () => Insert,
): Command {
  return { id, label, hint, icon, build };
}

function lineInsert(prefix: string): Insert {
  return { text: prefix };
}

function isoDate(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function now(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

const MIRROR_PROPS: (keyof CSSStyleDeclaration)[] = [
  "fontFamily",
  "fontSize",
  "fontWeight",
  "fontStyle",
  "letterSpacing",
  "textTransform",
  "whiteSpace" as any,
  "wordSpacing",
  "lineHeight",
  "padding" as any,
  "paddingTop",
  "paddingRight",
  "paddingBottom",
  "paddingLeft",
  "border" as any,
  "borderTopWidth",
  "borderRightWidth",
  "borderBottomWidth",
  "borderLeftWidth",
  "boxSizing" as any,
  "tabSize",
];

function ensureMirror(el: HTMLTextAreaElement): HTMLDivElement {
  const parent = el.parentElement;
  if (!parent) throw new Error("textarea missing parent");
  let mirror = parent.querySelector<HTMLDivElement>(".slash-editor-mirror");
  if (!mirror) {
    mirror = document.createElement("div");
    mirror.className = "slash-editor-mirror";
    Object.assign(mirror.style, {
      position: "absolute",
      left: "-9999px",
      top: "0",
      visibility: "hidden",
      whiteSpace: "pre-wrap",
      wordWrap: "break-word",
      overflow: "hidden",
    } as CSSStyleDeclaration);
    parent.appendChild(mirror);
  }
  return mirror;
}
