export type Theme = "light" | "dark";

export type Space = {
  id: string;
  name: string;
  emoji: string;
  color: string;
  createdAt: number;
};

export type Doc = {
  id: string;
  title: string;
  content: string;
  updatedAt: number;
  createdAt: number;
};

export type Sheet = {
  id: string;
  title: string;
  rows: number;
  cols: number;
  cells: Record<string, string>;
  updatedAt: number;
  createdAt: number;
};

/**
 * A free-form element placed on a slide canvas. Coordinates are in
 * *percentage* of the slide so the layout stays consistent across
 * zoom levels and thumbnail sizes.
 */
export type SlideElement = {
  id: string;
  kind: "text" | "image" | "shape";
  x: number; // 0..100 (%)
  y: number; // 0..100 (%)
  w: number; // 0..100 (%)
  h: number; // 0..100 (%)
  text?: string;
  src?: string; // image URL for kind=image
  color?: string;
  fontSize?: number;
  fontWeight?: number;
  bg?: string; // shape/background fill
};

export type Slide = {
  id: string;
  title: string;
  body: string;
  background: string;
  /**
   * Free-form canvas elements. Optional for backward compatibility
   * with decks authored before the canvas editor shipped.
   */
  elements?: SlideElement[];
};

export type SlideDeck = {
  id: string;
  title: string;
  slides: Slide[];
  updatedAt: number;
  createdAt: number;
};

export type Note = {
  id: string;
  title: string;
  body: string;
  tags: string[];
  updatedAt: number;
  createdAt: number;
};

export type DriveItem = {
  id: string;
  name: string;
  kind: "folder" | "file";
  parentId: string | null;
  mime?: string;
  size?: number;
  content?: string;
  storageBacked?: boolean;
  checksumSha256?: string;
  createdAt: number;
  updatedAt: number;
};

export type CalendarEvent = {
  id: string;
  title: string;
  description?: string;
  start: string;
  end: string;
  color: string;
  location?: string;
  allDay?: boolean;
};

export type Mail = {
  id: string;
  from: string;
  to: string;
  subject: string;
  body: string;
  date: number;
  read: boolean;
  starred: boolean;
  folder: "inbox" | "sent" | "drafts" | "trash";
};

export type Template = {
  id: string;
  name: string;
  target: "doc" | "note" | "daily";
  titlePattern?: string;
  body: string;
  tags?: string[];
  builtIn?: boolean;
  createdAt: number;
  updatedAt: number;
};

export type SpaceData = {
  docs: Doc[];
  sheets: Sheet[];
  decks: SlideDeck[];
  notes: Note[];
  drive: DriveItem[];
  events: CalendarEvent[];
  mail: Mail[];
  templates: Template[];
};

export type AppState = {
  theme: Theme;
  spaces: Space[];
  activeSpaceId: string;
  dataBySpace: Record<string, SpaceData>;
};
