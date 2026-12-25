import type { ChatResponse, WorkbookState, Note } from "../types";

const BASE = "http://localhost:8000/api";

export async function newSession(): Promise<string> {
  const res = await fetch(`${BASE}/session`, { method: "POST" });
  const data = await res.json();
  return data.thread_id;
}

export async function dbmsChat(threadId: string, message: string): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/dbms/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function dbmsEvaluate(threadId: string, answer: string): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/dbms/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, answer }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function dbmsApprove(threadId: string, approved: boolean, sql: string) {
  const res = await fetch(`${BASE}/dbms/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, approved, sql }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getDbmsWorkbook(threadId: string): Promise<WorkbookState> {
  const res = await fetch(`${BASE}/dbms/workbook/${threadId}`);
  return res.json();
}

export async function networkingChat(threadId: string, message: string): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/networking/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function networkingEvaluate(threadId: string, answer: string): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/networking/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, answer }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getNetworkingWorkbook(threadId: string): Promise<WorkbookState> {
  const res = await fetch(`${BASE}/networking/workbook/${threadId}`);
  return res.json();
}

export async function getNotes(params: {
  thread_id?: string;
  subject?: string;
  from_date?: string;
  to_date?: string;
}): Promise<Note[]> {
  const qs = new URLSearchParams();
  if (params.thread_id) qs.set("thread_id", params.thread_id);
  if (params.subject)   qs.set("subject", params.subject);
  if (params.from_date) qs.set("from_date", params.from_date);
  if (params.to_date)   qs.set("to_date", params.to_date);
  const res = await fetch(`${BASE}/notes?${qs}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function setWorkbookStep(threadId: string, step: number, subject: string): Promise<void> {
  const res = await fetch(`${BASE}/session/${threadId}/step`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ step, subject }),
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function getProgress(threadId: string) {
  const res = await fetch(`${BASE}/progress/${threadId}`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function listEngagementScenarios() {
  const res = await fetch(`${BASE}/engagement/scenarios`);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startRoleplay(threadId: string, scenarioId: string) {
  const res = await fetch(`${BASE}/engagement/roleplay`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, scenario_id: scenarioId }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function startDebate(threadId: string, topicId: string) {
  const res = await fetch(`${BASE}/engagement/debate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, scenario_id: topicId }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function endEngagement(threadId: string) {
  await fetch(`${BASE}/engagement/end`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, message: "" }),
  });
}

export async function deleteSession(threadId: string): Promise<void> {
  await fetch(`${BASE}/session/${threadId}`, { method: "DELETE" });
}

export async function deleteNote(noteId: string): Promise<void> {
  const res = await fetch(`${BASE}/notes/${noteId}`, { method: "DELETE" });
  if (!res.ok) throw new Error(await res.text());
}
