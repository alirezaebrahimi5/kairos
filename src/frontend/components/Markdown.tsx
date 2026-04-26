"use client";

import Link from "next/link";
import { useMemo, type ReactNode } from "react";
import {
  WIKI_LINK_RE,
  HASHTAG_RE,
  type LinkIndex,
  resolveTitle,
  hrefFor,
} from "@/lib/links";

type Props = {
  source: string;
  index: LinkIndex;
  onCreateFromLink?: (title: string) => void;
};

/**
 * A minimal, dependency-free Markdown renderer that knows how to:
 *   - render `#`, `##`, `###` headings
 *   - render `-` / `*` bullet lists
 *   - render `> ` block quotes
 *   - render fenced ``` code blocks
 *   - render inline **bold**, *italic*, `code`, [label](url)
 *   - render Obsidian-style [[wiki links]] (with optional |alias), resolved
 *     against the app's LinkIndex
 *   - render #hashtags
 *
 * The goal is "good enough preview for knowledge-management use" — not a
 * competitor to remark/markdown-it. Keeps the bundle tiny.
 */
export function Markdown({ source, index, onCreateFromLink }: Props) {
  const nodes = useMemo(
    () => renderBlocks(source, index, onCreateFromLink),
    [source, index, onCreateFromLink],
  );
  return <div className="md">{nodes}</div>;
}

function renderBlocks(
  src: string,
  index: LinkIndex,
  onCreateFromLink?: (title: string) => void,
): ReactNode[] {
  const out: ReactNode[] = [];
  const lines = src.split("\n");
  let i = 0;
  let key = 0;
  while (i < lines.length) {
    const line = lines[i];

    if (/^```/.test(line)) {
      const buf: string[] = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i])) {
        buf.push(lines[i]);
        i++;
      }
      i++;
      out.push(
        <pre
          key={key++}
          style={{
            background: "var(--surface-alt)",
            border: "1px solid var(--border)",
            borderRadius: 8,
            padding: 12,
            fontSize: 13,
            overflowX: "auto",
          }}
        >
          <code>{buf.join("\n")}</code>
        </pre>,
      );
      continue;
    }

    const h = /^(#{1,3})\s+(.*)$/.exec(line);
    if (h) {
      const level = h[1].length;
      const text = h[2];
      const children = renderInline(text, index, onCreateFromLink, `h${key}`);
      if (level === 1)
        out.push(
          <h1 key={key++} style={{ fontSize: "1.8rem", margin: "1.2em 0 0.4em" }}>
            {children}
          </h1>,
        );
      else if (level === 2)
        out.push(
          <h2 key={key++} style={{ fontSize: "1.4rem", margin: "1.1em 0 0.4em" }}>
            {children}
          </h2>,
        );
      else
        out.push(
          <h3 key={key++} style={{ fontSize: "1.15rem", margin: "1em 0 0.3em" }}>
            {children}
          </h3>,
        );
      i++;
      continue;
    }

    if (/^[-*]\s+/.test(line)) {
      const items: ReactNode[] = [];
      let idx = 0;
      while (i < lines.length && /^[-*]\s+/.test(lines[i])) {
        const content = lines[i].replace(/^[-*]\s+/, "");
        items.push(
          <li key={idx++}>
            {renderInline(content, index, onCreateFromLink, `li${key}-${idx}`)}
          </li>,
        );
        i++;
      }
      out.push(
        <ul key={key++} style={{ paddingLeft: 22, margin: "0.4em 0" }}>
          {items}
        </ul>,
      );
      continue;
    }

    if (/^>\s?/.test(line)) {
      const buf: string[] = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) {
        buf.push(lines[i].replace(/^>\s?/, ""));
        i++;
      }
      out.push(
        <blockquote
          key={key++}
          style={{
            borderLeft: "3px solid var(--border-strong)",
            margin: "0.6em 0",
            padding: "0.2em 0.8em",
            color: "var(--text-muted)",
          }}
        >
          {renderInline(buf.join(" "), index, onCreateFromLink, `bq${key}`)}
        </blockquote>,
      );
      continue;
    }

    if (line.trim() === "") {
      i++;
      continue;
    }

    const buf = [line];
    i++;
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,3})\s+/.test(lines[i]) &&
      !/^[-*]\s+/.test(lines[i]) &&
      !/^>\s?/.test(lines[i]) &&
      !/^```/.test(lines[i])
    ) {
      buf.push(lines[i]);
      i++;
    }
    out.push(
      <p key={key++} style={{ margin: "0.4em 0", lineHeight: 1.65 }}>
        {renderInline(buf.join(" "), index, onCreateFromLink, `p${key}`)}
      </p>,
    );
  }
  return out;
}

type Segment =
  | { kind: "text"; value: string }
  | { kind: "bold"; value: string }
  | { kind: "italic"; value: string }
  | { kind: "code"; value: string }
  | { kind: "link"; label: string; href: string }
  | { kind: "wiki"; title: string; alias?: string }
  | { kind: "hashtag"; value: string };

function tokenize(input: string): Segment[] {
  const segments: Segment[] = [];

  type Match = { idx: number; len: number; seg: Segment };
  const matches: Match[] = [];

  WIKI_LINK_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = WIKI_LINK_RE.exec(input))) {
    const parts = m[1].split("|").map((s) => s.trim());
    matches.push({
      idx: m.index,
      len: m[0].length,
      seg: { kind: "wiki", title: parts[0], alias: parts[1] },
    });
  }

  HASHTAG_RE.lastIndex = 0;
  while ((m = HASHTAG_RE.exec(input))) {
    const lead = m[1].length;
    matches.push({
      idx: m.index + lead,
      len: m[0].length - lead,
      seg: { kind: "hashtag", value: m[2] },
    });
  }

  const mdLink = /\[([^\]]+)\]\(([^)]+)\)/g;
  while ((m = mdLink.exec(input))) {
    matches.push({
      idx: m.index,
      len: m[0].length,
      seg: { kind: "link", label: m[1], href: m[2] },
    });
  }

  const code = /`([^`]+)`/g;
  while ((m = code.exec(input))) {
    matches.push({
      idx: m.index,
      len: m[0].length,
      seg: { kind: "code", value: m[1] },
    });
  }

  const bold = /\*\*([^*]+)\*\*/g;
  while ((m = bold.exec(input))) {
    matches.push({
      idx: m.index,
      len: m[0].length,
      seg: { kind: "bold", value: m[1] },
    });
  }

  const italic = /(?<!\*)\*([^*]+)\*(?!\*)/g;
  while ((m = italic.exec(input))) {
    matches.push({
      idx: m.index,
      len: m[0].length,
      seg: { kind: "italic", value: m[1] },
    });
  }

  matches.sort((a, b) => a.idx - b.idx || b.len - a.len);
  const dedup: Match[] = [];
  let cursor = -1;
  for (const m2 of matches) {
    if (m2.idx >= cursor) {
      dedup.push(m2);
      cursor = m2.idx + m2.len;
    }
  }

  let pos = 0;
  for (const m3 of dedup) {
    if (m3.idx > pos) {
      segments.push({ kind: "text", value: input.slice(pos, m3.idx) });
    }
    segments.push(m3.seg);
    pos = m3.idx + m3.len;
  }
  if (pos < input.length) {
    segments.push({ kind: "text", value: input.slice(pos) });
  }
  return segments;
}

function renderInline(
  input: string,
  idx: LinkIndex,
  onCreateFromLink: ((title: string) => void) | undefined,
  keyPrefix: string,
): ReactNode[] {
  const segs = tokenize(input);
  return segs.map((s, i) => {
    const k = `${keyPrefix}-${i}`;
    switch (s.kind) {
      case "text":
        return <span key={k}>{s.value}</span>;
      case "bold":
        return <strong key={k}>{s.value}</strong>;
      case "italic":
        return <em key={k}>{s.value}</em>;
      case "code":
        return (
          <code
            key={k}
            style={{
              background: "var(--surface-alt)",
              border: "1px solid var(--border)",
              borderRadius: 4,
              padding: "0 4px",
              fontSize: "0.92em",
            }}
          >
            {s.value}
          </code>
        );
      case "link":
        return (
          <a key={k} href={s.href} target="_blank" rel="noreferrer">
            {s.label}
          </a>
        );
      case "hashtag":
        return (
          <Link
            key={k}
            href={`/tags?tag=${encodeURIComponent(s.value)}`}
            style={{
              color: "var(--accent)",
              background: "var(--accent-weak)",
              padding: "1px 6px",
              borderRadius: 999,
              fontSize: "0.85em",
              textDecoration: "none",
            }}
          >
            #{s.value}
          </Link>
        );
      case "wiki": {
        const target = resolveTitle(idx, s.title);
        const label = s.alias ?? s.title;
        const href = hrefFor(target);
        if (href) {
          return (
            <Link
              key={k}
              href={href}
              style={{
                color: "var(--accent)",
                textDecoration: "underline",
                textDecorationStyle: "solid",
              }}
            >
              {label}
            </Link>
          );
        }
        return (
          <button
            key={k}
            type="button"
            onClick={() => onCreateFromLink?.(s.title)}
            title={`Create "${s.title}"`}
            style={{
              background: "transparent",
              border: "none",
              color: "var(--text-muted)",
              textDecoration: "underline",
              textDecorationStyle: "dashed",
              cursor: onCreateFromLink ? "pointer" : "help",
              padding: 0,
              font: "inherit",
            }}
          >
            {label}
          </button>
        );
      }
    }
  });
}
