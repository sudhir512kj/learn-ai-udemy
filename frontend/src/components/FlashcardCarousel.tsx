import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import type { FlashcardData } from "../types";
import "./FlashcardCarousel.css";

interface Props {
  data: FlashcardData;
}

export default function FlashcardCarousel({ data }: Props) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [direction, setDirection] = useState(0);
  const { cards, topic } = data;
  const card = cards[index];

  function goTo(i: number) {
    setDirection(i > index ? 1 : -1);
    setIndex(i);
    setFlipped(false);
  }

  return (
    <div style={{ maxWidth: 520, width: "100%" }}>
      {/* Header */}
      <p style={{ color: "#94a3b8", fontSize: 13, marginBottom: 12 }}>
        🗂️ Flashcards — <strong style={{ color: "white" }}>{topic}</strong>
      </p>

      {/* Progress dots */}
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

      {/* Animated card slide + flip */}
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={index}
          initial={{ x: direction * 60, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: direction * -60, opacity: 0 }}
          transition={{ duration: 0.25, ease: "easeInOut" }}
        >
          <div
            className="fc-scene"
            onClick={() => setFlipped((f) => !f)}
          >
            <div className={`fc-card ${flipped ? "flipped" : ""}`}>
              {/* Front */}
              <div className="fc-face fc-front">
                <p className="fc-label" style={{ color: "#93c5fd" }}>
                  Card {index + 1} of {cards.length}
                </p>
                <p className="fc-term">{card.term}</p>
                <p className="fc-hint">click to flip ↩</p>
              </div>

              {/* Back */}
              <div className="fc-face fc-back">
                <div>
                  <p className="fc-label" style={{ color: "#86efac" }}>Definition</p>
                  <p className="fc-definition">{card.definition}</p>
                </div>
                <div className="fc-example-block">
                  <p className="fc-label" style={{ color: "#86efac" }}>Example</p>
                  <p className="fc-example">{card.example}</p>
                </div>
              </div>
            </div>
          </div>
        </motion.div>
      </AnimatePresence>

      {/* Navigation */}
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <button
          onClick={() => goTo(index - 1)}
          disabled={index === 0}
          style={{
            padding: "8px 20px",
            borderRadius: 8,
            border: "1px solid #334155",
            background: index === 0 ? "#0f172a" : "#334155",
            color: index === 0 ? "#475569" : "white",
            cursor: index === 0 ? "not-allowed" : "pointer",
            fontSize: 14,
            transition: "background 0.2s",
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
            border: "none",
            background: index === cards.length - 1 ? "#0f172a" : "#3b82f6",
            color: index === cards.length - 1 ? "#475569" : "white",
            cursor: index === cards.length - 1 ? "not-allowed" : "pointer",
            fontSize: 14,
            transition: "background 0.2s",
          }}
        >
          Next →
        </button>
      </div>
    </div>
  );
}
