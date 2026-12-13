import { useState, useEffect, useCallback } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneLight } from "react-syntax-highlighter/dist/esm/styles/prism";
import * as api from "../api/client";
import type { Note } from "../types";

interface Props {
  threadId: string;
  subject: string;
  onClose: () => void;
}

function XIcon() {
  return <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m6 6 12 12M18 6 6 18" /></svg>;
}
function ArrowIcon() {
  return <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>;
}
function TrashIcon() {
  return <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" /></svg>;
}
function FileIcon() {
  return <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M6 2h8l4 4v16H6Z" /><path d="M14 2v5h5M9 13h6M9 17h6" /></svg>;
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
      position: "fixed", top: 0, right: 0, bottom: 0, width: 440,
      background: "#f4f3ed", borderLeft: "1px solid #dfdfd5",
      display: "flex", flexDirection: "column", zIndex: 100,
      boxShadow: "-8px 0 32px rgba(35,49,40,.1)",
    }}>
      {/* Header */}
      <div style={{ height: 64, flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 20px", borderBottom: "1px solid #dfdfd5", background: "#fffefa" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FileIcon />
          <span style={{ fontWeight: 700, fontSize: 15, color: "#2d3931" }}>Notes</span>
          {notes.length > 0 && <span style={{ borderRadius: 9999, background: "#e7e8e1", padding: "2px 8px", fontSize: 10, fontWeight: 600, color: "#657068" }}>{notes.length}</span>}
        </div>
        <button onClick={onClose} style={{ display: "grid", height: 32, width: 32, placeItems: "center", borderRadius: 8, border: "1px solid #dde0d7", background: "white", color: "#657068", cursor: "pointer" }}>
          <XIcon />
        </button>
      </div>

      {/* Filters */}
      <div style={{ padding: "12px 16px", borderBottom: "1px solid #dfdfd5", background: "#f8f8f4", flexShrink: 0 }}>
        <div style={{ display: "flex", gap: 8, marginBottom: 8 }}>
          <select
            value={filterSubject}
            onChange={(e) => setFilterSubject(e.target.value)}
            style={{ flex: 1, padding: "7px 10px", borderRadius: 8, border: "1px solid #dde0d7", background: "white", color: "#374239", fontSize: 12, cursor: "pointer" }}
          >
            <option value="">All subjects</option>
            <option value="dbms">DBMS</option>
            <option value="networking">Networking</option>
          </select>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)}
            style={{ flex: 1, padding: "7px 10px", borderRadius: 8, border: "1px solid #dde0d7", background: "white", color: "#374239", fontSize: 12 }} />
          <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)}
            style={{ flex: 1, padding: "7px 10px", borderRadius: 8, border: "1px solid #dde0d7", background: "white", color: "#374239", fontSize: 12 }} />
        </div>
      </div>

      {/* Content */}
      <div style={{ flex: 1, overflowY: "auto", padding: "14px 16px" }}>
        {loading && <p style={{ color: "#8b928d", fontSize: 13 }}>Loading…</p>}

        {!loading && notes.length === 0 && (
          <div style={{ textAlign: "center", marginTop: 48, color: "#8b928d", fontSize: 13 }}>
            <p style={{ fontWeight: 500, marginBottom: 6 }}>No notes yet.</p>
            <p>Ask the agent to save a response as a note.</p>
          </div>
        )}

        {/* Open note view */}
        {openNote && (
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 16 }}>
              <button onClick={() => setOpenNoteId(null)} style={{ display: "flex", alignItems: "center", gap: 4, height: 30, padding: "0 10px", borderRadius: 7, border: "1px solid #dde0d7", background: "white", color: "#657068", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
                ← Back
              </button>
              <span style={{ fontSize: 11, color: "#8b928d", flex: 1 }}>
                {new Date(openNote.created_at).toLocaleString()} · {openNote.subject}
              </span>
              <button onClick={() => handleDelete(openNote.id)} style={{ display: "flex", alignItems: "center", gap: 4, height: 30, padding: "0 10px", borderRadius: 7, border: "1px solid #f0c4c4", background: "#fdf4f4", color: "#c0392b", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
                <TrashIcon /> Delete
              </button>
            </div>
            <article className="note-paper" style={{ padding: "24px 28px" }}>
              <div style={{ borderBottom: "1px solid #e2e1d8", paddingBottom: 16, marginBottom: 20 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#78847c", marginBottom: 10 }}>
                  <FileIcon /> Session note
                </div>
                <h3 style={{ fontSize: 20, fontWeight: 400, letterSpacing: "-0.025em", color: "#29372e", fontFamily: "'DM Serif Display', serif" }}>{openNote.title}</h3>
                <p style={{ marginTop: 6, fontSize: 10, color: "#8d948f" }}>{openNote.subject} · {new Date(openNote.created_at).toLocaleDateString()}</p>
              </div>
              <div style={{ fontSize: 13, lineHeight: 1.75, color: "#465149" }}>
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    code({ className, children, ...props }: any) {
                      const match = /language-(\w+)/.exec(className || "");
                      return !match ? (
                        <code style={{ background: "#f0f1eb", padding: "2px 5px", borderRadius: 4, fontSize: 12, fontFamily: "monospace" }} {...props}>{children}</code>
                      ) : (
                        <SyntaxHighlighter style={oneLight} language={match[1]} PreTag="div" customStyle={{ borderRadius: 8, fontSize: 12, margin: "8px 0", border: "1px solid #e4e5dd" }}>
                          {String(children).replace(/\n$/, "")}
                        </SyntaxHighlighter>
                      );
                    },
                    table: ({ children }) => <table style={{ borderCollapse: "collapse", width: "100%", fontSize: 12, margin: "8px 0" }}>{children}</table>,
                    th: ({ children }) => <th style={{ border: "1px solid #dde0d7", padding: "6px 10px", background: "#f3f4ee", textAlign: "left", fontWeight: 600 }}>{children}</th>,
                    td: ({ children }) => <td style={{ border: "1px solid #dde0d7", padding: "6px 10px" }}>{children}</td>,
                    p: ({ children }) => <p style={{ margin: "4px 0" }}>{children}</p>,
                    ul: ({ children }) => <ul style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ul>,
                    ol: ({ children }) => <ol style={{ paddingLeft: 20, margin: "4px 0" }}>{children}</ol>,
                    img: ({ src, alt }) => <img src={src} alt={alt} style={{ maxWidth: "100%", borderRadius: 8, margin: "8px 0" }} />,
                  }}
                >
                  {openNote.content}
                </ReactMarkdown>
              </div>
            </article>
          </div>
        )}

        {/* Note list */}
        {!openNote && notes.map((note) => (
          <div
            key={note.id}
            onClick={() => setOpenNoteId(note.id)}
            style={{ background: "#fffefa", borderRadius: 12, border: "1px solid #dfdfd5", padding: "14px 16px", marginBottom: 10, cursor: "pointer", transition: "box-shadow 160ms ease, border-color 160ms ease" }}
            onMouseEnter={(e) => { (e.currentTarget as HTMLDivElement).style.boxShadow = "0 4px 16px rgba(35,49,40,.08)"; (e.currentTarget as HTMLDivElement).style.borderColor = "#c8ccc3"; }}
            onMouseLeave={(e) => { (e.currentTarget as HTMLDivElement).style.boxShadow = "none"; (e.currentTarget as HTMLDivElement).style.borderColor = "#dfdfd5"; }}
          >
            <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: 8 }}>
              <div style={{ minWidth: 0, flex: 1 }}>
                <p style={{ margin: 0, fontWeight: 600, fontSize: 13, color: "#2d3931", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{note.title}</p>
                <p style={{ margin: "3px 0 0", fontSize: 10, color: "#8b928d" }}>{note.subject} · {new Date(note.created_at).toLocaleDateString()}</p>
              </div>
              <div style={{ display: "flex", gap: 4, flexShrink: 0 }}>
                <button onClick={(e) => { e.stopPropagation(); setOpenNoteId(note.id); }} style={{ display: "grid", height: 28, width: 28, placeItems: "center", borderRadius: 7, border: "1px solid #dde0d7", background: "white", color: "#657068", cursor: "pointer" }}>
                  <ArrowIcon />
                </button>
                <button onClick={(e) => { e.stopPropagation(); handleDelete(note.id); }} style={{ display: "grid", height: 28, width: 28, placeItems: "center", borderRadius: 7, border: "1px solid #dde0d7", background: "white", color: "#c0392b", cursor: "pointer" }}>
                  <XIcon />
                </button>
              </div>
            </div>
            <p style={{ margin: "10px 0 0", fontSize: 12, color: "#8b928d", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
              {note.content.replace(/[#*`]/g, "").slice(0, 120)}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
