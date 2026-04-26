import type { Doc, Note } from "./types";

/**
 * Task parsing rules
 * ------------------
 *   `- [ ] text`  → pending task
 *   `- [x] text`  → completed task (also `X`)
 *
 * We collect every occurrence in every note/doc body as a `Task` pointing back
 * to its source line. Toggling a task writes back into the source body at that
 * exact line index, so the markdown itself remains the source of truth — no
 * separate task store to keep in sync.
 *
 * Optional inline metadata:
 *   #hashtag → tag
 *   @YYYY-MM-DD → due date
 *   @today / @tomorrow → relative due
 */

export type TaskStatus = "pending" | "done";

export type Task = {
  id: string;
  status: TaskStatus;
  text: string;
  tags: string[];
  due?: string;
  dueTs?: number;
  source: {
    kind: "doc" | "note";
    id: string;
    title: string;
    lineIndex: number;
    raw: string;
  };
};

const TASK_RE = /^(\s*)[-*]\s\[( |x|X)\]\s(.*)$/;

export function parseTasks(notes: Note[], docs: Doc[]): Task[] {
  const out: Task[] = [];
  const push = (
    kind: "doc" | "note",
    id: string,
    title: string,
    body: string,
  ) => {
    const lines = body.split("\n");
    for (let i = 0; i < lines.length; i++) {
      const m = TASK_RE.exec(lines[i]);
      if (!m) continue;
      const status: TaskStatus = m[2] === " " ? "pending" : "done";
      const text = m[3];
      const { due, dueTs } = extractDue(text);
      out.push({
        id: `${kind}:${id}:${i}`,
        status,
        text,
        tags: extractTags(text),
        due,
        dueTs,
        source: { kind, id, title, lineIndex: i, raw: lines[i] },
      });
    }
  };
  for (const n of notes) push("note", n.id, n.title || "Untitled", n.body);
  for (const d of docs) push("doc", d.id, d.title || "Untitled", d.content);
  return out;
}

export function toggleTaskInBody(body: string, lineIndex: number): string {
  const lines = body.split("\n");
  if (lineIndex < 0 || lineIndex >= lines.length) return body;
  const m = TASK_RE.exec(lines[lineIndex]);
  if (!m) return body;
  const next = m[2] === " " ? "[x]" : "[ ]";
  lines[lineIndex] = lines[lineIndex].replace(/\[( |x|X)\]/, next);
  return lines.join("\n");
}

function extractTags(s: string): string[] {
  const out = new Set<string>();
  const re = /(^|\s)#([\p{L}\p{N}_-]+)/gu;
  let m: RegExpExecArray | null;
  while ((m = re.exec(s))) out.add(m[2].toLowerCase());
  return [...out];
}

function extractDue(s: string): { due?: string; dueTs?: number } {
  const iso = /@(\d{4}-\d{2}-\d{2})/.exec(s);
  if (iso) {
    const ts = new Date(iso[1] + "T00:00:00").getTime();
    return { due: iso[1], dueTs: isNaN(ts) ? undefined : ts };
  }
  const rel = /@(today|tomorrow|yesterday)\b/i.exec(s);
  if (rel) {
    const d = new Date();
    d.setHours(0, 0, 0, 0);
    const delta =
      rel[1].toLowerCase() === "tomorrow"
        ? 1
        : rel[1].toLowerCase() === "yesterday"
        ? -1
        : 0;
    d.setDate(d.getDate() + delta);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return { due: `${y}-${m}-${day}`, dueTs: d.getTime() };
  }
  return {};
}

export function classifyDue(ts?: number): "overdue" | "today" | "soon" | "later" | "none" {
  if (!ts) return "none";
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  const today = now.getTime();
  const soon = today + 7 * 86400000;
  if (ts < today) return "overdue";
  if (ts === today) return "today";
  if (ts < soon) return "soon";
  return "later";
}
