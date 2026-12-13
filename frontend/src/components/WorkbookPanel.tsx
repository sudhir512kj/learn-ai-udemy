import { useState } from "react";
import type { WorkbookState } from "../types";

interface Props {
  state: WorkbookState;
  subject: "dbms" | "networking";
  onSubmitAnswer: (answer: string) => void;
  onHint: () => void;
  onPrevStep: () => void;
  onNextStep: () => void;
  onRetry: () => void;
  onCreateNote: () => void;
}

function PencilIcon() {
  return (
    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" />
    </svg>
  );
}
function FileIcon() {
  return (
    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M6 2h8l4 4v16H6Z" /><path d="M14 2v5h5M9 13h6M9 17h6" />
    </svg>
  );
}
function ArrowRightIcon() {
  return (
    <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M5 12h14M12 5l7 7-7 7" />
    </svg>
  );
}

export default function WorkbookPanel({ state, subject, onSubmitAnswer, onHint, onPrevStep, onNextStep, onRetry, onCreateNote }: Props) {
  const [answer, setAnswer] = useState("");
  const [hintOpen, setHintOpen] = useState(false);

  const { workbook, current_step, hint_level, step_results } = state;
  if (!workbook) return null;

  const steps = workbook.steps;
  const total = steps.length;
  const complete = current_step >= total;
  const step = steps[current_step] ?? steps[total - 1];

  // Score: average of step scores (networking has score, dbms uses correct boolean)
  const avgScore = step_results.length
    ? Math.round(
        step_results.reduce((sum, r) => sum + (r.score ?? (r.correct ? 100 : 0)), 0) / step_results.length
      )
    : 0;

  // ── Results view ──────────────────────────────────────────────────────────
  if (complete) {
    const tutorSummary = (state as any).summary ?? null;
    return (
      <div style={{ borderRadius: 16, border: "1px solid #e0e2da", background: "#fafaf6", overflow: "hidden", fontFamily: "'DM Sans', system-ui, sans-serif" }}>
        {/* Header */}
        <div style={{ padding: "24px 24px 20px", display: "flex", alignItems: "flex-start", justifyContent: "space-between" }}>
          <div>
            <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#8b928d", marginBottom: 6 }}>
              Workbook Complete
            </p>
            <h2 className="font-display" style={{ fontSize: 22, letterSpacing: "-0.02em", color: "#1e2d24" }}>
              Your results &amp; feedback
            </h2>
          </div>
          {/* Score circle */}
          <div style={{ position: "relative", width: 72, height: 72, flexShrink: 0 }}>
            <svg width={72} height={72} viewBox="0 0 72 72" style={{ transform: "rotate(-90deg)" }}>
              <circle cx={36} cy={36} r={30} fill="none" stroke="#e8e4d8" strokeWidth={5} />
              <circle
                cx={36} cy={36} r={30}
                fill="none"
                stroke="#c9a84c"
                strokeWidth={5}
                strokeDasharray={`${2 * Math.PI * 30}`}
                strokeDashoffset={`${2 * Math.PI * 30 * (1 - avgScore / 100)}`}
                strokeLinecap="round"
              />
            </svg>
            <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
              <span style={{ fontSize: 18, fontWeight: 700, color: "#1e2d24", lineHeight: 1 }}>{avgScore}</span>
              <span style={{ fontSize: 8, fontWeight: 600, letterSpacing: "0.1em", textTransform: "uppercase", color: "#8b928d" }}>Score</span>
            </div>
          </div>
        </div>

        {/* Step rows */}
        <div style={{ padding: "0 16px", display: "flex", flexDirection: "column", gap: 8 }}>
          {steps.map((s, i) => {
            const r = step_results[i];
            const score = r ? (r.score ?? (r.correct ? 100 : 0)) : 0;
            const feedback = (r as any)?.feedback ?? "";
            return (
              <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 12, padding: "14px 16px", borderRadius: 12, border: "1px solid #e4e6de", background: "white" }}>
                {/* Score badge */}
                <div style={{ width: 36, height: 36, borderRadius: "50%", border: "2px solid #e8e4d8", display: "grid", placeItems: "center", flexShrink: 0, background: "#fdf9f0" }}>
                  <span style={{ fontSize: 11, fontWeight: 700, color: "#b8922a" }}>{score}</span>
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p style={{ fontSize: 13, fontWeight: 600, color: "#1e2d24" }}>
                    Step {i + 1}: {s.problem.split("\n")[0].slice(0, 60)}
                  </p>
                  {feedback && (
                    <p style={{ fontSize: 12, color: "#6b7870", marginTop: 3, lineHeight: 1.5 }}>{feedback}</p>
                  )}
                </div>
                <button style={{ background: "none", border: "none", color: "#9ba49d", padding: 4, flexShrink: 0 }} title="Edit">
                  <PencilIcon />
                </button>
              </div>
            );
          })}
        </div>

        {/* Tutor summary */}
        {tutorSummary && (
          <div style={{ margin: "16px 16px 0", borderRadius: 12, background: "#2d493b", padding: "16px 20px" }}>
            <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#7fb89a", marginBottom: 8 }}>
              Tutor Summary
            </p>
            <p style={{ fontSize: 13, color: "#d4e8dc", lineHeight: 1.6 }}>{tutorSummary}</p>
          </div>
        )}

        {/* Actions */}
        <div style={{ padding: "16px 16px 20px", display: "flex", flexDirection: "column", gap: 8 }}>
          <button
            onClick={onRetry}
            style={{ width: "100%", padding: "13px 16px", borderRadius: 12, border: "1px solid #e0e2da", background: "white", color: "#374239", fontSize: 13, fontWeight: 600, display: "flex", alignItems: "center", justifyContent: "center", gap: 8, transition: "background 140ms ease" }}
          >
            <ArrowRightIcon /> Try workbook again
          </button>
          <button
            onClick={onCreateNote}
            style={{ display: "flex", alignItems: "center", gap: 6, background: "none", border: "none", color: "#6b7870", fontSize: 12, fontWeight: 500, padding: "4px 0", margin: "0 auto" }}
          >
            <FileIcon /> Create note
          </button>
        </div>
      </div>
    );
  }

  // ── Active step view ──────────────────────────────────────────────────────
  const placeholder = subject === "dbms" ? "Write your SQL here…" : "Write your answer here…";
  const hints: string[] = (step as any).hints ?? [];
  const visibleHint = hints[hint_level] ?? null;

  function handleSubmit() {
    if (!answer.trim()) return;
    onSubmitAnswer(answer); // evaluate for feedback + advance
    setAnswer("");
    setHintOpen(false);
  }

  function handleSkip() {
    onNextStep(); // advance without submitting
    setAnswer("");
    setHintOpen(false);
  }

  return (
    <div style={{ borderRadius: 16, border: "1px solid #e0e2da", background: "#fafaf6", overflow: "hidden", fontFamily: "'DM Sans', system-ui, sans-serif" }}>
      {/* Card header */}
      <div style={{ padding: "20px 20px 16px", display: "flex", alignItems: "flex-start", justifyContent: "space-between", borderBottom: "1px solid #eceee6" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FileIcon />
          <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#8b928d" }}>
            Guided Workbook
          </span>
        </div>
        <span style={{ fontSize: 11, fontWeight: 600, color: "#8b928d" }}>
          {current_step}/{total} done
        </span>
      </div>

      <div style={{ padding: "20px 20px 0" }}>
        {/* Title + subtitle */}
        <h2 className="font-display" style={{ fontSize: 20, letterSpacing: "-0.02em", color: "#1e2d24", marginBottom: 4 }}>
          {workbook.topic}
        </h2>
        {(workbook as any).description && (
          <p style={{ fontSize: 12, color: "#8b928d", marginBottom: 14, lineHeight: 1.5 }}>{(workbook as any).description}</p>
        )}

        {/* Segmented progress bar */}
        <div style={{ display: "flex", gap: 4, marginBottom: 20 }}>
          {steps.map((_, i) => (
            <div
              key={i}
              style={{
                flex: 1, height: 5, borderRadius: 9999,
                background: i < current_step ? "#2d493b" : i === current_step ? "#6c9e82" : "#dde0d8",
                transition: "background 300ms ease",
              }}
            />
          ))}
        </div>

        {/* Step header */}
        <div style={{ display: "flex", alignItems: "flex-start", gap: 12, marginBottom: 16 }}>
          <div style={{ width: 32, height: 32, borderRadius: "50%", background: "#2d493b", display: "grid", placeItems: "center", flexShrink: 0 }}>
            <span style={{ fontSize: 13, fontWeight: 700, color: "white" }}>{current_step + 1}</span>
          </div>
          <div>
            <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", color: "#8b928d", marginBottom: 2 }}>
              Step {current_step + 1} of {total}
            </p>
            <p style={{ fontSize: 14, fontWeight: 700, color: "#1e2d24" }}>
              {(step as any).title ?? `Step ${current_step + 1}`}
            </p>
          </div>
        </div>

        {/* Problem */}
        <p style={{ fontSize: 13, color: "#374239", lineHeight: 1.65, marginBottom: 16 }}>{step.problem}</p>

        {/* Answer textarea */}
        <div style={{ position: "relative", marginBottom: 12 }}>
          <textarea
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && (subject === "networking" ? e.ctrlKey : e.shiftKey)) { e.preventDefault(); handleSubmit(); } }}
            rows={4}
            placeholder={placeholder}
            style={{ width: "100%", resize: "vertical", borderRadius: 12, border: "1px solid #dde0d8", background: "white", padding: "12px 48px 12px 14px", fontSize: 13, lineHeight: 1.6, color: "#1e2d24", outline: "none", fontFamily: "inherit" }}
          />
          {/* Orange submit button inside textarea */}
          <button
            onClick={handleSubmit}
            disabled={!answer.trim()}
            style={{ position: "absolute", bottom: 10, right: 10, width: 32, height: 32, borderRadius: "50%", border: "none", background: answer.trim() ? "#d97706" : "#e8e4d8", color: "white", display: "grid", placeItems: "center", transition: "background 140ms ease" }}
          >
            <ArrowRightIcon />
          </button>
        </div>

        {/* Hint toggle */}
        <div style={{ marginBottom: 16 }}>
          <button
            onClick={() => { setHintOpen((o) => !o); if (!hintOpen && hint_level === 0) onHint(); }}
            style={{ background: "none", border: "none", fontSize: 12, color: "#6b7870", fontWeight: 500, display: "flex", alignItems: "center", gap: 4, padding: 0 }}
          >
            <span style={{ fontSize: 10 }}>{hintOpen ? "▼" : "▶"}</span> Need a hint?
          </button>
          {hintOpen && visibleHint && (
            <div style={{ marginTop: 8, padding: "10px 14px", borderRadius: 10, border: "1px solid #e0e2da", background: "white", fontSize: 12, color: "#4f6758", lineHeight: 1.6 }}>
              {visibleHint}
            </div>
          )}
        </div>
      </div>

      {/* Footer nav */}
      <div style={{ padding: "12px 20px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", borderTop: "1px solid #eceee6" }}>
        <button
          onClick={onPrevStep}
          disabled={current_step === 0}
          style={{ background: "none", border: "none", fontSize: 12, fontWeight: 500, color: current_step === 0 ? "#c0c7c2" : "#6b7870", padding: 0 }}
        >
          Previous step
        </button>
        <div style={{ display: "flex", gap: 8 }}>
          {!answer.trim() && current_step < total - 1 && (
            <button
              onClick={handleSkip}
              style={{ display: "flex", alignItems: "center", gap: 6, height: 40, padding: "0 16px", borderRadius: 10, border: "1px solid #dde0d8", background: "white", color: "#6b7870", fontSize: 13, fontWeight: 500 }}
            >
              Skip <ArrowRightIcon />
            </button>
          )}
          <button
            onClick={handleSubmit}
            disabled={!answer.trim()}
            style={{ display: "flex", alignItems: "center", gap: 8, height: 40, padding: "0 20px", borderRadius: 10, border: "none", background: answer.trim() ? "#2d493b" : "#c7ccc7", color: "white", fontSize: 13, fontWeight: 600, transition: "background 140ms ease" }}
          >
            Save &amp; continue <ArrowRightIcon />
          </button>
        </div>
      </div>
    </div>
  );
}
