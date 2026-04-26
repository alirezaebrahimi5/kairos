/**
 * Typed client for the Kairos REST API.
 *
 * This is the single place where backend ↔ frontend shape translation
 * happens: backend uses snake_case, ISO timestamps and explicit UUIDs;
 * the frontend uses camelCase, numeric epoch-ms timestamps and opaque
 * string ids. All API calls flow through this module so the rest of the
 * app never knows the backend wire format exists.
 */

import { apiJson, getApiBase } from "./api";
import type {
  CalendarEvent,
  Doc,
  DriveItem,
  Mail,
  Note,
  Sheet,
  Slide,
  SlideDeck,
  Space,
} from "./types";

// ──────────────────────────────────────────────────────────────────
// Raw wire shapes (snake_case from FastAPI)
// ──────────────────────────────────────────────────────────────────

type BackendPaginated<T> = {
  items: T[];
  pagination: { limit: number; offset: number; total: number };
};

export type BackendSpace = {
  id: string;
  name: string;
  emoji: string;
  color: string;
  created_at: string;
  updated_at: string;
};

type BackendDoc = {
  id: string;
  space_id: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
};

type BackendNote = {
  id: string;
  space_id: string;
  title: string;
  body: string;
  tags: string[];
  pinned: boolean;
  created_at: string;
  updated_at: string;
};

type BackendEvent = {
  id: string;
  space_id: string;
  title: string;
  description: string;
  location: string;
  starts_at: string;
  ends_at: string;
  color: string;
  all_day: boolean;
  created_at: string;
  updated_at: string;
};

type BackendDriveItem = {
  id: string;
  space_id: string;
  parent_id: string | null;
  kind: "folder" | "file";
  name: string;
  mime_type: string;
  size: number;
  created_at: string;
  updated_at: string;
  content?: string | null;
  storage_backed?: boolean;
  checksum_sha256?: string | null;
};

type BackendMail = {
  id: string;
  space_id: string;
  folder: "inbox" | "sent" | "drafts" | "trash";
  sender: string;
  recipient: string;
  subject: string;
  body: string;
  read: boolean;
  starred: boolean;
  sent_at: string;
  updated_at: string;
};

type BackendSheet = {
  id: string;
  space_id: string;
  title: string;
  rows: number;
  cols: number;
  cells: Record<string, string>;
  created_at: string;
  updated_at: string;
};

type BackendSlide = {
  id: string;
  title: string;
  body: string;
  background: string;
  order: number;
};

type BackendDeck = {
  id: string;
  space_id: string;
  title: string;
  slides: BackendSlide[];
  created_at: string;
  updated_at: string;
};

export type BackendChatAction = {
  tool: string;
  args: Record<string, unknown>;
  result?: Record<string, unknown> | null;
};

export type BackendChatResponse = {
  reply: string;
  intent: string;
  actions: BackendChatAction[];
};

export type SearchHit = {
  kind: "doc" | "note" | "event" | "mail" | "drive" | "sheet" | "deck";
  id: string;
  space_id: string;
  title: string;
  snippet: string;
  score: number;
};

export type SpaceExport = {
  version: number;
  exported_at: string;
  space: BackendSpace;
  docs: BackendDoc[];
  notes: BackendNote[];
  events: BackendEvent[];
  drive: BackendDriveItem[];
  mail: BackendMail[];
  sheets: BackendSheet[];
  decks: BackendDeck[];
};

export type TrashKind =
  | "doc"
  | "note"
  | "event"
  | "drive"
  | "sheet"
  | "deck";

export type BackendTrashItem = {
  id: string;
  space_id: string;
  kind: TrashKind;
  entity_id: string;
  title: string;
  deleted_at: string;
  payload: Record<string, unknown>;
};

export type ImportSpaceResult = {
  imported: Record<string, number>;
  skipped: Record<string, number>;
};

// ──────────────────────────────────────────────────────────────────
// Shape adapters (wire → frontend domain types)
// ──────────────────────────────────────────────────────────────────

const ms = (iso: string): number => new Date(iso).getTime();

export function toSpace(b: BackendSpace): Space {
  return {
    id: b.id,
    name: b.name,
    emoji: b.emoji,
    color: b.color,
    createdAt: ms(b.created_at),
  };
}

export function toDoc(b: BackendDoc): Doc {
  return {
    id: b.id,
    title: b.title,
    content: b.content,
    createdAt: ms(b.created_at),
    updatedAt: ms(b.updated_at),
  };
}

export function toNote(b: BackendNote): Note {
  return {
    id: b.id,
    title: b.title,
    body: b.body,
    tags: b.tags,
    createdAt: ms(b.created_at),
    updatedAt: ms(b.updated_at),
  };
}

export function toEvent(b: BackendEvent): CalendarEvent {
  return {
    id: b.id,
    title: b.title,
    description: b.description || undefined,
    start: b.starts_at,
    end: b.ends_at,
    color: b.color,
    location: b.location || undefined,
    allDay: b.all_day || undefined,
  };
}

export function toDriveItem(b: BackendDriveItem): DriveItem {
  return {
    id: b.id,
    name: b.name,
    kind: b.kind,
    parentId: b.parent_id,
    mime: b.mime_type,
    size: b.size,
    content: b.content ?? undefined,
    storageBacked: b.storage_backed ?? false,
    checksumSha256: b.checksum_sha256 ?? undefined,
    createdAt: ms(b.created_at),
    updatedAt: ms(b.updated_at),
  };
}

export function toMail(b: BackendMail): Mail {
  return {
    id: b.id,
    from: b.sender,
    to: b.recipient,
    subject: b.subject,
    body: b.body,
    date: ms(b.sent_at),
    read: b.read,
    starred: b.starred,
    folder: b.folder,
  };
}

export function toSheet(b: BackendSheet): Sheet {
  return {
    id: b.id,
    title: b.title,
    rows: b.rows,
    cols: b.cols,
    cells: b.cells,
    createdAt: ms(b.created_at),
    updatedAt: ms(b.updated_at),
  };
}

export function toDeck(b: BackendDeck): SlideDeck {
  return {
    id: b.id,
    title: b.title,
    slides: b.slides
      .slice()
      .sort((a, z) => a.order - z.order)
      .map(
        (s): Slide => ({
          id: s.id,
          title: s.title,
          body: s.body,
          background: s.background,
        }),
      ),
    createdAt: ms(b.created_at),
    updatedAt: ms(b.updated_at),
  };
}

// ──────────────────────────────────────────────────────────────────
// API surface
// ──────────────────────────────────────────────────────────────────

export const backend = {
  base: getApiBase(),

  async health(): Promise<{ status: string } | null> {
    try {
      return await apiJson<{ status: string }>("/api/v1/health");
    } catch {
      return null;
    }
  },

  // ---------- spaces ----------
  async listSpaces(): Promise<BackendSpace[]> {
    return apiJson<BackendSpace[]>("/api/v1/spaces");
  },
  async createSpace(
    input: { id?: string; name: string; emoji: string; color: string },
  ): Promise<BackendSpace> {
    return apiJson<BackendSpace>("/api/v1/spaces", {
      method: "POST",
      json: input,
    });
  },
  async ensureSpace(
    input: { id?: string; name: string; emoji: string; color: string },
  ): Promise<BackendSpace> {
    if (input.id) {
      try {
        return await apiJson<BackendSpace>(`/api/v1/spaces/${input.id}`);
      } catch {
        // fall through to create
      }
    }
    return this.createSpace(input);
  },
  async updateSpace(
    id: string,
    patch: { name?: string; emoji?: string; color?: string },
  ): Promise<BackendSpace> {
    return apiJson<BackendSpace>(`/api/v1/spaces/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteSpace(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/spaces/${id}`, { method: "DELETE" });
  },
  async exportSpace(id: string): Promise<SpaceExport> {
    return apiJson<SpaceExport>(`/api/v1/spaces/${id}/export`);
  },
  async importSpace(
    id: string,
    payload: Partial<SpaceExport>,
  ): Promise<ImportSpaceResult> {
    return apiJson<ImportSpaceResult>(`/api/v1/spaces/${id}/import`, {
      method: "POST",
      json: payload,
    });
  },

  // ---------- docs ----------
  async listDocs(spaceId: string): Promise<BackendDoc[]> {
    const r = await apiJson<BackendPaginated<BackendDoc>>(
      `/api/v1/docs?space_id=${spaceId}&limit=200`,
    );
    return r.items;
  },
  async createDoc(input: {
    id?: string;
    space_id: string;
    title: string;
    content?: string;
  }): Promise<BackendDoc> {
    return apiJson<BackendDoc>("/api/v1/docs", {
      method: "POST",
      json: input,
    });
  },
  async updateDoc(
    id: string,
    patch: { title?: string; content?: string },
  ): Promise<BackendDoc> {
    return apiJson<BackendDoc>(`/api/v1/docs/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteDoc(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/docs/${id}`, { method: "DELETE" });
  },

  // ---------- notes ----------
  async listNotes(spaceId: string): Promise<BackendNote[]> {
    const r = await apiJson<BackendPaginated<BackendNote>>(
      `/api/v1/notes?space_id=${spaceId}&limit=200`,
    );
    return r.items;
  },
  async createNote(input: {
    id?: string;
    space_id: string;
    title: string;
    body?: string;
    tags?: string[];
  }): Promise<BackendNote> {
    return apiJson<BackendNote>("/api/v1/notes", {
      method: "POST",
      json: input,
    });
  },
  async updateNote(
    id: string,
    patch: { title?: string; body?: string; tags?: string[]; pinned?: boolean },
  ): Promise<BackendNote> {
    return apiJson<BackendNote>(`/api/v1/notes/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteNote(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/notes/${id}`, { method: "DELETE" });
  },

  // ---------- events ----------
  async listEvents(spaceId: string): Promise<BackendEvent[]> {
    const r = await apiJson<BackendPaginated<BackendEvent>>(
      `/api/v1/events?space_id=${spaceId}&limit=200`,
    );
    return r.items;
  },
  async createEvent(input: {
    id?: string;
    space_id: string;
    title: string;
    starts_at: string;
    ends_at: string;
    description?: string;
    location?: string;
    color?: string;
    all_day?: boolean;
  }): Promise<BackendEvent> {
    return apiJson<BackendEvent>("/api/v1/events", {
      method: "POST",
      json: input,
    });
  },
  async updateEvent(
    id: string,
    patch: {
      title?: string;
      starts_at?: string;
      ends_at?: string;
      description?: string;
      location?: string;
      color?: string;
      all_day?: boolean;
    },
  ): Promise<BackendEvent> {
    return apiJson<BackendEvent>(`/api/v1/events/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteEvent(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/events/${id}`, { method: "DELETE" });
  },

  // ---------- drive ----------
  async listDrive(spaceId: string): Promise<BackendDriveItem[]> {
    return apiJson<BackendDriveItem[]>(
      `/api/v1/drive?space_id=${spaceId}`,
    );
  },
  async createFolder(input: {
    id?: string;
    space_id: string;
    name: string;
    parent_id?: string | null;
  }): Promise<BackendDriveItem> {
    return apiJson<BackendDriveItem>("/api/v1/drive/folders", {
      method: "POST",
      json: input,
    });
  },
  async createFile(input: {
    id?: string;
    space_id: string;
    name: string;
    parent_id?: string | null;
    content?: string;
    mime_type?: string;
  }): Promise<BackendDriveItem> {
    return apiJson<BackendDriveItem>("/api/v1/drive/files", {
      method: "POST",
      json: input,
    });
  },
  async updateDriveItem(
    id: string,
    patch: {
      name?: string;
      parent_id?: string | null;
      move?: boolean;
      content?: string;
      mime_type?: string;
    },
  ): Promise<BackendDriveItem> {
    return apiJson<BackendDriveItem>(`/api/v1/drive/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteDriveItem(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/drive/${id}`, { method: "DELETE" });
  },
  /**
   * Upload binary bytes into the configured ObjectStore. Uses the
   * ``multipart/form-data`` POST path which every backend (local FS,
   * S3, R2, MinIO) supports via the API. For >32 MiB files, prefer
   * ``presignDriveUpload`` + a direct PUT.
   */
  async uploadDriveFile(input: {
    spaceId: string;
    name: string;
    parentId?: string | null;
    itemId?: string;
    file: Blob;
  }): Promise<BackendDriveItem> {
    const fd = new FormData();
    fd.set("space_id", input.spaceId);
    fd.set("name", input.name);
    if (input.parentId) fd.set("parent_id", input.parentId);
    if (input.itemId) fd.set("item_id", input.itemId);
    fd.set("file", input.file, input.name);
    const res = await fetch(`${getApiBase()}/api/v1/drive/uploads`, {
      method: "POST",
      credentials: "include",
      body: fd,
    });
    if (!res.ok) {
      throw new Error(`Upload failed: ${res.status} ${res.statusText}`);
    }
    return (await res.json()) as BackendDriveItem;
  },
  driveDownloadUrl(id: string): string {
    return `${getApiBase()}/api/v1/drive/${id}/content`;
  },
  async presignDriveUpload(input: {
    space_id: string;
    name: string;
    mime_type?: string;
    parent_id?: string | null;
  }): Promise<{
    upload_url: string | null;
    storage_key: string | null;
    expires_in_seconds: number;
  }> {
    return apiJson("/api/v1/drive/uploads/presign", {
      method: "POST",
      json: input,
    });
  },

  // ---------- mail ----------
  async listMail(spaceId: string): Promise<BackendMail[]> {
    const r = await apiJson<BackendPaginated<BackendMail>>(
      `/api/v1/mail?space_id=${spaceId}&limit=200`,
    );
    return r.items;
  },
  async draftMail(input: {
    id?: string;
    space_id: string;
    sender: string;
    recipient: string;
    subject: string;
    body?: string;
  }): Promise<BackendMail> {
    return apiJson<BackendMail>("/api/v1/mail/drafts", {
      method: "POST",
      json: input,
    });
  },
  async sendMail(input: {
    id?: string;
    space_id: string;
    sender: string;
    recipient: string;
    subject: string;
    body?: string;
  }): Promise<BackendMail> {
    return apiJson<BackendMail>("/api/v1/mail/send", {
      method: "POST",
      json: input,
    });
  },
  async updateMail(
    id: string,
    patch: {
      subject?: string;
      body?: string;
      recipient?: string;
      read?: boolean;
      starred?: boolean;
      folder?: "inbox" | "sent" | "drafts" | "trash";
    },
  ): Promise<BackendMail> {
    return apiJson<BackendMail>(`/api/v1/mail/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteMail(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/mail/${id}`, { method: "DELETE" });
  },

  // ---------- sheets ----------
  async listSheets(spaceId: string): Promise<BackendSheet[]> {
    return apiJson<BackendSheet[]>(
      `/api/v1/sheets?space_id=${spaceId}`,
    );
  },
  async createSheet(input: {
    id?: string;
    space_id: string;
    title: string;
    rows?: number;
    cols?: number;
  }): Promise<BackendSheet> {
    return apiJson<BackendSheet>("/api/v1/sheets", {
      method: "POST",
      json: input,
    });
  },
  async updateSheet(
    id: string,
    patch: {
      title?: string;
      rows?: number;
      cols?: number;
      cells?: Record<string, string>;
    },
  ): Promise<BackendSheet> {
    return apiJson<BackendSheet>(`/api/v1/sheets/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteSheet(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/sheets/${id}`, { method: "DELETE" });
  },

  // ---------- decks ----------
  async listDecks(spaceId: string): Promise<BackendDeck[]> {
    return apiJson<BackendDeck[]>(`/api/v1/decks?space_id=${spaceId}`);
  },
  async createDeck(input: {
    id?: string;
    space_id: string;
    title: string;
  }): Promise<BackendDeck> {
    return apiJson<BackendDeck>("/api/v1/decks", {
      method: "POST",
      json: input,
    });
  },
  async updateDeck(
    id: string,
    patch: { title?: string },
  ): Promise<BackendDeck> {
    return apiJson<BackendDeck>(`/api/v1/decks/${id}`, {
      method: "PATCH",
      json: patch,
    });
  },
  async deleteDeck(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/decks/${id}`, { method: "DELETE" });
  },
  async addSlide(
    deckId: string,
    slide: { id?: string; title?: string; body?: string; background?: string },
  ): Promise<BackendDeck> {
    return apiJson<BackendDeck>(`/api/v1/decks/${deckId}/slides`, {
      method: "POST",
      json: slide,
    });
  },
  async updateSlide(
    deckId: string,
    slideId: string,
    patch: { title?: string; body?: string; background?: string },
  ): Promise<BackendDeck> {
    return apiJson<BackendDeck>(
      `/api/v1/decks/${deckId}/slides/${slideId}`,
      { method: "PATCH", json: patch },
    );
  },
  async removeSlide(deckId: string, slideId: string): Promise<BackendDeck> {
    return apiJson<BackendDeck>(
      `/api/v1/decks/${deckId}/slides/${slideId}`,
      { method: "DELETE" },
    );
  },

  // ---------- search ----------
  async search(spaceId: string, q: string): Promise<SearchHit[]> {
    if (!q.trim()) return [];
    const res = await apiJson<{ hits: SearchHit[] }>(
      `/api/v1/search?space_id=${spaceId}&q=${encodeURIComponent(q)}&limit=50`,
    );
    return res.hits;
  },

  // ---------- chat ----------
  async chat(spaceId: string, message: string): Promise<BackendChatResponse> {
    return apiJson<BackendChatResponse>("/api/v1/chat", {
      method: "POST",
      json: { space_id: spaceId, message },
    });
  },

  // ---------- trash ----------
  async listTrash(spaceId: string): Promise<BackendTrashItem[]> {
    return apiJson<BackendTrashItem[]>(
      `/api/v1/trash?space_id=${spaceId}`,
    );
  },
  async restoreTrashItem(id: string): Promise<BackendTrashItem> {
    return apiJson<BackendTrashItem>(`/api/v1/trash/${id}/restore`, {
      method: "POST",
    });
  },
  async purgeTrashItem(id: string): Promise<void> {
    await apiJson<void>(`/api/v1/trash/${id}`, { method: "DELETE" });
  },
  async emptyTrash(spaceId: string): Promise<{ purged: number }> {
    return apiJson<{ purged: number }>(
      `/api/v1/trash?space_id=${spaceId}`,
      { method: "DELETE" },
    );
  },
};
