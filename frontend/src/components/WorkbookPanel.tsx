import type { WorkbookState } from "../types";

interface Props {
  state: WorkbookState | null;
  onHint: () => void;
}

export default function WorkbookPanel({ state, onHint }: Props) {
  if (!state?.workbook) {
    return (
      <div style={{ padding: "20px 24px", color: "#8b928d", fontSize: 13, lineHeight: 1.6 }}>
        <p style={{ fontWeight: 500, color: "#657068" }}>No active workbook.</p>
        <p style={{ marginTop: 6 }}>Ask the agent to create one, e.g.<br /><em style={{ color: "#4f6758" }}>"Create a workbook on SQL joins"</em></p>
      </div>
    );
  }

  const { workbook, current_step, hint_level, step_results } = state;
  const total = workbook.steps.length;
  const complete = current_step >= total;
  const progress = Math.min(current_step, total) / total;

  return (
    <div style={{ padding: "20px 24px", fontSize: 13 }}>
      {/* Topic */}
      <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#8b928d", marginBottom: 4 }}>Topic</p>
      <p style={{ fontWeight: 600, color: "#2d3931", marginBottom: 16 }}>{workbook.topic}</p>

      {/* Progress bar */}
      <div style={{ height: 5, borderRadius: 9999, background: "#e7e8e1", marginBottom: 20, overflow: "hidden" }}>
        <div style={{ height: "100%", borderRadius: 9999, background: "#6c8474", width: `${progress * 100}%`, transition: "width 400ms ease" }} />
      </div>

      {/* Steps */}
      <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 20 }}>
        {workbook.steps.map((step, i) => {
          const result = step_results[i];
          const isCurrent = i === current_step;
          return (
            <div
              key={i}
              style={{
                padding: "10px 14px",
                borderRadius: 10,
                border: `1px solid ${isCurrent ? "#b8c9be" : "#e0e1d8"}`,
                background: isCurrent ? "#eef3ee" : "white",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ fontSize: 15 }}>
                  {result ? (result.correct ? "✅" : "❌") : isCurrent ? "🔵" : "⬜"}
                </span>
                <span style={{ fontWeight: isCurrent ? 600 : 500, color: isCurrent ? "#2d3931" : "#657068" }}>
                  Step {i + 1}
                </span>
                {step.query_type && (
                  <span style={{ marginLeft: "auto", fontSize: 10, fontWeight: 600, letterSpacing: "0.1em", textTransform: "uppercase", color: "#8b928d" }}>
                    {step.query_type}
                  </span>
                )}
              </div>
              {isCurrent && (
                <p style={{ color: "#4f6758", margin: "8px 0 0", lineHeight: 1.5, fontSize: 12 }}>
                  {step.problem}
                </p>
              )}
              {result && (
                <p style={{ color: "#8b928d", margin: "4px 0 0", fontSize: 11 }}>
                  {result.attempts} attempt(s) · {result.hints_used} hint(s)
                </p>
              )}
            </div>
          );
        })}
      </div>

      {/* Hint button */}
      {!complete && current_step < total && (
        <button
          onClick={onHint}
          style={{ width: "100%", padding: "10px", borderRadius: 10, border: "1px solid #c9d4c4", background: "#f3f6f0", color: "#4f6758", cursor: "pointer", fontSize: 13, fontWeight: 600, transition: "background 140ms ease" }}
        >
          💡 Get Hint ({hint_level + 1}/3)
        </button>
      )}

      {complete && (
        <div style={{ padding: 14, borderRadius: 10, background: "#eef3ee", border: "1px solid #b8c9be", color: "#3d5c47", textAlign: "center", fontWeight: 600 }}>
          🎉 Workbook Complete!
        </div>
      )}
    </div>
  );
}
