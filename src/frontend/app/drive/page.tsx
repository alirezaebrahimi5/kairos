"use client";

import { useMemo, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import type { DriveItem } from "@/lib/types";
import { backend, toDriveItem } from "@/lib/backend";
import {
  CloseIcon,
  FileIcon,
  FolderIcon,
  PlusIcon,
  TrashIcon,
  UploadIcon,
} from "@/components/Icons";

function formatBytes(n?: number): string {
  if (!n && n !== 0) return "";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export default function DrivePage() {
  const app = getApp("drive")!;
  const { spaceData, activeSpace, upsertDrive, deleteDrive } = useStore();
  const [currentFolder, setCurrentFolder] = useState<string | null>(null);
  const [preview, setPreview] = useState<DriveItem | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);

  const items = useMemo(
    () =>
      spaceData.drive
        .filter((i) => i.parentId === currentFolder)
        .sort((a, b) => {
          if (a.kind !== b.kind) return a.kind === "folder" ? -1 : 1;
          return a.name.localeCompare(b.name);
        }),
    [spaceData.drive, currentFolder]
  );

  const crumbs = useMemo(() => {
    const chain: DriveItem[] = [];
    let cur = currentFolder;
    while (cur) {
      const item = spaceData.drive.find((i) => i.id === cur);
      if (!item) break;
      chain.unshift(item);
      cur = item.parentId;
    }
    return chain;
  }, [spaceData.drive, currentFolder]);

  function createFolder() {
    const name = prompt("Folder name", "New folder");
    if (!name) return;
    upsertDrive({ name, kind: "folder", parentId: currentFolder });
  }

  function createTextFile() {
    const name = prompt("File name", "new-file.txt");
    if (!name) return;
    upsertDrive({
      name,
      kind: "file",
      parentId: currentFolder,
      mime: "text/plain",
      size: 0,
      content: "",
    });
  }

  async function handleUpload(ev: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(ev.target.files ?? []);
    setUploading(true);
    try {
      for (const f of files) {
        const isText =
          f.type.startsWith("text/") ||
          /\.(md|txt|json|csv|yaml|yml)$/i.test(f.name);
        if (isText) {
          const content = await f.text();
          upsertDrive({
            name: f.name,
            kind: "file",
            parentId: currentFolder,
            mime: f.type || "text/plain",
            size: f.size,
            content,
          });
          continue;
        }
        // Binary path: persist bytes through the ObjectStore. The API
        // returns a DriveItem row we splice into the local store so the
        // grid updates without a full rehydrate.
        try {
          const created = await backend.uploadDriveFile({
            spaceId: activeSpace.id,
            name: f.name,
            parentId: currentFolder,
            file: f,
          });
          const mapped = toDriveItem(created);
          upsertDrive({
            id: mapped.id,
            name: mapped.name,
            kind: "file",
            parentId: mapped.parentId,
            mime: mapped.mime,
            size: mapped.size,
            storageBacked: mapped.storageBacked,
            checksumSha256: mapped.checksumSha256,
          });
        } catch (err) {
          console.error("drive.upload.failed", err);
          alert(`Upload failed for ${f.name}`);
        }
      }
    } finally {
      setUploading(false);
      ev.target.value = "";
    }
  }

  return (
    <>
      <AppHeader
        title="Drive"
        icon={app.icon}
        color={app.color}
        actions={
          <>
            <input
              ref={fileInput}
              type="file"
              multiple
              hidden
              onChange={handleUpload}
            />
            <button
              className="btn"
              type="button"
              onClick={() => fileInput.current?.click()}
              disabled={uploading}
            >
              <UploadIcon width={16} height={16} />{" "}
              {uploading ? "Uploading…" : "Upload"}
            </button>
            <button className="btn" type="button" onClick={createTextFile}>
              <PlusIcon width={16} height={16} /> File
            </button>
            <button
              className="btn primary"
              type="button"
              onClick={createFolder}
            >
              <PlusIcon width={16} height={16} /> Folder
            </button>
          </>
        }
      />
      <main style={{ maxWidth: 1100, margin: "0 auto", padding: "1.5rem" }}>
        <nav
          aria-label="Breadcrumb"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 6,
            flexWrap: "wrap",
            marginBottom: "1rem",
            fontSize: 14,
          }}
        >
          <button
            type="button"
            className="btn ghost"
            onClick={() => setCurrentFolder(null)}
            style={{ padding: "4px 8px" }}
          >
            My Drive
          </button>
          {crumbs.map((c) => (
            <span key={c.id} className="row" style={{ gap: 6 }}>
              <span style={{ color: "var(--text-muted)" }}>/</span>
              <button
                type="button"
                className="btn ghost"
                onClick={() => setCurrentFolder(c.id)}
                style={{ padding: "4px 8px" }}
              >
                {c.name}
              </button>
            </span>
          ))}
        </nav>

        {items.length === 0 ? (
          <div className="empty-state">
            This folder is empty. Upload files or create a new folder.
          </div>
        ) : (
          <ul
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))",
              gap: 12,
              listStyle: "none",
              padding: 0,
              margin: 0,
            }}
          >
            {items.map((i) => (
              <li key={i.id}>
                <div
                  className="card"
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                    cursor: "pointer",
                    position: "relative",
                  }}
                  onClick={() => {
                    if (i.kind === "folder") setCurrentFolder(i.id);
                    else setPreview(i);
                  }}
                >
                  <div
                    style={{
                      width: 44,
                      height: 44,
                      borderRadius: 10,
                      background:
                        i.kind === "folder"
                          ? "rgba(26, 115, 232, 0.12)"
                          : "var(--bg-elev-2)",
                      color: i.kind === "folder" ? "#1a73e8" : "var(--text)",
                      display: "grid",
                      placeItems: "center",
                    }}
                  >
                    {i.kind === "folder" ? (
                      <FolderIcon width={22} height={22} />
                    ) : (
                      <FileIcon width={22} height={22} />
                    )}
                  </div>
                  <div
                    style={{
                      fontWeight: 500,
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                    }}
                  >
                    {i.name}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    {i.kind === "folder"
                      ? "Folder"
                      : `${i.mime ?? "file"} · ${formatBytes(i.size)}`}
                  </div>
                  <button
                    className="btn icon"
                    aria-label="Delete"
                    onClick={(e) => {
                      e.stopPropagation();
                      if (
                        confirm(
                          i.kind === "folder"
                            ? `Delete folder "${i.name}" and everything inside?`
                            : `Delete "${i.name}"?`
                        )
                      ) {
                        deleteDrive(i.id);
                      }
                    }}
                    style={{ position: "absolute", top: 8, right: 8 }}
                  >
                    <TrashIcon width={16} height={16} />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </main>

      {preview ? (
        <FilePreview
          item={preview}
          onClose={() => setPreview(null)}
          onSave={(content) => {
            upsertDrive({
              id: preview.id,
              content,
              size: content.length,
            });
            setPreview(null);
          }}
          onDelete={() => {
            deleteDrive(preview.id);
            setPreview(null);
          }}
        />
      ) : null}
    </>
  );
}

function FilePreview({
  item,
  onClose,
  onSave,
  onDelete,
}: {
  item: DriveItem;
  onClose: () => void;
  onSave: (content: string) => void;
  onDelete: () => void;
}) {
  const [content, setContent] = useState(item.content ?? "");
  const canEdit = typeof item.content === "string" || item.mime?.startsWith("text/");

  return (
    <div
      role="dialog"
      aria-modal="true"
      style={{
        position: "fixed",
        inset: 0,
        background: "var(--scrim)",
        display: "grid",
        placeItems: "center",
        zIndex: 100,
        padding: 20,
      }}
      onClick={onClose}
    >
      <div
        className="card"
        style={{
          width: "min(720px, 96vw)",
          maxHeight: "90vh",
          display: "flex",
          flexDirection: "column",
          boxShadow: "var(--shadow-lg)",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="spread">
          <div>
            <h3 style={{ margin: 0 }}>{item.name}</h3>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              {item.mime ?? "file"} · {formatBytes(item.size)}
            </div>
          </div>
          <button className="btn icon" onClick={onClose}>
            <CloseIcon />
          </button>
        </div>
        <hr />
        {canEdit ? (
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            style={{
              width: "100%",
              minHeight: 260,
              resize: "vertical",
              fontFamily: "var(--font-mono)",
            }}
          />
        ) : (
          <div className="muted" style={{ padding: "1rem 0" }}>
            Preview not available for this file type. Content is stored
            safely in your browser.
          </div>
        )}
        <div className="spread" style={{ marginTop: 12 }}>
          <button className="btn danger" type="button" onClick={onDelete}>
            <TrashIcon width={16} height={16} /> Delete
          </button>
          <div className="row">
            <button className="btn ghost" type="button" onClick={onClose}>
              Close
            </button>
            {canEdit ? (
              <button
                className="btn primary"
                type="button"
                onClick={() => onSave(content)}
              >
                Save
              </button>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
