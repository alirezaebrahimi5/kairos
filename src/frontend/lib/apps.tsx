import type { ReactNode } from "react";

export type AppDef = {
  id: string;
  name: string;
  href: string;
  color: string;
  description: string;
  icon: ReactNode;
};

const iconProps = {
  width: 28,
  height: 28,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
};

export const APPS: AppDef[] = [
  {
    id: "docs",
    name: "Docs",
    href: "/docs",
    color: "#1a73e8",
    description: "Write and collaborate on documents",
    icon: (
      <svg {...iconProps}>
        <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
        <path d="M14 3v5h5" />
        <path d="M9 13h6" />
        <path d="M9 17h6" />
        <path d="M9 9h2" />
      </svg>
    ),
  },
  {
    id: "sheets",
    name: "Sheets",
    href: "/sheets",
    color: "#34a853",
    description: "Crunch numbers in spreadsheets",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="4" width="18" height="16" rx="2" />
        <path d="M3 9h18" />
        <path d="M3 14h18" />
        <path d="M9 4v16" />
        <path d="M15 4v16" />
      </svg>
    ),
  },
  {
    id: "slides",
    name: "Slides",
    href: "/slides",
    color: "#fbbc04",
    description: "Design presentations",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="4" width="18" height="13" rx="2" />
        <path d="M8 20h8" />
        <path d="M12 17v3" />
        <path d="M7 9h10" />
        <path d="M7 13h6" />
      </svg>
    ),
  },
  {
    id: "mail",
    name: "Mail",
    href: "/mail",
    color: "#ea4335",
    description: "Send and receive messages",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="5" width="18" height="14" rx="2" />
        <path d="M3 7l9 7 9-7" />
      </svg>
    ),
  },
  {
    id: "drive",
    name: "Drive",
    href: "/drive",
    color: "#12b5cb",
    description: "Store and organize your files",
    icon: (
      <svg {...iconProps}>
        <path d="M8 3h8l6 10-4 8H6l-4-8z" />
        <path d="M8 3l6 10h8" />
        <path d="M16 3l-6 10-4 8" />
      </svg>
    ),
  },
  {
    id: "calendar",
    name: "Calendar",
    href: "/calendar",
    color: "#a142f4",
    description: "Schedule events and meetings",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M3 10h18" />
        <path d="M8 3v4" />
        <path d="M16 3v4" />
      </svg>
    ),
  },
  {
    id: "notes",
    name: "Notes",
    href: "/notes",
    color: "#f29900",
    description: "Capture ideas on the fly",
    icon: (
      <svg {...iconProps}>
        <path d="M4 4h16v16H4z" />
        <path d="M8 9h8" />
        <path d="M8 13h8" />
        <path d="M8 17h5" />
      </svg>
    ),
  },
  {
    id: "daily",
    name: "Daily",
    href: "/daily",
    color: "#0f9d58",
    description: "Your journal, one day at a time",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="5" width="18" height="16" rx="2" />
        <path d="M3 10h18" />
        <path d="M8 3v4" />
        <path d="M16 3v4" />
        <path d="M8 14h4" />
        <path d="M8 17h6" />
      </svg>
    ),
  },
  {
    id: "graph",
    name: "Graph",
    href: "/graph",
    color: "#a142f4",
    description: "Visualize how your notes connect",
    icon: (
      <svg {...iconProps}>
        <circle cx="5" cy="6" r="2" />
        <circle cx="19" cy="6" r="2" />
        <circle cx="12" cy="13" r="2" />
        <circle cx="6" cy="19" r="2" />
        <circle cx="18" cy="19" r="2" />
        <path d="M7 6l3.5 6" />
        <path d="M17 6l-3.5 6" />
        <path d="M11 14l-4 4" />
        <path d="M13 14l4 4" />
      </svg>
    ),
  },
  {
    id: "tags",
    name: "Tags",
    href: "/tags",
    color: "#ff7043",
    description: "Faceted navigation by hashtag",
    icon: (
      <svg {...iconProps}>
        <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
        <circle cx="7.5" cy="7.5" r="1.5" />
      </svg>
    ),
  },
  {
    id: "tasks",
    name: "Tasks",
    href: "/tasks",
    color: "#16a34a",
    description: "Every checkbox from notes and docs, in one inbox",
    icon: (
      <svg {...iconProps}>
        <rect x="4" y="4" width="6" height="6" rx="1" />
        <path d="M5 7l2 2 3-4" />
        <path d="M14 6h6" />
        <path d="M14 10h4" />
        <rect x="4" y="14" width="6" height="6" rx="1" />
        <path d="M14 16h6" />
        <path d="M14 20h4" />
      </svg>
    ),
  },
  {
    id: "templates",
    name: "Templates",
    href: "/templates",
    color: "#7c3aed",
    description: "Reusable starting points for docs, notes, and journals",
    icon: (
      <svg {...iconProps}>
        <rect x="4" y="3" width="12" height="18" rx="2" />
        <path d="M20 7v12a2 2 0 0 1-2 2h-2" />
        <path d="M8 8h5" />
        <path d="M8 12h5" />
        <path d="M8 16h3" />
      </svg>
    ),
  },
  {
    id: "objects",
    name: "Objects",
    href: "/objects",
    color: "#0ea5a4",
    description: "Define custom types with typed fields and browse records",
    icon: (
      <svg {...iconProps}>
        <rect x="3" y="3" width="7" height="7" rx="1" />
        <rect x="14" y="3" width="7" height="7" rx="1" />
        <rect x="3" y="14" width="7" height="7" rx="1" />
        <rect x="14" y="14" width="7" height="7" rx="1" />
      </svg>
    ),
  },
  {
    id: "trash",
    name: "Trash",
    href: "/trash",
    color: "#6b7079",
    description: "Restore or purge anything you've deleted",
    icon: (
      <svg {...iconProps}>
        <path d="M3 6h18" />
        <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
        <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
        <path d="M10 11v6" />
        <path d="M14 11v6" />
      </svg>
    ),
  },
];

export function getApp(id: string): AppDef | undefined {
  return APPS.find((a) => a.id === id);
}
