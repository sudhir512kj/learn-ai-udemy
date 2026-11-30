import { useState, useEffect, useRef } from "react";
import { v4 as uuidv4 } from "uuid";
import ChatMessage from "../components/ChatMessage";
import WorkbookPanel from "../components/WorkbookPanel";
import SqlApprovalBanner from "../components/SqlApprovalBanner";
import * as api from "../api/client";
import type { Message, WorkbookState, Subject } from "../types";

interface Props {
  subject: Subject;
  title: string;
  icon: string;
  starters: string[];
}

function isSqlLike(text: string): boolean {
  return /^\s*(SELECT|INSERT|UPDATE|DELETE|WITH|CREATE|DROP|ALTER)\b/i.test(text);
}

export default function ChatPage({ subject, title, icon, starters }: Props) {
  const [threadId, setThreadId] = useState<string>("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [pendingSql, setPendingSql] = useState<string | null>(null);
  const [workbook, setWorkbook] = useState<WorkbookState | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.newSession().then((id) => setThreadId(id));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function refreshWorkbook(tid: string) {
    const wb =
      subject === "dbms"
        ? await api.getDbmsWorkbook(tid)
        : await api.getNetworkingWorkbook(tid);
    setWorkbook(wb);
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
      let res;
      const hasWorkbook = workbook?.workbook != null;
      const stepDone = hasWorkbook && (workbook!.current_step >= (workbook!.workbook!.steps.length));

      if (subject === "dbms" && hasWorkbook && !stepDone && isSqlLike(text)) {
        res = await api.dbmsEvaluate(threadId, text);
      } else if (subject === "networking" && hasWorkbook && !stepDone && text.trim().length > 20 && !text.endsWith("?")) {
        res = await api.networkingEvaluate(threadId, text);
      } else if (subject === "dbms") {
        res = await api.dbmsChat(threadId, text);
      } else {
        res = await api.networkingChat(threadId, text);
      }

      addMessage("assistant", res.response);
      if (res.pending_sql) setPendingSql(res.pending_sql);
      if (res.workbook_advanced || res.workbook_complete) await refreshWorkbook(threadId);

      // Refresh workbook after any message that might have created one
      if (!hasWorkbook) await refreshWorkbook(threadId);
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

  async function handleHint() {
    await send("give me a hint");
  }

  return (
    <div style={{ display: "flex", height: "100vh", background: "#0f172a", color: "white", fontFamily: "system-ui, sans-serif" }}>

      {/* Sidebar */}
      <div style={{ width: 280, borderRight: "1px solid #1e293b", display: "flex", flexDirection: "column", flexShrink: 0 }}>
        <div style={{ padding: "20px 16px", borderBottom: "1px solid #1e293b" }}>
          <h2 style={{ margin: 0, fontSize: 16, color: "#94a3b8" }}>📋 Workbook</h2>
        </div>
        <div style={{ flex: 1, overflowY: "auto" }}>
          <WorkbookPanel state={workbook} onHint={handleHint} />
        </div>
      </div>

      {/* Main chat */}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>

        {/* Header */}
        <div style={{ padding: "16px 24px", borderBottom: "1px solid #1e293b", display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 24 }}>{icon}</span>
          <div>
            <h1 style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>{title}</h1>
            <p style={{ margin: 0, fontSize: 12, color: "#64748b" }}>
              Thread: {threadId.slice(0, 8)}…
            </p>
          </div>
        </div>

        {/* Messages */}
        <div style={{ flex: 1, overflowY: "auto", padding: "20px 24px" }}>
          {messages.length === 0 && (
            <div style={{ textAlign: "center", marginTop: 60 }}>
              <p style={{ color: "#475569", marginBottom: 24, fontSize: 15 }}>Try asking:</p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center" }}>
                {starters.map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    style={{
                      padding: "10px 16px",
                      borderRadius: 20,
                      border: "1px solid #334155",
                      background: "#1e293b",
                      color: "#94a3b8",
                      cursor: "pointer",
                      fontSize: 13,
                    }}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <ChatMessage key={msg.id} message={msg} />
          ))}

          {loading && (
            <div style={{ display: "flex", justifyContent: "flex-start", marginBottom: 16 }}>
              <div style={{ background: "#1e293b", borderRadius: "4px 16px 16px 16px", padding: "12px 20px", border: "1px solid #334155" }}>
                <span style={{ color: "#64748b", fontSize: 14 }}>Thinking…</span>
              </div>
            </div>
          )}

          {pendingSql && subject === "dbms" && (
            <SqlApprovalBanner sql={pendingSql} onApprove={handleApprove} onReject={handleReject} />
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <div style={{ padding: "16px 24px", borderTop: "1px solid #1e293b" }}>
          <div style={{ display: "flex", gap: 10 }}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send(input)}
              placeholder={`Ask anything about ${subject === "dbms" ? "DBMS" : "networking"}…`}
              disabled={loading}
              style={{
                flex: 1,
                padding: "12px 16px",
                borderRadius: 10,
                border: "1px solid #334155",
                background: "#1e293b",
                color: "white",
                fontSize: 14,
                outline: "none",
              }}
            />
            <button
              onClick={() => send(input)}
              disabled={loading || !input.trim()}
              style={{
                padding: "12px 20px",
                borderRadius: 10,
                border: "none",
                background: loading || !input.trim() ? "#1e293b" : "#3b82f6",
                color: loading || !input.trim() ? "#475569" : "white",
                cursor: loading || !input.trim() ? "not-allowed" : "pointer",
                fontSize: 14,
                fontWeight: 600,
              }}
            >
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
