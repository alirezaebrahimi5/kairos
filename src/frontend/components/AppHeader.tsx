"use client";

import Link from "next/link";
import type { ReactNode } from "react";

export function AppHeader({
  title,
  icon,
  color,
  backHref,
  actions,
  subtitle,
}: {
  title: string;
  icon?: ReactNode;
  color?: string;
  backHref?: string;
  actions?: ReactNode;
  subtitle?: ReactNode;
}) {
  return (
    <header
      style={{
        display: "flex",
        alignItems: "center",
        gap: 12,
        padding: "1rem 1.5rem",
        borderBottom: "1px solid var(--border)",
        background: "var(--surface)",
      }}
    >
      {backHref ? (
        <Link href={backHref} className="btn ghost" aria-label="Back">
          ← Back
        </Link>
      ) : null}
      {icon ? (
        <div
          style={{
            width: 36,
            height: 36,
            borderRadius: 10,
            background: color ? `${color}1f` : "var(--bg-elev-2)",
            color: color ?? "var(--accent)",
            display: "grid",
            placeItems: "center",
          }}
        >
          {icon}
        </div>
      ) : null}
      <div style={{ flex: 1, minWidth: 0 }}>
        <h1
          style={{
            margin: 0,
            fontSize: "1.25rem",
            fontWeight: 600,
            whiteSpace: "nowrap",
            overflow: "hidden",
            textOverflow: "ellipsis",
          }}
        >
          {title}
        </h1>
        {subtitle ? (
          <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
            {subtitle}
          </div>
        ) : null}
      </div>
      <div className="row" style={{ gap: 8 }}>
        {actions}
      </div>
    </header>
  );
}
