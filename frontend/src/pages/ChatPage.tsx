import { useState, useEffect, useRef } from "react";
import { useLocalStorage } from "../hooks/useLocalStorage";
import { useNavigate } from "react-router-dom";
import { v4 as uuidv4 } from "uuid";
import ChatMessage from "../components/ChatMessage";
import WorkbookPanel from "../components/WorkbookPanel";
import SqlApprovalBanner from "../components/SqlApprovalBanner";
import NotesSidebar from "../components/NotesSidebar";
import XpBar from "../components/XpBar";
import BadgeToast from "../components/BadgeToast";
import EngagementPicker from "../components/EngagementPicker";
import * as api from "../api/client";
import type { Message, WorkbookState, Subject, Badge, Progress } from "../types";

interface Props {
  subject: Subject;
  title: string;
  agentName: string;
  agentRole: string;
  color: string;
  tint: string;
  icon: React.ReactNode;
  starters: string[];
}

interface SessionData {
  threadId: string;
  messages: Message[];
  workbook: WorkbookState | null;
  pendingSql: string | null;
}

function makeSessionName(sessions: Record<string, SessionData>) {
  let i = 1;
  while (sessions[`Session ${i}`]) i++;
  return `Session ${i}`;
}

// ── Icons ────────────────────────────────────────────────────────────────────

function HomeIcon() {
  return <svg width={17} height={17} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m3 11 9-8 9 8" /><path d="M5 10v10h14V10M9 20v-6h6v6" /></svg>;
}
function MessageIcon({ size = 17 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4Z" /></svg>;
}
function GridIcon({ size = 17 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></svg>;
}
function PlusIcon() {
  return <svg width={17} height={17} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 5v14M5 12h14" /></svg>;
}
function FileIcon({ size = 14 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M6 2h8l4 4v16H6Z" /><path d="M14 2v5h5M9 13h6M9 17h6" /></svg>;
}
function XIcon({ size = 12 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m6 6 12 12M18 6 6 18" /></svg>;
}
function SendIcon() {
  return <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m22 2-7 20-4-9-9-4Z" /><path d="M22 2 11 13" /></svg>;
}
function DotsIcon() {
  return <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="5" cy="12" r="1" fill="currentColor" stroke="none" /><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" /><circle cx="19" cy="12" r="1" fill="currentColor" stroke="none" /></svg>;
}
function NoteIcon() {
  return <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" /></svg>;
}

export default function ChatPage({ subject, agentName, agentRole, color, tint, icon, starters }: Props) {
  const navigate = useNavigate();
  const [sessions, setSessions] = useLocalStorage<Record<string, SessionData>>(`sessions:${subject}`, {});
  const [activeSession, setActiveSession] = useLocalStorage<string>(`activeSession:${subject}`, "");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [renamingSession, setRenamingSession] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [sessionDropdownOpen, setSessionDropdownOpen] = useState(false);
  const [pendingBadges, setPendingBadges] = useState<Badge[]>([]);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [engagementOpen, setEngagementOpen] = useState(false);
  const [engagementMode, setEngagementMode] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const current = sessions[activeSession] ?? { threadId: "", messages: [], workbook: null, pendingSql: null };
  const threadId = current.threadId;
  const messages = current.messages;
  const workbook = current.workbook;
  const pendingSql = current.pendingSql;

  function updateCurrent(patch: Partial<SessionData>) {
    setSessions((prev) => ({ ...prev, [activeSession]: { ...prev[activeSession], ...patch } }));
  }
  function setPendingSql(val: string | null) { updateCurrent({ pendingSql: val }); }
  function setWorkbook(val: WorkbookState | null) { updateCurrent({ workbook: val }); }
  function setMessages(updater: Message[] | ((prev: Message[]) => Message[])) {
    setSessions((prev) => {
      const cur = prev[activeSession];
      const next = typeof updater === "function" ? updater(cur.messages) : updater;
      return { ...prev, [activeSession]: { ...cur, messages: next } };
    });
  }

  async function createSession() {
    const id = await api.newSession();
    const name = makeSessionName(sessions);
    setSessions((prev) => ({ ...prev, [name]: { threadId: id, messages: [], workbook: null, pendingSql: null } }));
    setActiveSession(name);
  }

  function deleteSession(name: string) {
    const tid = sessions[name]?.threadId;
    if (tid) api.deleteSession(tid).catch(() => {});
    setSessions((prev) => {
      const next = { ...prev };
      delete next[name];
      const remaining = Object.keys(next);
      if (activeSession === name) setActiveSession(remaining[0] ?? "");
      return next;
    });
  }

  function renameSession(oldName: string, newName: string) {
    const trimmed = newName.trim();
    if (!trimmed || trimmed === oldName || sessions[trimmed]) return;
    setSessions((prev) => {
      const next: Record<string, SessionData> = {};
      for (const [k, v] of Object.entries(prev)) next[k === oldName ? trimmed : k] = v;
      return next;
    });
    if (activeSession === oldName) setActiveSession(trimmed);
  }

  useEffect(() => {
    // Only create a session on mount if none exist yet
    if (Object.keys(sessions).length === 0) {
      createSession();
    } else if (!activeSession || !sessions[activeSession]) {
      // Restore to first existing session if active is stale
      setActiveSession(Object.keys(sessions)[0]);
    }
  }, []);

  // Auto-create a session when all sessions are deleted
  useEffect(() => {
    if (Object.keys(sessions).length === 0) {
      createSession();
    }
  }, [sessions]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, loading]);
  useEffect(() => { if (threadId) refreshProgress(threadId); }, [threadId]);

  async function refreshWorkbook(tid: string) {
    const wb = subject === "dbms" ? await api.getDbmsWorkbook(tid) : await api.getNetworkingWorkbook(tid);
    setWorkbook(wb);
  }

  async function refreshProgress(tid: string) {
    try {
      const p = await api.getProgress(tid);
      setProgress(p);
    } catch { /* non-critical */ }
  }

  function addMessage(role: "user" | "assistant", content: string) {
    setMessages((prev) => [...prev, { id: uuidv4(), role, content, timestamp: Date.now() }]);
  }

  async function send(text: string) {
    if (!text.trim() || !threadId || loading) return;
    addMessage("user", text);
    setInput("");
    setLoading(true);
    try {
      const res = subject === "dbms"
        ? await api.dbmsChat(threadId, text)
        : await api.networkingChat(threadId, text);
      addMessage("assistant", res.response);
      if (res.pending_sql) setPendingSql(res.pending_sql);
      // Refresh if workbook advanced (chat may have routed to evaluate internally)
      if (res.workbook_advanced || res.workbook_complete) await refreshWorkbook(threadId);
      else await refreshWorkbook(threadId);
    } catch (e: any) {
      addMessage("assistant", `⚠️ Error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function submitWorkbookAnswer(answer: string) {
    if (!answer.trim() || !threadId || loading) return;
    addMessage("user", answer);
    setLoading(true);
    try {
      const res = subject === "dbms"
        ? await api.dbmsEvaluate(threadId, answer)
        : await api.networkingEvaluate(threadId, answer);
      addMessage("assistant", res.response);
      if (res.pending_sql) setPendingSql(res.pending_sql);
      if (res.new_badges && res.new_badges.length > 0) setPendingBadges(res.new_badges);
      // Always refresh — step advances on correct, attempts/hints update on incorrect
      await refreshWorkbook(threadId);
      await refreshProgress(threadId);
    } catch (e: any) {
      addMessage("assistant", `⚠️ Error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove() {
    if (!pendingSql) return;
    const res = await api.dbmsApprove(threadId, true, pendingSql);
    setPendingSql(null);
    addMessage("assistant", res.message);
  }
  async function handleReject() {
    if (!pendingSql) return;
    await api.dbmsApprove(threadId, false, pendingSql);
    setPendingSql(null);
    addMessage("assistant", "🚫 SQL execution rejected.");
  }
  async function handleHint() { await send("give me a hint"); }

  async function handleEngagement(mode: "roleplay" | "debate", id: string) {
    setEngagementOpen(false);
    if (!threadId || loading) return;
    setLoading(true);
    try {
      const res = mode === "roleplay"
        ? await api.startRoleplay(threadId, id)
        : await api.startDebate(threadId, id);
      addMessage("assistant", res.response);
      setEngagementMode(`${mode}:${id}`);
    } catch (e: any) {
      addMessage("assistant", `⚠️ Error: ${e.message}`);
    } finally {
      setLoading(false);
    }
  }

  async function handleEndEngagement() {
    if (threadId) await api.endEngagement(threadId).catch(() => {});
    setEngagementMode(null);
  }

  const sessionNames = Object.keys(sessions);

  return (
    <div style={{ display: "flex", height: "100vh", minHeight: 620, overflow: "hidden", background: "#fbfaf7", color: "#29342d", fontFamily: "'DM Sans', system-ui, sans-serif" }}>

      {/* Mobile overlay */}
      {sidebarOpen && (
        <button
          style={{ position: "fixed", inset: 0, zIndex: 30, background: "rgba(29,42,36,.3)", border: "none" }}
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
        />
      )}

      {/* Left sidebar */}
      <aside style={{
        position: "fixed", inset: "0 auto 0 0", zIndex: 40,
        width: 276, display: "flex", flexDirection: "column",
        borderRight: "1px solid #dadbd1", background: "#f0f1eb",
        transform: sidebarOpen ? "translateX(0)" : "translateX(-100%)",
        transition: "transform 220ms ease",
      }}
        className="lg-sidebar"
      >
        {/* Logo */}
        <div style={{ height: 72, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 20px", flexShrink: 0 }}>
          <button onClick={() => navigate("/")} style={{ display: "flex", alignItems: "center", gap: 10, background: "none", border: "none", cursor: "pointer" }}>
            <span className="logo-mark"><i /><i /><i /></span>
            <span className="font-display" style={{ fontSize: 20, letterSpacing: "-0.03em", color: "#233128" }}>Techwise</span>
          </button>
          <button className="icon-btn" onClick={() => setSidebarOpen(false)} style={{ display: "flex" }}><XIcon size={18} /></button>
        </div>

        {/* New session */}
        <div style={{ padding: "0 12px", flexShrink: 0 }}>
          <button
            onClick={createSession}
            style={{ display: "flex", height: 44, width: "100%", alignItems: "center", justifyContent: "center", gap: 8, borderRadius: 12, border: "none", background: "#2d493b", color: "white", fontSize: 14, fontWeight: 600, boxShadow: "0 4px 12px rgba(45,73,59,.22)", cursor: "pointer" }}
          >
            <PlusIcon /> New session
          </button>
        </div>

        {/* Nav */}
        <nav style={{ marginTop: 20, padding: "0 12px", display: "flex", flexDirection: "column", gap: 2, flexShrink: 0 }}>
          <button onClick={() => navigate("/")} className="nav-row"><HomeIcon /> Home</button>
          <button className="nav-row active"><MessageIcon /> Sessions
            <span style={{ marginLeft: "auto", borderRadius: 9999, background: "#dde2da", padding: "2px 8px", fontSize: 10 }}>{sessionNames.length}</span>
          </button>
          <button onClick={() => navigate("/")} className="nav-row"><GridIcon /> All tutors</button>
        </nav>

        <div style={{ margin: "20px 20px 0", height: 1, background: "#d9dbd2", flexShrink: 0 }} />

        {/* Session list */}
        <div style={{ flex: 1, minHeight: 0, display: "flex", flexDirection: "column", padding: "0 12px", marginTop: 16 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 8px", marginBottom: 8, flexShrink: 0 }}>
            <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.16em", textTransform: "uppercase", color: "#7b827c" }}>Sessions</span>
            <button style={{ background: "none", border: "none", color: "#89908a" }}><DotsIcon /></button>
          </div>
          <div style={{ overflowY: "auto", display: "flex", flexDirection: "column", gap: 2 }}>
            {sessionNames.map((name) => (
              <div
                key={name}
                className="session-row"
                style={{ position: "relative", borderRadius: 8, background: activeSession === name ? "white" : "transparent", boxShadow: activeSession === name ? "0 1px 3px rgba(35,49,40,.08)" : "none", transition: "background 140ms ease" }}
              >
                {renamingSession === name ? (
                  <input
                    autoFocus
                    value={renameValue}
                    onChange={(e) => setRenameValue(e.target.value)}
                    onBlur={() => { renameSession(name, renameValue); setRenamingSession(null); }}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") { renameSession(name, renameValue); setRenamingSession(null); }
                      if (e.key === "Escape") setRenamingSession(null);
                    }}
                    style={{ width: "100%", padding: "10px 12px", borderRadius: 8, border: "1px solid #b8c9be", background: "white", fontSize: 13, fontWeight: 500, color: "#374239", outline: "none" }}
                  />
                ) : (
                  <button
                    onClick={() => { setActiveSession(name); setSidebarOpen(false); }}
                    onDoubleClick={() => { setRenamingSession(name); setRenameValue(name); }}
                    style={{ width: "100%", borderRadius: 8, border: "none", padding: "10px 36px 10px 12px", textAlign: "left", background: "transparent", cursor: "pointer" }}
                  >
                    <div style={{ fontSize: 13, fontWeight: 500, color: "#374239", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{name}</div>
                    <div style={{ marginTop: 2, fontSize: 10, color: "#8b918c" }}>{agentName} · {sessions[name]?.messages.length ?? 0} messages</div>
                  </button>
                )}
                {/* Delete button — always visible, muted until hover */}
                {renamingSession !== name && (
                  <button
                    className="session-delete-btn"
                    onClick={(e) => { e.stopPropagation(); deleteSession(name); }}
                    title="Delete session"
                    style={{ position: "absolute", top: "50%", right: 6, transform: "translateY(-50%)", width: 24, height: 24, borderRadius: 6, border: "none", background: "transparent", color: "#b0b8b2", display: "grid", placeItems: "center", transition: "background 140ms ease, color 140ms ease", flexShrink: 0 }}
                  >
                    <XIcon size={11} />
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* User card */}
        <div style={{ margin: 12, borderRadius: 12, border: "1px solid #dadcd3", background: "#f8f8f4", padding: 12, flexShrink: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ display: "grid", height: 32, width: 32, placeItems: "center", borderRadius: "50%", background: "#d8e5d3", fontSize: 10, fontWeight: 700, color: "#526c49", flexShrink: 0 }}>AK</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <p style={{ fontSize: 12, fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>Alex Kim</p>
              <p style={{ fontSize: 10, color: "#858c86" }}>Computer Science · Year 2</p>
            </div>
            <DotsIcon />
          </div>
        </div>
      </aside>

      {/* Main area — offset for sidebar on large screens */}
      <section style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0, marginLeft: 0 }}>

        {/* Top header */}
        <header style={{ height: 72, flexShrink: 0, display: "flex", alignItems: "center", gap: 12, borderBottom: "1px solid #e1e1d8", background: "#fffefb", padding: "0 20px" }}>
          <button className="icon-btn" onClick={() => setSidebarOpen(true)} style={{ flexShrink: 0 }}><GridIcon /></button>

          {/* Agent info */}
          <div style={{ display: "flex", alignItems: "center", gap: 10, flex: 1, minWidth: 0 }}>
            <span style={{ height: 36, width: 36, borderRadius: 12, display: "grid", placeItems: "center", color, background: tint, flexShrink: 0 }}>
              {icon}
            </span>
            <div style={{ minWidth: 0 }}>
              <p style={{ fontSize: 14, fontWeight: 700, lineHeight: 1.2, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{agentName}</p>
              <p style={{ fontSize: 10, color: "#818983" }}>{agentRole}</p>
            </div>
          </div>

          {/* Session selector with delete */}
          <div style={{ position: "relative" }}>
            <button
              onClick={() => setSessionDropdownOpen((o) => !o)}
              style={{ display: "flex", alignItems: "center", gap: 6, height: 36, padding: "0 12px", borderRadius: 8, border: "1px solid #dedfd7", background: "white", color: "#374239", fontSize: 12, fontWeight: 500, cursor: "pointer", boxShadow: "0 1px 2px rgba(35,49,40,.04)", maxWidth: 140, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            >
              {activeSession || "Sessions"}
              <svg width={10} height={10} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0, marginLeft: 2 }}><path d="m6 9 6 6 6-6" /></svg>
            </button>
            {sessionDropdownOpen && (
              <>
                <button style={{ position: "fixed", inset: 0, zIndex: 49, background: "transparent", border: "none" }} onClick={() => setSessionDropdownOpen(false)} />
                <div className="dropdown" style={{ position: "absolute", top: "calc(100% + 6px)", right: 0, zIndex: 50, minWidth: 200, padding: "6px" }}>
                  {sessionNames.map((name) => (
                    <div key={name} style={{ display: "flex", alignItems: "center", gap: 4, borderRadius: 8, background: activeSession === name ? "#eef3ee" : "transparent" }}>
                      <button
                        onClick={() => { setActiveSession(name); setSessionDropdownOpen(false); }}
                        style={{ flex: 1, textAlign: "left", background: "none", border: "none", padding: "8px 10px", fontSize: 13, fontWeight: activeSession === name ? 600 : 400, color: "#374239", cursor: "pointer", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
                      >
                        {name}
                        <span style={{ marginLeft: 6, fontSize: 10, color: "#9ba49d", fontWeight: 400 }}>{sessions[name]?.messages.length ?? 0} msg</span>
                      </button>
                      <button
                        onClick={(e) => { e.stopPropagation(); deleteSession(name); setSessionDropdownOpen(false); }}
                        title="Delete session"
                        style={{ flexShrink: 0, width: 26, height: 26, borderRadius: 6, border: "none", background: "transparent", color: "#b0b8b2", display: "grid", placeItems: "center", cursor: "pointer", marginRight: 4, transition: "background 140ms, color 140ms" }}
                        onMouseEnter={(e) => { (e.currentTarget as HTMLButtonElement).style.background = "#fee2e2"; (e.currentTarget as HTMLButtonElement).style.color = "#dc2626"; }}
                        onMouseLeave={(e) => { (e.currentTarget as HTMLButtonElement).style.background = "transparent"; (e.currentTarget as HTMLButtonElement).style.color = "#b0b8b2"; }}
                      >
                        <XIcon size={11} />
                      </button>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>

          <button
            onClick={createSession}
            disabled={loading}
            style={{ display: "flex", alignItems: "center", gap: 6, height: 36, padding: "0 14px", borderRadius: 8, border: "1px solid #dedfd7", background: "white", color: "#374239", fontSize: 12, fontWeight: 600, boxShadow: "0 1px 2px rgba(35,49,40,.04)", whiteSpace: "nowrap" }}
          >
            <PlusIcon /> New
          </button>

          <button
            onClick={() => setNotesOpen((o) => !o)}
            style={{ display: "flex", alignItems: "center", gap: 6, height: 36, padding: "0 14px", borderRadius: 8, border: "1px solid #dedfd7", background: notesOpen ? "#2d493b" : "white", color: notesOpen ? "white" : "#374239", fontSize: 12, fontWeight: 600, boxShadow: "0 1px 2px rgba(35,49,40,.04)", whiteSpace: "nowrap", transition: "background 160ms ease, color 160ms ease" }}
          >
            <NoteIcon /> Notes
          </button>

          {/* Engagement mode button */}
          <button
            onClick={() => setEngagementOpen(true)}
            title="Roleplay or Debate mode"
            style={{ display: "flex", alignItems: "center", gap: 6, height: 36, padding: "0 14px", borderRadius: 8, border: "1px solid #dedfd7", background: engagementMode ? "#2d493b" : "white", color: engagementMode ? "white" : "#374239", fontSize: 12, fontWeight: 600, boxShadow: "0 1px 2px rgba(35,49,40,.04)", whiteSpace: "nowrap", transition: "background 160ms ease, color 160ms ease" }}
          >
            {engagementMode?.startsWith("roleplay") ? "🏗️" : engagementMode?.startsWith("debate") ? "⚔️" : "🎮"} {engagementMode ? "Active" : "Challenge"}
          </button>
        </header>

        {/* Workspace tabs */}
        <div style={{ height: 44, flexShrink: 0, display: "flex", alignItems: "flex-end", gap: 4, borderBottom: "1px solid #e2e3db", background: "#f7f7f2", padding: "0 20px" }}>
          <button className="workspace-tab active">
            <MessageIcon size={14} /> Chat
          </button>
          {workbook?.workbook && (
            <button className="workspace-tab">
              <FileIcon size={14} /> Workbook
            </button>
          )}
        </div>

        {/* Messages */}
        <div style={{ flex: 1, overflowY: "auto", minHeight: 0 }}>
          <div style={{ maxWidth: 780, margin: "0 auto", padding: "40px 24px 40px" }}>

            {/* Agent intro */}
            <div style={{ display: "flex", alignItems: "center", gap: 16, borderBottom: "1px solid #e4e4dc", paddingBottom: 28, marginBottom: 24 }}>
              <span style={{ height: 48, width: 48, borderRadius: 15, display: "grid", placeItems: "center", color, background: tint, flexShrink: 0 }}>
                {icon}
              </span>
              <div>
                <p style={{ fontSize: 12, fontWeight: 500, color: "#879088" }}>Learning with</p>
                <h1 className="font-display" style={{ fontSize: 24, letterSpacing: "-0.025em" }}>
                  {agentName} <span style={{ fontFamily: "'DM Sans', sans-serif", fontSize: 14, fontWeight: 400, color: "#8b928d" }}>· {agentRole}</span>
                </h1>
              </div>
            </div>

            {/* XP bar */}
            {progress && (
              <div style={{ marginBottom: 28 }}>
                <XpBar progress={progress} compact />
              </div>
            )}

            {/* Engagement mode banner */}
            {engagementMode && (
              <div style={{ marginBottom: 20, padding: "10px 16px", borderRadius: 10, background: "#2d493b", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                <span style={{ fontSize: 12, fontWeight: 600, color: "#d4e8dc" }}>
                  {engagementMode.startsWith("roleplay") ? "🏗️ Roleplay mode active" : "⚔️ Debate mode active"}
                </span>
                <button onClick={handleEndEngagement} style={{ background: "none", border: "1px solid rgba(255,255,255,.2)", borderRadius: 6, color: "#9ecfb4", fontSize: 11, fontWeight: 600, padding: "3px 10px", cursor: "pointer" }}>End</button>
              </div>
            )}

            {/* Starters */}
            {messages.length === 0 && (
              <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 32 }}>
                {starters.map((s) => (
                  <button key={s} onClick={() => send(s)} className="suggestion-pill">{s}</button>
                ))}
              </div>
            )}

            {/* Message list */}
            <div style={{ display: "flex", flexDirection: "column", gap: 32 }}>
              {messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  agentColor={color}
                  agentTint={tint}
                  agentIcon={icon}
                  onSaveNote={msg.role === "assistant" ? () => send(`save this as a note: ${msg.content}`) : undefined}
                />
              ))}
            </div>

            {/* Thinking indicator */}
            {loading && (
              <div style={{ display: "flex", gap: 14, marginTop: 32 }}>
                <span style={{ height: 36, width: 36, borderRadius: 12, display: "grid", placeItems: "center", color, background: tint, flexShrink: 0 }}>{icon}</span>
                <div style={{ paddingTop: 6, fontSize: 14, color: "#8b928d" }}>Thinking…</div>
              </div>
            )}

            {/* SQL approval */}
            {pendingSql && subject === "dbms" && (
              <div style={{ marginTop: 24 }}>
                <SqlApprovalBanner sql={pendingSql} onApprove={handleApprove} onReject={handleReject} />
              </div>
            )}

            {/* Workbook panel inline */}
            {workbook?.workbook && (
              <div style={{ marginTop: 32 }}>
                <WorkbookPanel
                  state={workbook}
                  subject={subject}
                  onSubmitAnswer={submitWorkbookAnswer}
                  onHint={handleHint}
                  onPrevStep={async () => {
                    if (!threadId || workbook.current_step <= 0) return;
                    await api.setWorkbookStep(threadId, workbook.current_step - 1, subject);
                    await refreshWorkbook(threadId);
                  }}
                  onNextStep={async () => {
                    if (!threadId) return;
                    await api.setWorkbookStep(threadId, workbook.current_step + 1, subject);
                    await refreshWorkbook(threadId);
                  }}
                  onRetry={() => setWorkbook(null)}
                  onCreateNote={() => send("save workbook results as a note")}
                />
              </div>
            )}

            <div ref={bottomRef} />
          </div>
        </div>

        {/* Input area */}
        <div style={{ flexShrink: 0, background: "linear-gradient(to top, #fbfaf7 80%, transparent)", padding: "8px 24px 20px" }}>
          <div style={{ maxWidth: 780, margin: "0 auto" }}>
            <form
              className="chat-form"
              onSubmit={(e) => { e.preventDefault(); send(input); }}
            >
              <textarea
                ref={textareaRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input); } }}
                rows={2}
                placeholder={`Message ${agentName}…`}
                disabled={loading}
                style={{ display: "block", width: "100%", resize: "none", background: "transparent", border: "none", outline: "none", padding: "8px 12px", fontSize: 14, lineHeight: 1.6, color: "#29342d" }}
              />
              <div style={{ display: "flex", alignItems: "center", justifyContent: "flex-end", padding: "0 4px 4px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span style={{ fontSize: 10, color: "#a0a5a1" }}>Shift + Enter for new line</span>
                  <button type="submit" disabled={!input.trim() || loading} className="send-btn">
                    <SendIcon />
                  </button>
                </div>
              </div>
            </form>
            <p style={{ marginTop: 8, textAlign: "center", fontSize: 9, color: "#a0a5a1" }}>
              AI tutors can make mistakes. Verify important concepts with your course materials.
            </p>
          </div>
        </div>
      </section>

      {/* Notes panel */}
      {notesOpen && threadId && (
        <NotesSidebar threadId={threadId} subject={subject} onClose={() => setNotesOpen(false)} />
      )}

      {/* Badge toast */}
      {pendingBadges.length > 0 && (
        <BadgeToast badges={pendingBadges} onDone={() => setPendingBadges([])} />
      )}

      {/* Engagement picker */}
      {engagementOpen && (
        <EngagementPicker
          subject={subject}
          onSelect={handleEngagement}
          onClose={() => setEngagementOpen(false)}
        />
      )}
    </div>
  );
}
