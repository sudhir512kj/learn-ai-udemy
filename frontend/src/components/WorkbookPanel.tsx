import type { WorkbookState } from "../types";

interface Props {
  state: WorkbookState | null;
  onHint: () => void;
}

export default function WorkbookPanel({ state, onHint }: Props) {
  if (!state?.workbook) {
    return (
      <div style={{ padding: 20, color: "#64748b", fontSize: 13 }}>
        <p>No active workbook.</p>
        <p style={{ marginTop: 8 }}>Ask the agent to create one, e.g.<br /><em>"Create a workbook on SQL joins"</em></p>
      </div>
    );
  }

  const { workbook, current_step, hint_level, step_results } = state;
  const total = workbook.steps.length;
  const complete = current_step >= total;

  return (
    <div style={{ padding: 16, fontSize: 13 }}>
      <p style={{ color: "#94a3b8", marginBottom: 4 }}>Topic</p>
      <p style={{ color: "white", fontWeight: 600, marginBottom: 16 }}>{workbook.topic}</p>

      {/* Progress bar */}
      <div style={{ background: "#1e293b", borderRadius: 4, height: 6, marginBottom: 16 }}>
        <div
          style={{
            background: "#3b82f6",
            height: "100%",
            borderRadius: 4,
            width: `${(Math.min(current_step, total) / total) * 100}%`,
            transition: "width 0.4s",
          }}
        />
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
                padding: "10px 12px",
                borderRadius: 8,
                background: isCurrent ? "#1e3a5f" : "#0f172a",
                border: `1px solid ${isCurrent ? "#3b82f6" : "#1e293b"}`,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ fontSize: 16 }}>
                  {result ? (result.correct ? "✅" : "❌") : isCurrent ? "🔵" : "⬜"}
                </span>
                <span style={{ color: isCurrent ? "white" : "#64748b", fontWeight: isCurrent ? 600 : 400 }}>
                  Step {i + 1}
                </span>
                {step.query_type && (
                  <span style={{ marginLeft: "auto", color: "#475569", fontSize: 11 }}>
                    {step.query_type}
                  </span>
                )}
              </div>
              {isCurrent && (
                <p style={{ color: "#93c5fd", margin: "8px 0 0", lineHeight: 1.4 }}>
                  {step.problem}
                </p>
              )}
              {result && (
                <p style={{ color: "#475569", margin: "4px 0 0", fontSize: 11 }}>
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
          style={{
            width: "100%",
            padding: "10px",
            borderRadius: 8,
            border: "1px solid #854d0e",
            background: "#1c1008",
            color: "#fbbf24",
            cursor: "pointer",
            fontSize: 13,
            fontWeight: 500,
          }}
        >
          💡 Get Hint ({hint_level + 1}/3)
        </button>
      )}

      {complete && (
        <div
          style={{
            padding: 12,
            borderRadius: 8,
            background: "#14532d",
            border: "1px solid #166534",
            color: "#86efac",
            textAlign: "center",
          }}
        >
          🎉 Workbook Complete!
        </div>
      )}
    </div>
  );
}
