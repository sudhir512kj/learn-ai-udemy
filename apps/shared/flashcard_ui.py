"""
Flashcard UI renderer — shared across DBMS and Networking assistants.

Detects flashcard JSON in agent responses and renders interactive flip cards.
Falls back to st.markdown for plain-text responses.
"""

import json
import re
import streamlit as st


_FLASHCARD_CSS = """
<style>
.fc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
    margin: 12px 0;
}
.fc {
    perspective: 1000px;
    height: 200px;
    cursor: pointer;
}
.fc-inner {
    position: relative;
    width: 100%;
    height: 100%;
    transition: transform 0.55s;
    transform-style: preserve-3d;
}
.fc.flipped .fc-inner {
    transform: rotateY(180deg);
}
.fc-front, .fc-back {
    position: absolute;
    width: 100%;
    height: 100%;
    backface-visibility: hidden;
    border-radius: 12px;
    padding: 20px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    justify-content: center;
}
.fc-front {
    background: linear-gradient(135deg, #1e3a5f, #2d6a9f);
    color: white;
    border: 1px solid #2d6a9f;
}
.fc-back {
    background: linear-gradient(135deg, #1a4731, #2d7a4f);
    color: white;
    transform: rotateY(180deg);
    border: 1px solid #2d7a4f;
}
.fc-num {
    font-size: 11px;
    opacity: 0.6;
    margin-bottom: 8px;
    text-transform: uppercase;
    letter-spacing: 1px;
}
.fc-term {
    font-size: 18px;
    font-weight: 700;
    line-height: 1.3;
}
.fc-flip-hint {
    font-size: 11px;
    opacity: 0.5;
    margin-top: 12px;
    text-align: right;
}
.fc-def {
    font-size: 13px;
    line-height: 1.5;
    margin-bottom: 8px;
}
.fc-example {
    font-size: 12px;
    opacity: 0.8;
    font-style: italic;
    border-top: 1px solid rgba(255,255,255,0.2);
    padding-top: 8px;
    margin-top: auto;
}
.fc-topic {
    font-size: 13px;
    color: #888;
    margin-bottom: 8px;
}
</style>
"""

_FLASHCARD_JS = """
<script>
function flipCard(el) {
    el.classList.toggle('flipped');
}
</script>
"""


def _build_card_html(index: int, card: dict) -> str:
    term = card.get("term", "")
    definition = card.get("definition", "")
    example = card.get("example", "")
    return f"""
<div class="fc" onclick="flipCard(this)">
  <div class="fc-inner">
    <div class="fc-front">
      <div class="fc-num">Card {index + 1}</div>
      <div class="fc-term">{term}</div>
      <div class="fc-flip-hint">tap to flip ↩</div>
    </div>
    <div class="fc-back">
      <div class="fc-def">{definition}</div>
      <div class="fc-example">💡 {example}</div>
    </div>
  </div>
</div>
"""


def render_flashcards(response: str) -> bool:
    """
    Try to parse response as flashcard JSON and render interactive cards.
    Returns True if rendered as flashcards, False if it's plain text.
    """
    text = response.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)

    try:
        data = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return False

    if not isinstance(data, dict) or "cards" not in data:
        return False

    cards = data.get("cards", [])
    topic = data.get("topic", "")

    if not cards:
        return False

    cards_html = "".join(_build_card_html(i, c) for i, c in enumerate(cards))
    full_html = f"""
{_FLASHCARD_CSS}
{_FLASHCARD_JS}
<div class="fc-topic">🗂️ Flashcards — <strong>{topic}</strong></div>
<div class="fc-grid">
{cards_html}
</div>
<p style="font-size:12px; color:#888; margin-top:8px;">Click any card to flip between term and definition.</p>
"""
    st.components.v1.html(full_html, height=len(cards) * 110 + 120, scrolling=False)
    return True
