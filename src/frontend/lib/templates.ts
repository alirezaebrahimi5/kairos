import type { Template } from "./types";

/**
 * Resolve `{{date}}`, `{{time}}`, `{{cursor}}` and a few other common
 * placeholders in a template body + titlePattern. Keep this deliberately
 * small — if we want full logic eventually we can swap in a proper engine.
 */
export type TemplateContext = {
  date?: Date;
  title?: string;
};

export function renderTemplate(
  body: string,
  ctx: TemplateContext = {},
): string {
  const d = ctx.date ?? new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  const iso = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const time = `${pad(d.getHours())}:${pad(d.getMinutes())}`;
  return body
    .replace(/\{\{date\}\}/g, iso)
    .replace(/\{\{time\}\}/g, time)
    .replace(/\{\{datetime\}\}/g, `${iso} ${time}`)
    .replace(/\{\{title\}\}/g, ctx.title ?? "")
    .replace(/\{\{cursor\}\}/g, "");
}

export function cursorOffsetOf(rendered: string, source: string): number {
  // When the source has {{cursor}}, find where the caret should land in the
  // rendered text (we render the exact same way, just after the stripping).
  const marker = "{{cursor}}";
  const idx = source.indexOf(marker);
  if (idx === -1) return rendered.length;
  const prefix = source.slice(0, idx);
  const renderedPrefix = renderTemplate(prefix);
  return renderedPrefix.length;
}

export function renderTitle(
  tpl: Template,
  ctx: TemplateContext = {},
): string {
  if (!tpl.titlePattern) return ctx.title ?? tpl.name;
  return renderTemplate(tpl.titlePattern, ctx);
}

export function filterByTarget(
  all: Template[],
  target: Template["target"],
): Template[] {
  return all.filter((t) => t.target === target);
}
