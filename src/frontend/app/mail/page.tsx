"use client";

import { useMemo, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { getApp } from "@/lib/apps";
import { useStore } from "@/lib/store";
import type { Mail } from "@/lib/types";
import {
  CloseIcon,
  PlusIcon,
  SearchIcon,
  StarIcon,
  TrashIcon,
} from "@/components/Icons";

type Folder = Mail["folder"] | "starred";

const FOLDERS: { id: Folder; label: string }[] = [
  { id: "inbox", label: "Inbox" },
  { id: "starred", label: "Starred" },
  { id: "sent", label: "Sent" },
  { id: "drafts", label: "Drafts" },
  { id: "trash", label: "Trash" },
];

export default function MailPage() {
  const app = getApp("mail")!;
  const { spaceData, upsertMail, deleteMail } = useStore();
  const [folder, setFolder] = useState<Folder>("inbox");
  const [q, setQ] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);
  const [compose, setCompose] = useState<null | Partial<Mail>>(null);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return spaceData.mail
      .filter((m) => {
        if (folder === "starred") return m.starred && m.folder !== "trash";
        return m.folder === folder;
      })
      .filter(
        (m) =>
          !needle ||
          m.subject.toLowerCase().includes(needle) ||
          m.from.toLowerCase().includes(needle) ||
          m.body.toLowerCase().includes(needle)
      )
      .sort((a, b) => b.date - a.date);
  }, [spaceData.mail, folder, q]);

  const openMail = filtered.find((m) => m.id === openId) ?? null;

  return (
    <>
      <AppHeader
        title="Mail"
        icon={app.icon}
        color={app.color}
        actions={
          <button
            className="btn primary"
            type="button"
            onClick={() =>
              setCompose({
                to: "",
                subject: "",
                body: "",
                folder: "drafts",
              })
            }
          >
            <PlusIcon width={16} height={16} /> Compose
          </button>
        }
      />
      <main
        data-split="true"
        style={{
          display: "grid",
          gridTemplateColumns: "200px 340px 1fr",
          height: "calc(100vh - 53px - 65px)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <aside
          style={{
            borderRight: "1px solid var(--border)",
            padding: "0.75rem",
            background: "var(--surface)",
          }}
        >
          {FOLDERS.map((f) => {
            const count =
              f.id === "starred"
                ? spaceData.mail.filter(
                    (m) => m.starred && m.folder !== "trash"
                  ).length
                : spaceData.mail.filter((m) => m.folder === f.id).length;
            const active = folder === f.id;
            return (
              <button
                key={f.id}
                type="button"
                onClick={() => {
                  setFolder(f.id);
                  setOpenId(null);
                }}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  width: "100%",
                  padding: "8px 10px",
                  border: "none",
                  background: active ? "var(--accent-weak)" : "transparent",
                  color: active ? "var(--accent)" : "var(--text)",
                  borderRadius: 999,
                  marginBottom: 4,
                  fontWeight: active ? 600 : 400,
                  cursor: "pointer",
                }}
              >
                <span>{f.label}</span>
                <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  {count}
                </span>
              </button>
            );
          })}
        </aside>

        <section
          style={{
            borderRight: "1px solid var(--border)",
            overflow: "auto",
          }}
        >
          <div
            style={{
              position: "sticky",
              top: 0,
              padding: "0.75rem",
              background: "var(--surface)",
              borderBottom: "1px solid var(--border)",
              zIndex: 1,
            }}
          >
            <div style={{ position: "relative" }}>
              <SearchIcon
                style={{
                  position: "absolute",
                  top: "50%",
                  left: 10,
                  transform: "translateY(-50%)",
                  color: "var(--text-muted)",
                }}
              />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search mail…"
                style={{ width: "100%", paddingLeft: 36 }}
              />
            </div>
          </div>
          {filtered.length === 0 ? (
            <div className="empty-state">No messages.</div>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
              {filtered.map((m) => (
                <li key={m.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setOpenId(m.id);
                      if (!m.read) upsertMail({ id: m.id, read: true });
                    }}
                    style={{
                      width: "100%",
                      textAlign: "left",
                      display: "flex",
                      gap: 10,
                      padding: "0.75rem 1rem",
                      background:
                        openId === m.id
                          ? "var(--accent-weak)"
                          : "transparent",
                      border: "none",
                      borderBottom: "1px solid var(--border)",
                      cursor: "pointer",
                    }}
                  >
                    <button
                      className="btn icon"
                      aria-label={m.starred ? "Unstar" : "Star"}
                      onClick={(e) => {
                        e.stopPropagation();
                        upsertMail({ id: m.id, starred: !m.starred });
                      }}
                      style={{
                        width: 28,
                        height: 28,
                        color: m.starred ? "var(--warning)" : "var(--text-muted)",
                      }}
                    >
                      <StarIcon filled={m.starred} width={16} height={16} />
                    </button>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          gap: 8,
                        }}
                      >
                        <strong
                          style={{
                            fontWeight: m.read ? 500 : 700,
                            whiteSpace: "nowrap",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                          }}
                        >
                          {m.folder === "sent" ? `To: ${m.to}` : m.from}
                        </strong>
                        <span
                          style={{ fontSize: 11, color: "var(--text-muted)" }}
                        >
                          {new Date(m.date).toLocaleDateString()}
                        </span>
                      </div>
                      <div
                        style={{
                          fontWeight: m.read ? 400 : 600,
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {m.subject || "(no subject)"}
                      </div>
                      <div
                        style={{
                          fontSize: 12,
                          color: "var(--text-muted)",
                          whiteSpace: "nowrap",
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                        }}
                      >
                        {m.body.slice(0, 120)}
                      </div>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section style={{ padding: "1.5rem", overflow: "auto" }}>
          {openMail ? (
            <article>
              <div className="spread">
                <h2 style={{ margin: 0 }}>
                  {openMail.subject || "(no subject)"}
                </h2>
                <div className="row">
                  <button
                    className="btn icon"
                    aria-label="Star"
                    onClick={() =>
                      upsertMail({
                        id: openMail.id,
                        starred: !openMail.starred,
                      })
                    }
                    style={{
                      color: openMail.starred
                        ? "var(--warning)"
                        : "var(--text-muted)",
                    }}
                  >
                    <StarIcon filled={openMail.starred} />
                  </button>
                  <button
                    className="btn"
                    type="button"
                    onClick={() =>
                      setCompose({
                        to: openMail.from,
                        subject: openMail.subject.startsWith("Re:")
                          ? openMail.subject
                          : `Re: ${openMail.subject}`,
                        body: `\n\n— Original —\n${openMail.body}`,
                        folder: "drafts",
                      })
                    }
                  >
                    Reply
                  </button>
                  <button
                    className="btn danger"
                    type="button"
                    onClick={() => {
                      if (openMail.folder === "trash") {
                        deleteMail(openMail.id);
                      } else {
                        upsertMail({ id: openMail.id, folder: "trash" });
                      }
                      setOpenId(null);
                    }}
                  >
                    <TrashIcon width={16} height={16} />
                    {openMail.folder === "trash" ? "Delete forever" : "Trash"}
                  </button>
                </div>
              </div>
              <div
                style={{
                  margin: "0.5rem 0 1rem",
                  fontSize: 13,
                  color: "var(--text-muted)",
                }}
              >
                From <strong>{openMail.from}</strong> · To{" "}
                <strong>{openMail.to}</strong> ·{" "}
                {new Date(openMail.date).toLocaleString()}
              </div>
              <pre
                style={{
                  whiteSpace: "pre-wrap",
                  fontFamily: "inherit",
                  background: "transparent",
                  border: "none",
                  padding: 0,
                  fontSize: "1rem",
                  lineHeight: 1.6,
                }}
              >
                {openMail.body}
              </pre>
            </article>
          ) : (
            <div className="empty-state">
              Select a message to read it here.
            </div>
          )}
        </section>
      </main>

      {compose ? (
        <ComposeDialog
          initial={compose}
          onClose={() => setCompose(null)}
          onSend={(payload) => {
            upsertMail({
              ...payload,
              folder: "sent",
              date: Date.now(),
              read: true,
              from: payload.from || "you@kairos.app",
            });
            setCompose(null);
          }}
          onDraft={(payload) => {
            upsertMail({
              ...payload,
              folder: "drafts",
              date: Date.now(),
              read: true,
              from: payload.from || "you@kairos.app",
            });
            setCompose(null);
          }}
        />
      ) : null}
    </>
  );
}

function ComposeDialog({
  initial,
  onClose,
  onSend,
  onDraft,
}: {
  initial: Partial<Mail>;
  onClose: () => void;
  onSend: (payload: Partial<Mail>) => void;
  onDraft: (payload: Partial<Mail>) => void;
}) {
  const [to, setTo] = useState(initial.to ?? "");
  const [subject, setSubject] = useState(initial.subject ?? "");
  const [body, setBody] = useState(initial.body ?? "");

  return (
    <div
      style={{
        position: "fixed",
        right: 20,
        bottom: 20,
        width: "min(520px, 92vw)",
        zIndex: 100,
      }}
    >
      <div
        className="card"
        style={{ boxShadow: "var(--shadow-lg)", padding: 0 }}
      >
        <div
          className="spread"
          style={{
            padding: "10px 14px",
            background: "var(--bg-elev-2)",
            borderTopLeftRadius: "var(--radius-lg)",
            borderTopRightRadius: "var(--radius-lg)",
            borderBottom: "1px solid var(--border)",
          }}
        >
          <strong>New message</strong>
          <button className="btn icon" onClick={onClose}>
            <CloseIcon width={16} height={16} />
          </button>
        </div>
        <div className="stack" style={{ padding: 14, gap: 8 }}>
          <input
            placeholder="To"
            value={to}
            onChange={(e) => setTo(e.target.value)}
          />
          <input
            placeholder="Subject"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
          />
          <textarea
            rows={10}
            placeholder="Write your message…"
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
          <div className="spread">
            <button
              className="btn ghost"
              type="button"
              onClick={() => onDraft({ to, subject, body })}
            >
              Save as draft
            </button>
            <button
              className="btn primary"
              type="button"
              disabled={!to.trim()}
              onClick={() => onSend({ to, subject, body })}
            >
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
