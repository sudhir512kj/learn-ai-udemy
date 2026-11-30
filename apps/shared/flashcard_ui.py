"""
Flashcard UI renderer — shared across DBMS and Networking assistants.
Uses pure Streamlit components (no HTML/JS) for reliable rendering.
"""

import json
import re
import streamlit as st


def render_flashcards(response: str) -> bool:
    """
    Try to parse response as flashcard JSON and render interactive cards.
    Returns True if rendered as flashcards, False if plain text.
    """
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", response.strip())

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

    st.markdown(f"🗂️ **Flashcards — {topic}**")
    st.caption("Expand each card to see the definition and example.")

    for i, card in enumerate(cards):
        term = card.get("term", "")
        definition = card.get("definition", "")
        example = card.get("example", "")
        with st.expander(f"**Card {i + 1} — {term}**"):
            st.markdown(f"**Definition**")
            st.info(definition)
            st.markdown(f"**Example**")
            st.success(example)

    return True
