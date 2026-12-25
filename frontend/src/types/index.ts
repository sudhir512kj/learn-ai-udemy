export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: number;
}

export interface FlashcardData {
  topic: string;
  cards: { term: string; definition: string; example: string }[];
}

export interface WorkbookStep {
  step: number;
  title?: string;
  query_type?: string;
  type?: string;
  problem: string;
  hints?: string[];
}

export interface WorkbookState {
  workbook: {
    topic: string;
    schema_sql?: string;
    steps: WorkbookStep[];
  } | null;
  current_step: number;
  hint_level: number;
  attempts: number;
  step_results: { correct: boolean; attempts: number; hints_used: number; score?: number; feedback?: string; hint?: string }[];
  summary?: string;
}

export interface ChatResponse {
  response: string;
  pending_sql?: string | null;
  workbook_advanced?: boolean;
  workbook_complete?: boolean;
  xp_gained?: number;
  new_badges?: Badge[];
  total_xp?: number;
  level?: number;
}

export interface Badge {
  id: string;
  name: string;
  icon: string;
  description: string;
  earned_at: string;
}

export interface Progress {
  xp: number;
  level: number;
  badges: Badge[];
  topic_scores: Record<string, number>;
  workbooks_done: number;
  steps_correct: number;
  steps_total: number;
}

export interface EngagementScenario {
  id: string;
  title: string;
  role?: string;
  topic?: string;
  subject: string;
  agent_position?: string;
}

export type Subject = "dbms" | "networking";

export interface Note {
  id: string;
  thread_id: string;
  subject: string;
  title: string;
  content: string;
  created_at: string;
}
