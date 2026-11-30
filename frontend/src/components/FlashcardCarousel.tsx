import { useState } from "react";
import type { FlashcardData } from "../types";

interface Props {
  data: FlashcardData;
}

export default function FlashcardCarousel({ data }: Props) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const { cards, topic } = data;
  const card = cards[index];

  function goTo(i: number) {
    setIndex(i);
    setFlipped(false);
  }

  return (
    <div style={{ maxWidth: 520, margin: "0 auto" }}>
      <p style={{ color: "#888", fontSize: 13, marginBottom: 12 }}>
        🗂️ Flashcards — <strong>{topic}</strong>
      </p>

      {/* Progress */}
      <div style={{ display: "flex", gap: 6, marginBottom: 16 }}>
        {cards.map((_, i) => (
          <div
            key={i}
            onClick={() => goTo(i)}
            style={{
              flex: 1,
              height: 4,
              borderRadius: 2,
              background: i === index ? "#3b82f6" : "#334155",
              cursor: "pointer",
              transition: "background 0.2s",
            }}
          />
        ))}
      </div>

      {/* Flip card */}
      <div
        onClick={() => setFlipped((f) => !f)}
        style={{
          perspective: 1000,
          height: 200,
          cursor: "pointer",
          marginBottom: 16,
        }}
      >
        <div
          style={{
            position: "relative",
            width: "100%",
            height: "100%",
            transformStyle: "preserve-3d",
            transition: "transform 0.5s",
            transform: flipped ? "rotateY(180deg)" : "rotateY(0deg)",
          }}
        >
          {/* Front — Term */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backfaceVisibility: "hidden",
              background: "linear-gradient(135deg, #1e3a5f, #2d6a9f)",
              borderRadius: 16,
              padding: "28px 24px",
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
            }}
          >
            <p style={{ color: "#93c5fd", fontSize: 11, letterSpacing: 1, textTransform: "uppercase", margin: "0 0 8px" }}>
              Card {index + 1} of {cards.length} · click to flip
            </p>
            <p style={{ color: "white", fontSize: 22, fontWeight: 700, margin: 0, lineHeight: 1.3 }}>
              {card.term}
            </p>
          </div>

          {/* Back — Definition + Example */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backfaceVisibility: "hidden",
              background: "linear-gradient(135deg, #14532d, #166534)",
              borderRadius: 16,
              padding: "20px 24px",
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              transform: "rotateY(180deg)",
            }}
          >
            <div>
              <p style={{ color: "#86efac", fontSize: 11, letterSpacing: 1, textTransform: "uppercase", margin: "0 0 6px" }}>
                Definition
              </p>
              <p style={{ color: "white", fontSize: 14, margin: 0, lineHeight: 1.5 }}>
                {card.definition}
              </p>
            </div>
            <div style={{ borderTop: "1px solid rgba(255,255,255,0.15)", paddingTop: 10 }}>
              <p style={{ color: "#86efac", fontSize: 11, letterSpacing: 1, textTransform: "uppercase", margin: "0 0 4px" }}>
                Example
              </p>
              <p style={{ color: "#d1fae5", fontSize: 13, margin: 0, fontStyle: "italic" }}>
                {card.example}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <button
          onClick={() => goTo(index - 1)}
          disabled={index === 0}
          style={{
            padding: "8px 20px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: index === 0 ? "#1e293b" : "#334155",
            color: index === 0 ? "#475569" : "white",
            cursor: index === 0 ? "not-allowed" : "pointer",
            fontSize: 14,
          }}
        >
          ← Prev
        </button>

        <div style={{ flex: 1, textAlign: "center", fontSize: 13, color: "#64748b" }}>
          {index + 1} / {cards.length}
        </div>

        <button
          onClick={() => goTo(index + 1)}
          disabled={index === cards.length - 1}
          style={{
            padding: "8px 20px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: index === cards.length - 1 ? "#1e293b" : "#3b82f6",
            color: index === cards.length - 1 ? "#475569" : "white",
            cursor: index === cards.length - 1 ? "not-allowed" : "pointer",
            fontSize: 14,
          }}
        >
          Next →
        </button>
      </div>
    </div>
  );
}
