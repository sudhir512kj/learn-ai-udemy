"""
Flashcard carousel UI — shared across DBMS and Networking assistants.

Scans agent response for embedded JSON flashcard data, stores in session state,
and renders a carousel with prev/next navigation.
"""

import json
import re
import streamlit as st


def _extract_flashcard_json(text: str) -> dict | None:
    """Extract flashcard JSON from text — handles JSON embedded in prose."""
    # Try full text first
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict) and "cards" in data:
            return data
    except (json.JSONDecodeError, ValueError):
        pass

    # Try to find JSON object anywhere in the text
    match = re.search(r"\{.*?\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict) and "cards" in data:
                return data
        except (json.JSONDecodeError, ValueError):
            pass

    return None


def render_flashcards(response: str, carousel_key: str = "fc") -> bool:
    """
    Scan response for flashcard JSON and render as a carousel.
    Returns True if flashcards were rendered, False otherwise.

    Args:
        response:     Full agent response string.
        carousel_key: Unique session state key prefix (use different keys per page).
    """
    data = _extract_flashcard_json(response)
    if not data:
        return False

    cards = data.get("cards", [])
    topic = data.get("topic", "Flashcards")
    if not cards:
        return False

    # Store cards in session state so navigation persists across reruns
    state_key = f"{carousel_key}_cards"
    idx_key = f"{carousel_key}_idx"

    if st.session_state.get(state_key) != cards:
        st.session_state[state_key] = cards
        st.session_state[idx_key] = 0

    idx = st.session_state.get(idx_key, 0)
    total = len(cards)
    card = cards[idx]

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown(f"### 🗂️ Flashcards — *{topic}*")

    # ── Progress bar ──────────────────────────────────────────────────────────
    st.progress((idx + 1) / total, text=f"Card {idx + 1} of {total}")

    # ── Card body ─────────────────────────────────────────────────────────────
    st.markdown(
        f"""
        <div style="
            background: linear-gradient(135deg, #1e3a5f, #2d6a9f);
            border-radius: 16px;
            padding: 32px 28px;
            margin: 8px 0 16px 0;
            min-height: 160px;
            display: flex;
            flex-direction: column;
            justify-content: center;
        ">
            <p style="color:#a8c8f0; font-size:12px; margin:0 0 8px 0; letter-spacing:1px; text-transform:uppercase;">
                Term
            </p>
            <p style="color:white; font-size:24px; font-weight:700; margin:0; line-height:1.3;">
                {card.get("term", "")}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_def, col_ex = st.columns(2)
    with col_def:
        st.markdown("**📖 Definition**")
        st.info(card.get("definition", ""))
    with col_ex:
        st.markdown("**💡 Example**")
        st.success(card.get("example", ""))

    # ── Navigation ────────────────────────────────────────────────────────────
    st.markdown("")
    col_prev, col_counter, col_next = st.columns([1, 2, 1])

    with col_prev:
        if st.button("← Prev", key=f"{carousel_key}_prev", disabled=(idx == 0), use_container_width=True):
            st.session_state[idx_key] = idx - 1
            st.rerun()

    with col_counter:
        dots = " ".join("🔵" if i == idx else "⚪" for i in range(total))
        st.markdown(f"<p style='text-align:center; margin-top:6px'>{dots}</p>", unsafe_allow_html=True)

    with col_next:
        if st.button("Next →", key=f"{carousel_key}_next", disabled=(idx == total - 1), use_container_width=True):
            st.session_state[idx_key] = idx + 1
            st.rerun()

    return True
