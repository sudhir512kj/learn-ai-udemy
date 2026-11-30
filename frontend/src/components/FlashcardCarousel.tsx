import { useState } from "react";
import { motion, AnimatePresence, useMotionValue, useTransform } from "framer-motion";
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

  const dragX = useMotionValue(0);
  const cardRotate = useTransform(dragX, [-150, 150], [-12, 12]);
  const cardOpacity = useTransform(dragX, [-150, 0, 150], [0.5, 1, 0.5]);

  function goTo(i: number) {
    if (i < 0 || i >= cards.length) return;
    setDirection(i > index ? 1 : -1);
    setFlipped(false);
    setIndex(i);
  }

  function handleDragEnd(_: any, info: { offset: { x: number } }) {
    if (info.offset.x < -60) goTo(index + 1);
    else if (info.offset.x > 60) goTo(index - 1);
    dragX.set(0);
  }

  return (
    <div className="flashcards-wrapper">
      <p className="flashcards-topic">
        🗂️ Flashcards — <strong>{topic}</strong>
      </p>

      {/* Stacked card area */}
      <div className="flashcards-stack">
        {/* Ghost cards (depth effect) */}
        <div className="fc-ghost" />
        <div className="fc-ghost" />

        {/* Active card with slide transition */}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={index}
            className="fc-scene"
            initial={{ x: direction * 80, opacity: 0, scale: 0.95 }}
            animate={{ x: 0, opacity: 1, scale: 1 }}
            exit={{ x: direction * -80, opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.28, ease: "easeInOut" }}
            style={{ rotate: cardRotate, opacity: cardOpacity }}
            drag="x"
            dragConstraints={{ left: 0, right: 0 }}
            dragElastic={0.15}
            onDragEnd={handleDragEnd}
            onClick={() => setFlipped((f) => !f)}
          >
            <div className={`fc-card ${flipped ? "flipped" : ""}`}>
              {/* Front */}
              <div className="fc-face fc-front">
                <p className="fc-counter">Card {index + 1} of {cards.length}</p>
                <p className="fc-term">{card.term}</p>
                <p className="fc-hint">tap to flip · drag to navigate</p>
              </div>

              {/* Back */}
              <div className="fc-face fc-back">
                <div>
                  <p className="fc-def-label">Definition</p>
                  <p className="fc-definition">{card.definition}</p>
                </div>
                <div className="fc-example-block">
                  <p className="fc-def-label">Example</p>
                  <p className="fc-example">{card.example}</p>
                </div>
              </div>
            </div>
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Progress dots */}
      <div className="fc-dots">
        {cards.map((_, i) => (
          <button
            key={i}
            className={`fc-dot ${i === index ? "active" : ""}`}
            onClick={() => goTo(i)}
          />
        ))}
      </div>

      {/* Nav buttons */}
      <div className="fc-nav">
        <button onClick={() => goTo(index - 1)} disabled={index === 0}>
          ← Prev
        </button>
        <span className="fc-nav-count">{index + 1} / {cards.length}</span>
        <button
          className="fc-nav-next"
          onClick={() => goTo(index + 1)}
          disabled={index === cards.length - 1}
        >
          Next →
        </button>
      </div>
    </div>
  );
}
