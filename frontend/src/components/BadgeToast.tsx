import { useEffect, useState } from "react";
import type { Badge } from "../types";

interface Props {
  badges: Badge[];
  onDone: () => void;
}

export default function BadgeToast({ badges, onDone }: Props) {
  const [idx, setIdx] = useState(0);
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    if (!visible) return;
    const t = setTimeout(() => {
      setVisible(false);
      setTimeout(() => {
        if (idx + 1 < badges.length) { setIdx((i) => i + 1); setVisible(true); }
        else onDone();
      }, 300);
    }, 3000);
    return () => clearTimeout(t);
  }, [idx, visible]);

  if (!badges[idx]) return null;
  const badge = badges[idx];

  return (
    <div style={{
      position: "fixed", bottom: 24, right: 24, zIndex: 999,
      display: "flex", alignItems: "center", gap: 12,
      padding: "14px 20px", borderRadius: 16,
      background: "#1e2d24", color: "white",
      boxShadow: "0 8px 32px rgba(0,0,0,.28)",
      opacity: visible ? 1 : 0,
      transform: visible ? "translateY(0)" : "translateY(12px)",
      transition: "opacity 280ms ease, transform 280ms ease",
      maxWidth: 320,
    }}>
      <span style={{ fontSize: 32, lineHeight: 1 }}>{badge.icon}</span>
      <div>
        <p style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#7fb89a", marginBottom: 2 }}>
          Badge Unlocked!
        </p>
        <p style={{ fontSize: 14, fontWeight: 700 }}>{badge.name}</p>
        <p style={{ fontSize: 11, color: "#9ecfb4", marginTop: 2 }}>{badge.description}</p>
      </div>
    </div>
  );
}
