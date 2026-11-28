import re
import streamlit as st


def is_sql_submission(text: str) -> bool:
    """Detect if the user message is a SQL query and there is an active workbook in progress."""
    workbook = st.session_state.get("active_workbook")
    if not workbook:
        return False
    step_index = st.session_state.get("current_step", 0)
    if step_index >= len(workbook["steps"]):
        return False
    return bool(re.search(r"\b(SELECT|INSERT|UPDATE|DELETE|WITH)\b", text.strip(), re.IGNORECASE))


def is_hint_request(text: str) -> bool:
    return bool(re.search(r"\b(hint|clue|help me|stuck|don.t know)\b", text.strip(), re.IGNORECASE))
