"use client";

/**
 * Anytype-style Objects page — v1.
 *
 * Users can:
 *   - Define "types" (custom classes) with a fixed list of fields.
 *   - Create records under a type and edit them in a table.
 *
 * Deliberately minimal. No query language, no multiple views (board/
 * calendar/gallery). The data model on the backend supports all of that
 * without migration; the UI can grow into it.
 */

import { useCallback, useEffect, useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import { apiJson } from "@/lib/api";

type FieldKind =
  | "text"
  | "number"
  | "date"
  | "select"
  | "checkbox"
  | "relation";

type FieldDef = {
  name: string;
  kind: FieldKind;
  label?: string;
  options?: string[];
  required?: boolean;
};

type ObjectType = {
  id: string;
  space_id: string;
  name: string;
  emoji: string;
  fields: FieldDef[];
  created_at: string;
  updated_at: string;
};

type ObjectRecord = {
  id: string;
  space_id: string;
  type_id: string;
  title: string;
  properties: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export default function ObjectsPage() {
  const app = getApp("objects");
  const { activeSpace } = useStore();
  const spaceId = activeSpace.id;

  const [types, setTypes] = useState<ObjectType[]>([]);
  const [selectedTypeId, setSelectedTypeId] = useState<string | null>(null);
  const [records, setRecords] = useState<ObjectRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const selectedType = useMemo(
    () => types.find((t) => t.id === selectedTypeId) ?? null,
    [types, selectedTypeId],
  );

  const loadTypes = useCallback(async () => {
    if (!spaceId) return;
    const data = await apiJson<ObjectType[]>(
      `/api/v1/objects/types?space_id=${spaceId}`,
    );
    setTypes(data);
    if (data.length > 0 && !selectedTypeId) {
      setSelectedTypeId(data[0].id);
    }
  }, [spaceId, selectedTypeId]);

  const loadRecords = useCallback(async () => {
    if (!selectedTypeId) return;
    setLoading(true);
    try {
      const data = await apiJson<ObjectRecord[]>(
        `/api/v1/objects/types/${selectedTypeId}/records`,
      );
      setRecords(data);
    } finally {
      setLoading(false);
    }
  }, [selectedTypeId]);

  useEffect(() => {
    void loadTypes();
  }, [loadTypes]);

  useEffect(() => {
    void loadRecords();
  }, [loadRecords]);

  async function createType() {
    const name = prompt("Type name, e.g. Book, Movie, Contact", "Book");
    if (!name) return;
    const emoji = prompt("Emoji", "📚") ?? "🧩";
    const fields: FieldDef[] = [
      { name: "author", kind: "text", label: "Author" },
      { name: "rating", kind: "number", label: "Rating" },
      { name: "read", kind: "checkbox", label: "Read" },
    ];
    const created = await apiJson<ObjectType>("/api/v1/objects/types", {
      method: "POST",
      json: { space_id: spaceId, name, emoji, fields },
    });
    setTypes((prev) => [...prev, created]);
    setSelectedTypeId(created.id);
  }

  async function addRecord() {
    if (!selectedType) return;
    const title = prompt(`New ${selectedType.name}`, "") || "Untitled";
    const created = await apiJson<ObjectRecord>(
      `/api/v1/objects/types/${selectedType.id}/records`,
      { method: "POST", json: { title, properties: {} } },
    );
    setRecords((prev) => [created, ...prev]);
  }

  async function updateCell(
    record: ObjectRecord,
    fieldName: string,
    value: unknown,
  ) {
    const nextProps = { ...record.properties, [fieldName]: value };
    const updated = await apiJson<ObjectRecord>(
      `/api/v1/objects/records/${record.id}`,
      { method: "PATCH", json: { properties: nextProps } },
    );
    setRecords((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
  }

  async function updateTitle(record: ObjectRecord, title: string) {
    const updated = await apiJson<ObjectRecord>(
      `/api/v1/objects/records/${record.id}`,
      { method: "PATCH", json: { title } },
    );
    setRecords((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
  }

  async function deleteRecord(record: ObjectRecord) {
    await apiJson<void>(`/api/v1/objects/records/${record.id}`, {
      method: "DELETE",
    });
    setRecords((prev) => prev.filter((r) => r.id !== record.id));
  }

  return (
    <>
      <AppHeader
        title="Objects"
        icon={app?.icon}
        color={app?.color}
        actions={
          <>
            <button className="btn" type="button" onClick={createType}>
              + Type
            </button>
            <button
              className="btn primary"
              type="button"
              onClick={addRecord}
              disabled={!selectedType}
            >
              + {selectedType ? selectedType.name : "Record"}
            </button>
          </>
        }
      />
      <main style={{ maxWidth: 1200, margin: "0 auto", padding: "1.5rem" }}>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
          {types.length === 0 ? (
            <p style={{ color: "var(--text-muted)" }}>
              No types yet. Click <strong>+ Type</strong> to define one — Anytype-style
              objects live here.
            </p>
          ) : (
            types.map((t) => (
              <button
                key={t.id}
                type="button"
                className={`btn ${t.id === selectedTypeId ? "primary" : "ghost"}`}
                onClick={() => setSelectedTypeId(t.id)}
              >
                <span style={{ marginRight: 6 }}>{t.emoji}</span>
                {t.name}
              </button>
            ))
          )}
        </div>

        {selectedType && (
          <div style={{ overflow: "auto", border: "1px solid var(--border)", borderRadius: 8 }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "var(--bg-subtle)" }}>
                  <th style={cellStyle}>Title</th>
                  {selectedType.fields.map((f) => (
                    <th key={f.name} style={cellStyle}>
                      {f.label || f.name}
                    </th>
                  ))}
                  <th style={cellStyle}></th>
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr>
                    <td style={cellStyle} colSpan={selectedType.fields.length + 2}>
                      Loading…
                    </td>
                  </tr>
                ) : records.length === 0 ? (
                  <tr>
                    <td style={cellStyle} colSpan={selectedType.fields.length + 2}>
                      No records yet.
                    </td>
                  </tr>
                ) : (
                  records.map((r) => (
                    <tr key={r.id}>
                      <td style={cellStyle}>
                        <input
                          type="text"
                          defaultValue={r.title}
                          onBlur={(e) => {
                            if (e.target.value !== r.title) {
                              void updateTitle(r, e.target.value);
                            }
                          }}
                          style={inputStyle}
                        />
                      </td>
                      {selectedType.fields.map((f) => (
                        <td key={f.name} style={cellStyle}>
                          {renderCell(f, r.properties[f.name], (v) =>
                            updateCell(r, f.name, v),
                          )}
                        </td>
                      ))}
                      <td style={cellStyle}>
                        <button
                          type="button"
                          className="btn ghost"
                          onClick={() => void deleteRecord(r)}
                        >
                          Delete
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </>
  );
}

const cellStyle: React.CSSProperties = {
  borderBottom: "1px solid var(--border)",
  padding: "8px 12px",
  textAlign: "left",
  verticalAlign: "middle",
};

const inputStyle: React.CSSProperties = {
  width: "100%",
  border: "none",
  background: "transparent",
  font: "inherit",
  color: "inherit",
  outline: "none",
};

function renderCell(
  field: FieldDef,
  value: unknown,
  onChange: (v: unknown) => Promise<void>,
) {
  if (field.kind === "checkbox") {
    return (
      <input
        type="checkbox"
        checked={!!value}
        onChange={(e) => void onChange(e.target.checked)}
      />
    );
  }
  if (field.kind === "number") {
    return (
      <input
        type="number"
        defaultValue={typeof value === "number" ? value : ""}
        style={inputStyle}
        onBlur={(e) => {
          const v = e.target.value === "" ? null : Number(e.target.value);
          if (v !== value) void onChange(v);
        }}
      />
    );
  }
  if (field.kind === "select") {
    return (
      <select
        defaultValue={typeof value === "string" ? value : ""}
        onChange={(e) => void onChange(e.target.value)}
        style={inputStyle}
      >
        <option value="">—</option>
        {(field.options ?? []).map((o) => (
          <option key={o} value={o}>
            {o}
          </option>
        ))}
      </select>
    );
  }
  if (field.kind === "date") {
    return (
      <input
        type="date"
        defaultValue={typeof value === "string" ? value.slice(0, 10) : ""}
        style={inputStyle}
        onBlur={(e) => {
          if (e.target.value !== value) void onChange(e.target.value);
        }}
      />
    );
  }
  return (
    <input
      type="text"
      defaultValue={typeof value === "string" ? value : value != null ? String(value) : ""}
      style={inputStyle}
      onBlur={(e) => {
        if (e.target.value !== value) void onChange(e.target.value);
      }}
    />
  );
}
