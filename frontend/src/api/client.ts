import type { ChatResponse, WorkbookState } from "../types";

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
