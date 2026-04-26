import type { Doc, Note } from "./types";

export type LinkTarget =
  | { kind: "doc"; id: string; title: string }
  | { kind: "note"; id: string; title: string }
  | { kind: "unresolved"; title: string };

export type LinkIndex = {
  /** normalizedTitle → first matching target */
  byTitle: Map<string, LinkTarget>;
  /** sourceKey (`doc:ID` | `note:ID`) → set of targetKeys it references */
  outgoing: Map<string, Set<string>>;
  /** targetKey → set of sourceKeys that reference it */
  incoming: Map<string, Set<string>>;
  /** All raw link occurrences keyed by source */
  mentions: Map<string, LinkMention[]>;
};

export type LinkMention = {
  title: string;
  alias?: string;
  target: LinkTarget;
};

export const WIKI_LINK_RE = /\[\[([^\[\]]+?)\]\]/g;
export const HASHTAG_RE = /(^|\s)#([\p{L}\p{N}_-]+)/gu;

function norm(s: string): string {
  return s.trim().toLowerCase();
}

export function parseWikiLinks(body: string): { title: string; alias?: string }[] {
  const out: { title: string; alias?: string }[] = [];
  WIKI_LINK_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = WIKI_LINK_RE.exec(body))) {
    const raw = m[1];
    const [titlePart, aliasPart] = raw.split("|").map((s) => s.trim());
    if (!titlePart) continue;
    out.push({ title: titlePart, alias: aliasPart });
  }
  return out;
}

export function extractHashtags(body: string): string[] {
  const out = new Set<string>();
  HASHTAG_RE.lastIndex = 0;
  let m: RegExpExecArray | null;
  while ((m = HASHTAG_RE.exec(body))) {
    out.add(m[2].toLowerCase());
  }
  return [...out];
}

export function keyFor(t: LinkTarget): string {
  if (t.kind === "unresolved") return `unresolved:${norm(t.title)}`;
  return `${t.kind}:${t.id}`;
}

export function sourceKey(kind: "doc" | "note", id: string): string {
  return `${kind}:${id}`;
}

/**
 * Build a link index over the active space's docs and notes.
 *
 * Resolution rules:
 *   1. notes take precedence over docs on a title tie (notes are smaller, more
 *      "atomic" in a PKM sense, so wiki-linking usually targets them first)
 *   2. otherwise falls through to docs
 *   3. anything unmatched becomes an `unresolved` target so the UI can offer a
 *      "create from link" affordance.
 */
export function buildLinkIndex(notes: Note[], docs: Doc[]): LinkIndex {
  const byTitle = new Map<string, LinkTarget>();
  for (const d of docs) {
    byTitle.set(norm(d.title), { kind: "doc", id: d.id, title: d.title });
  }
  for (const n of notes) {
    byTitle.set(norm(n.title), { kind: "note", id: n.id, title: n.title });
  }

  const outgoing = new Map<string, Set<string>>();
  const incoming = new Map<string, Set<string>>();
  const mentions = new Map<string, LinkMention[]>();

  const addEdge = (src: string, tgt: string) => {
    if (!outgoing.has(src)) outgoing.set(src, new Set());
    outgoing.get(src)!.add(tgt);
    if (!incoming.has(tgt)) incoming.set(tgt, new Set());
    incoming.get(tgt)!.add(src);
  };

  const process = (
    kind: "doc" | "note",
    id: string,
    body: string,
    title: string,
  ) => {
    void title;
    const src = sourceKey(kind, id);
    const raws = parseWikiLinks(body);
    const list: LinkMention[] = [];
    for (const { title: t, alias } of raws) {
      const target: LinkTarget = byTitle.get(norm(t)) ?? {
        kind: "unresolved",
        title: t,
      };
      list.push({ title: t, alias, target });
      addEdge(src, keyFor(target));
    }
    if (list.length) mentions.set(src, list);
  };

  for (const d of docs) process("doc", d.id, d.content, d.title);
  for (const n of notes) process("note", n.id, n.body, n.title);

  return { byTitle, outgoing, incoming, mentions };
}

export function resolveTitle(index: LinkIndex, title: string): LinkTarget {
  return index.byTitle.get(norm(title)) ?? { kind: "unresolved", title };
}

export function hrefFor(target: LinkTarget): string | null {
  if (target.kind === "doc") return `/docs/edit?id=${target.id}`;
  if (target.kind === "note") return `/notes?id=${encodeURIComponent(target.id)}`;
  return null;
}
