import { useState, useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import * as api from "../api/client";
import type { Note } from "../types";

interface Props {
  threadId: string;
  subject: string;
  onClose: () => void;
}

export default function NotesSidebar({ threadId, subject, onClose }: Props) {
  const [notes, setNotes] = useState<Note[]>([]);
  const [openNoteId, setOpenNoteId] = useState<string | null>(null);
  const [filterSubject, setFilterSubject] = useState<string>(subject);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [loading, setLoading] = useState(false);

  const fetchNotes = useCallback(async () => {
    setLoading(true);
    try {
      const data = await api.getNotes({
        thread_id: filterSubject === subject ? threadId : undefined,
        subject: filterSubject || undefined,
        from_date: fromDate || undefined,
        to_date: toDate || undefined,
      });
      setNotes(data);
    } finally {
      setLoading(false);
    }
  }, [threadId, subject, filterSubject, fromDate, toDate]);

  useEffect(() => { fetchNotes(); }, [fetchNotes]);

  async function handleDelete(noteId: string) {
    await api.deleteNote(noteId);
    setNotes((prev) => prev.filter((n) => n.id !== noteId));
    if (openNoteId === noteId) setOpenNoteId(null);
  }

  const openNote = notes.find((n) => n.id === openNoteId);

  return (
    <div style={{
      position: "fixed", top: 0, right: 0, bottom: 0, width: 420,
      background: "#0f172a", borderLeft: "1px solid #1e293b",
      display: "flex", flexDirection: "column", zIndex: 100,
      boxShadow: "-4px 0 24px rgba(0,0,0,0.4)",
    }}>
      {/* Header */}
      <div style={{
        padding: "14px 16px", borderBottom: "1px solid #1e293b",
        display: "flex", alignItems: "center", justifyContent: "space-between", flexShrink: 0,
      }}>
        <span style={{ fontWeight: 700, fontSize: 15, color: "#e2e8f0" }}>📝 Notes</span>
        <button onClick={onClose} style={btnStyle}>✕</button>
      </div>

      {/* Filters */}
      <div style={{ padding: "10px 16px", borderBottom: "1px solid #1e293b", flexShrink: 0 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
          <select
            value={filterSubject}
            onChange={(e) => setFilterSubject(e.target.value)}
            style={inputStyle}
          >
            <option value="">All subjects</option>
            <option value="dbms">DBMS</option>
            <option value="networking">Networking</option>
          </select>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <input
            type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)}
            style={{ ...inputStyle, flex: 1 }} placeholder="From"
          />
          <input
            type="date" value={toDate} onChange={(e) => setToDate(e.target.value)}
            style={{ ...inputStyle, flex: 1 }} placeholder="To"
          />
        </div>
      </div>

      {/* Note list or open note */}
      <div style={{ flex: 1, overflowY: "auto", padding: "12px 16px" }}>
        {loading && <p style={{ color: "#475569", fontSize: 13 }}>Loading…</p>}

        {!loading && notes.length === 0 && (
          <p style={{ color: "#475569", fontSize: 13, textAlign: "center", marginTop: 40 }}>
            No notes yet. Ask the agent to save a response as a note.
          </p>
        )}

        {/* Expanded note view */}
        {openNote && (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12 }}>
              <button
                onClick={() => setOpenNoteId(null)}
                style={{ ...btnStyle, fontSize: 12 }}
              >
                ← Back
              </button>
              <span style={{ fontSize: 12, color: "#64748b" }}>
                {new Date(openNote.created_at).toLocaleString()} · {openNote.subject}
              </span>
              <button
                onClick={() => handleDelete(openNote.id)}
                style={{ ...btnStyle, marginLeft: "auto", color: "#ef4444" }}
              >
                🗑 Delete
              </button>
            </div>
            <h3 style={{ margin: "0 0 12px", fontSize: 15, color: "#e2e8f0" }}>{openNote.title}</h3>
            <div style={{
              background: "#1e293b", borderRadius: 10, padding: "14px 16px",
              border: "1px solid #334155", color: "#cbd5e1", fontSize: 13, lineHeight: 1.7,
            }}>
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  code({ className, children, ...props }: any) {
                    const match = /language-(\w+)/.exec(className || "");
                    return !match ? (
                      <code style={{ background: "#0f172a", padding: "2px 6px", borderRadius: 4, fontSize: 12, fontFamily: "monospace" }} {...props}>
                        {children}
                      </code>
                    ) : (
                      <SyntaxHighlighter style={oneDark} language={match[1]} PreTag="div"
                        customStyle={{ borderRadius: 8, fontSize: 12, margin: "8px 0" }}>
                        {String(children).replace(/\n$/, "")}
                      </SyntaxHighlighter>
                    );
                  },
                  table: ({ children }) => (
                    <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 12, margin: "8px 0" }}>{children}</table>
                  ),
                  th: ({ children }) => (
                    <th style={{ border: "1px solid #334155", padding: "6px 10px", background: "#0f172a", color: "#94a3b8", textAlign: "left" }}>{children}</th>
                  ),
                  td: ({ children }) => (
                    <td style={{ border: "1px solid #334155", padding: "6px 10px" }}>{children}</td>
                  ),
                  p: ({ children }) => <p style={{ margin: "4px 0" }}>{children}</p>,
                  ul: ({ children }) => <ul style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ul>,
                  ol: ({ children }) => <ol style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ol>,
                  img: ({ src, alt }) => (
                    <img src={src} alt={alt} style={{ maxWidth: "100%", borderRadius: 6, margin: "8px 0" }} />
                  ),
                }}
              >
                {openNote.content}
              </ReactMarkdown>
            </div>
          </div>
        )}

        {/* Note list */}
        {!openNote && notes.map((note) => (
          <div
            key={note.id}
            style={{
              background: "#1e293b", borderRadius: 10, padding: "12px 14px",
              border: "1px solid #334155", marginBottom: 10, cursor: "pointer",
            }}
            onClick={() => setOpenNoteId(note.id)}
          >
            <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 8 }}>
              <div style={{ minWidth: 0 }}>
                <p style={{ margin: 0, fontWeight: 600, fontSize: 13, color: "#e2e8f0", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                  {note.title}
                </p>
                <p style={{ margin: "3px 0 0", fontSize: 11, color: "#475569" }}>
                  {note.subject} · {new Date(note.created_at).toLocaleDateString()}
                </p>
              </div>
              <button
                onClick={(e) => { e.stopPropagation(); handleDelete(note.id); }}
                style={{ ...btnStyle, color: "#ef4444", flexShrink: 0 }}
              >
                ✕
              </button>
            </div>
            <p style={{
              margin: "8px 0 0", fontSize: 12, color: "#64748b",
              display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}>
              {note.content.replace(/[#*`]/g, "").slice(0, 120)}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

const btnStyle: React.CSSProperties = {
  padding: "4px 10px", borderRadius: 6, border: "1px solid #334155",
  background: "transparent", color: "#64748b", fontSize: 13, cursor: "pointer",
};

const inputStyle: React.CSSProperties = {
  padding: "6px 10px", borderRadius: 8, border: "1px solid #334155",
  background: "#1e293b", color: "#94a3b8", fontSize: 12, width: "100%",
};
