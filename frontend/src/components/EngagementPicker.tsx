import { useEffect, useState } from "react";
import * as api from "../api/client";
import type { EngagementScenario } from "../types";

interface Props {
  subject: string;
  onSelect: (mode: "roleplay" | "debate", id: string) => void;
  onClose: () => void;
}

export default function EngagementPicker({ subject, onSelect, onClose }: Props) {
  const [tab, setTab] = useState<"roleplay" | "debate">("roleplay");
  const [scenarios, setScenarios] = useState<{ roleplay: EngagementScenario[]; debate: EngagementScenario[] }>({
    roleplay: [], debate: [],
  });

  useEffect(() => {
    api.listEngagementScenarios().then((data) => {
      setScenarios({
        roleplay: data.roleplay.filter((s: EngagementScenario) => s.subject === subject),
        debate: data.debate.filter((s: EngagementScenario) => s.subject === subject),
      });
    }).catch(() => {});
  }, [subject]);

  const items = scenarios[tab];

  return (
    <div style={{ position: "fixed", inset: 0, zIndex: 200, display: "flex", alignItems: "center", justifyContent: "center", background: "rgba(20,32,26,.5)", backdropFilter: "blur(4px)" }}>
      <div style={{ width: "min(520px, 92vw)", borderRadius: 20, background: "#fafaf6", border: "1px solid #e0e2da", boxShadow: "0 24px 64px rgba(0,0,0,.18)", overflow: "hidden" }}>
        {/* Header */}
        <div style={{ padding: "20px 24px 0", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div>
            <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#8b928d" }}>Engagement Mode</p>
            <h2 style={{ fontSize: 18, fontWeight: 700, color: "#1e2d24", marginTop: 2 }}>Choose a challenge</h2>
          </div>
          <button onClick={onClose} style={{ background: "none", border: "none", fontSize: 20, color: "#8b928d", cursor: "pointer", lineHeight: 1 }}>×</button>
        </div>

        {/* Tabs */}
        <div style={{ display: "flex", gap: 4, padding: "16px 24px 0" }}>
          {(["roleplay", "debate"] as const).map((t) => (
            <button key={t} onClick={() => setTab(t)} style={{
              padding: "7px 16px", borderRadius: 8, border: "none", fontSize: 12, fontWeight: 600, cursor: "pointer",
              background: tab === t ? "#2d493b" : "#eceee6", color: tab === t ? "white" : "#6b7870",
              transition: "background 140ms, color 140ms",
            }}>
              {t === "roleplay" ? "🏗️ Roleplay" : "⚔️ Debate"}
            </button>
          ))}
        </div>

        {/* Description */}
        <p style={{ padding: "10px 24px 0", fontSize: 12, color: "#8b928d", lineHeight: 1.5 }}>
          {tab === "roleplay"
            ? "The agent plays an engineering manager with real constraints. Design a system that satisfies them."
            : "The agent takes the opposing position and defends it. Convince it you're right."}
        </p>

        {/* Scenario list */}
        <div style={{ padding: "12px 24px 24px", display: "flex", flexDirection: "column", gap: 8, maxHeight: 320, overflowY: "auto" }}>
          {items.length === 0 && (
            <p style={{ fontSize: 13, color: "#9ba49d", textAlign: "center", padding: "24px 0" }}>No scenarios available for this subject.</p>
          )}
          {items.map((s) => (
            <button key={s.id} onClick={() => onSelect(tab, s.id)} style={{
              textAlign: "left", padding: "14px 16px", borderRadius: 12,
              border: "1px solid #e0e2da", background: "white", cursor: "pointer",
              transition: "border-color 140ms, box-shadow 140ms",
            }}
              onMouseEnter={(e) => { (e.currentTarget as HTMLButtonElement).style.borderColor = "#b8c9be"; (e.currentTarget as HTMLButtonElement).style.boxShadow = "0 4px 12px rgba(35,49,40,.08)"; }}
              onMouseLeave={(e) => { (e.currentTarget as HTMLButtonElement).style.borderColor = "#e0e2da"; (e.currentTarget as HTMLButtonElement).style.boxShadow = "none"; }}
            >
              <p style={{ fontSize: 13, fontWeight: 700, color: "#1e2d24" }}>{s.title}</p>
              <p style={{ fontSize: 11, color: "#8b928d", marginTop: 3 }}>
                {tab === "roleplay" ? `Role: ${s.role}` : `Debate: ${s.agent_position} vs ${subject}`}
              </p>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
