"""
Routing helpers for the networking UI layer.
"""

import re
import streamlit as st

_HINT_PHRASES = re.compile(
    r"\b(hint|clue|help me|stuck|don'?t know|no idea|give me a hint|show hint)\b",
    re.IGNORECASE,
)

# Short inputs that are clearly not workbook answers (questions, greetings, commands)
_QUESTION_PATTERN = re.compile(
    r"^\s*(what|how|why|when|where|who|explain|describe|tell me|can you|could you|is |are |does |do )\b",
    re.IGNORECASE,
)


def is_workbook_answer(user_input: str) -> bool:
    """
    Return True if there is an active workbook step and the input looks like
    a free-text answer submission rather than a question or command.
    """
    workbook = st.session_state.get("net_active_workbook")
    if not workbook:
        return False
    step_index = st.session_state.get("net_current_step", 0)
    if step_index >= len(workbook["steps"]):
        return False
    # Don't treat short inputs or questions as answer submissions
    if len(user_input.strip()) < 15:
        return False
    if _QUESTION_PATTERN.match(user_input.strip()):
        return False
    return True


def is_hint_request(user_input: str) -> bool:
    """Return True if the user is asking for a hint on the current workbook step."""
    workbook = st.session_state.get("net_active_workbook")
    if not workbook:
        return False
    step_index = st.session_state.get("net_current_step", 0)
    if step_index >= len(workbook["steps"]):
        return False
    return bool(_HINT_PHRASES.search(user_input))
