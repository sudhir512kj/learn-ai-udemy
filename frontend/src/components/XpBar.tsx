import type { Progress } from "../types";

const LEVEL_THRESHOLDS = [0, 50, 150, 300, 500, 750, 1050, 1400, 1800, 2250, 2750];

function xpForLevel(level: number) { return LEVEL_THRESHOLDS[Math.min(level - 1, LEVEL_THRESHOLDS.length - 1)]; }
function xpForNextLevel(level: number) { return LEVEL_THRESHOLDS[Math.min(level, LEVEL_THRESHOLDS.length - 1)]; }

interface Props {
  progress: Progress;
  compact?: boolean;
}

export default function XpBar({ progress, compact = false }: Props) {
  const { xp, level, badges } = progress;
  const current = xpForLevel(level);
  const next = xpForNextLevel(level);
  const pct = next > current ? Math.min(((xp - current) / (next - current)) * 100, 100) : 100;
  const maxLevel = level >= LEVEL_THRESHOLDS.length;

  if (compact) {
    return (
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <span style={{ fontSize: 11, fontWeight: 700, color: "#2d493b", background: "#d4ede0", borderRadius: 6, padding: "2px 7px" }}>
          Lv {level}
        </span>
        <div style={{ flex: 1, height: 5, borderRadius: 9999, background: "#e4e6de", overflow: "hidden", minWidth: 60 }}>
          <div style={{ height: "100%", borderRadius: 9999, background: "#4a9b6f", width: `${pct}%`, transition: "width 600ms ease" }} />
        </div>
        <span style={{ fontSize: 10, color: "#8b928d", whiteSpace: "nowrap" }}>{xp} XP</span>
        {badges.length > 0 && (
          <span style={{ fontSize: 11 }} title={`${badges.length} badge${badges.length !== 1 ? "s" : ""}`}>
            {badges[badges.length - 1].icon}
          </span>
        )}
      </div>
    );
  }

  return (
    <div style={{ padding: "12px 16px", borderRadius: 12, border: "1px solid #e0e2da", background: "#fafaf6" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ fontSize: 12, fontWeight: 700, color: "white", background: "#2d493b", borderRadius: 8, padding: "3px 9px" }}>
            Level {level}
          </span>
          <span style={{ fontSize: 12, color: "#6b7870" }}>{xp} XP</span>
        </div>
        {!maxLevel && (
          <span style={{ fontSize: 11, color: "#9ba49d" }}>{next - xp} XP to Level {level + 1}</span>
        )}
      </div>
      <div style={{ height: 7, borderRadius: 9999, background: "#e4e6de", overflow: "hidden" }}>
        <div style={{ height: "100%", borderRadius: 9999, background: "linear-gradient(90deg, #3d8b5e, #4ab87a)", width: `${pct}%`, transition: "width 600ms ease" }} />
      </div>
      {badges.length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
          {badges.map((b) => (
            <span key={b.id} title={b.description} style={{ fontSize: 18, cursor: "default" }}>{b.icon}</span>
          ))}
        </div>
      )}
    </div>
  );
}
