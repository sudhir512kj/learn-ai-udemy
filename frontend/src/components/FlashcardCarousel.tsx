import { useState } from "react";
import type { FlashcardData } from "../types";

interface Props {
  data: FlashcardData;
  color?: string;
}

function EditIcon() {
  return (
    <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" />
    </svg>
  );
}

export default function FlashcardCarousel({ data, color = "#358080" }: Props) {
  const [flipped, setFlipped] = useState<number[]>([]);

  function toggle(i: number) {
    setFlipped((cur) => cur.includes(i) ? cur.filter((x) => x !== i) : [...cur, i]);
  }

  return (
    <div style={{ marginTop: 20 }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 14 }}>
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "#7d867f" }}>
          {data.cards.length} study cards
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 11, color: "#929994" }}>
          <EditIcon /> Click a card to flip
        </span>
      </div>

      {/* 2-col grid */}
      <div className="flashcard-grid">
        {data.cards.map((card, i) => (
          <div
            key={i}
            role="button"
            tabIndex={0}
            className={`flashcard${flipped.includes(i) ? " is-flipped" : ""}`}
            onClick={() => toggle(i)}
            onKeyDown={(e) => e.key === "Enter" && toggle(i)}
            aria-pressed={flipped.includes(i)}
          >
            <div className="flashcard-inner">

              {/* FRONT */}
              <div className="flashcard-face flashcard-front">
                {/* Badge row */}
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12, flexShrink: 0 }}>
                  <span style={{
                    borderRadius: 9999, padding: "4px 10px",
                    fontSize: 10, fontWeight: 700, letterSpacing: "0.1em", textTransform: "uppercase",
                    background: "#e8f0ed", color: "#3d6b5e",
                  }}>
                    Term {i + 1}
                  </span>
                  <span style={{ color: "#c0c8c2" }}><EditIcon /></span>
                </div>

                {/* Term — vertically centered in remaining space */}
                <div style={{ flex: 1, display: "flex", alignItems: "center" }}>
                  <strong className="font-display" style={{
                    fontSize: 20, fontWeight: 700, lineHeight: 1.3,
                    letterSpacing: "-0.02em", color: "#1e2d25",
                  }}>
                    {card.term}
                  </strong>
                </div>

                {/* Hint */}
                <div style={{ fontSize: 11, color: "#9ba39d", flexShrink: 0 }}>
                  Tap to reveal answer
                </div>
              </div>

              {/* BACK */}
              <div className="flashcard-face flashcard-back">
                {/* Answer label */}
                <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color, marginBottom: 10, flexShrink: 0 }}>
                  Answer
                </div>

                {/* Definition — scrollable if too long */}
                <div style={{ flex: 1, overflowY: "auto" }}>
                  <strong style={{ fontSize: 13, lineHeight: 1.6, color: "#1e2d25" }}>
                    {card.definition}
                  </strong>
                  {card.example && (
                    <div style={{
                      marginTop: 10, borderTop: "1px solid #dce4dc", paddingTop: 10,
                      fontSize: 12, lineHeight: 1.55, color: "#5e6e65",
                    }}>
                      {card.example}
                    </div>
                  )}
                </div>
              </div>

            </div>
          </div>
        ))}
      </div>

      {/* Progress bar */}
      <div style={{ marginTop: 14, display: "flex", alignItems: "center", gap: 10, fontSize: 11, color: "#8c948e" }}>
        <span style={{ fontWeight: 600, color: "#4d6b5a", whiteSpace: "nowrap" }}>
          {flipped.length}/{data.cards.length} reviewed
        </span>
        <div style={{ height: 4, flex: 1, overflow: "hidden", borderRadius: 9999, background: "#e2e5de" }}>
          <div style={{
            height: "100%", borderRadius: 9999, background: "#5a8070",
            transition: "width 300ms ease",
            width: `${(flipped.length / data.cards.length) * 100}%`,
          }} />
        </div>
      </div>
    </div>
  );
}
