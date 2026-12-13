import { useState } from "react";
import type { FlashcardData } from "../types";

interface Props {
  data: FlashcardData;
  color?: string;
}

function EditIcon() {
  return <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 20h9" /><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z" /></svg>;
}

export default function FlashcardCarousel({ data, color = "#d85835" }: Props) {
  const [flipped, setFlipped] = useState<number[]>([]);

  function toggle(index: number) {
    setFlipped((cur) => cur.includes(index) ? cur.filter((i) => i !== index) : [...cur, index]);
  }

  return (
    <div style={{ marginTop: 4 }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
        <span style={{ fontSize: 10, fontWeight: 700, letterSpacing: "0.15em", textTransform: "uppercase", color: "#7d867f" }}>
          {data.cards.length} study cards · {data.topic}
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10, color: "#929994" }}>
          <EditIcon /> Click a card to flip
        </span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: 12 }}>
        {data.cards.map((card, index) => {
          const isFlipped = flipped.includes(index);
          return (
            <button
              key={card.term}
              type="button"
              className={`flashcard${isFlipped ? " is-flipped" : ""}`}
              onClick={() => toggle(index)}
              aria-pressed={isFlipped}
              aria-label={`${card.term}. ${isFlipped ? "Showing answer" : "Show answer"}`}
            >
              <span className="flashcard-inner">
                <span className="flashcard-face flashcard-front">
                  <span style={{ marginBottom: "auto", display: "flex", width: "100%", alignItems: "center", justifyContent: "space-between" }}>
                    <span style={{ borderRadius: 9999, padding: "4px 8px", fontSize: 9, fontWeight: 700, letterSpacing: "0.12em", textTransform: "uppercase", background: `${color}18`, color }}>
                      Term {index + 1}
                    </span>
                    <span style={{ color: "#a0a6a1" }}><EditIcon /></span>
                  </span>
                  <strong className="font-display" style={{ fontSize: 18, fontWeight: 400, lineHeight: 1.3, letterSpacing: "-0.02em", color: "#2d3931" }}>
                    {card.term}
                  </strong>
                  <span style={{ marginTop: "auto", fontSize: 10, color: "#969c97" }}>Tap to reveal answer</span>
                </span>
                <span className="flashcard-face flashcard-back" style={{ borderColor: `${color}45` }}>
                  <span style={{ marginBottom: 8, fontSize: 9, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color }}>Answer</span>
                  <strong style={{ fontSize: 13, lineHeight: 1.55, color: "#2d3931" }}>{card.definition}</strong>
                  {card.example && (
                    <span style={{ marginTop: 12, borderTop: "1px solid #e3e4dc", paddingTop: 12, fontSize: 11, lineHeight: 1.55, color: "#68716b" }}>
                      {card.example}
                    </span>
                  )}
                </span>
              </span>
            </button>
          );
        })}
      </div>

      <div style={{ marginTop: 12, display: "flex", alignItems: "center", gap: 8, fontSize: 10, color: "#8c948e" }}>
        <span style={{ fontWeight: 600, color: "#58675d" }}>{flipped.length}/{data.cards.length} reviewed</span>
        <span style={{ height: 4, flex: 1, overflow: "hidden", borderRadius: 9999, background: "#e7e8e1" }}>
          <span style={{ display: "block", height: "100%", borderRadius: 9999, background: "#6c8474", transition: "width 300ms ease", width: `${(flipped.length / data.cards.length) * 100}%` }} />
        </span>
      </div>
    </div>
  );
}
