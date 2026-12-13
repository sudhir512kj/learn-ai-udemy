"""
API-compatible agent invoker.
Patches st.session_state with a thread-scoped proxy so tools like
create_workbook and create_networking_workbook can write to session state.
"""

import streamlit as st
from apps.api import session_store
from apps.api.evaluators import _SessionProxy


def _with_session(thread_id: str, fn, *args, **kwargs):
    original = st.session_state
    st.session_state = _SessionProxy(thread_id)
    try:
        return fn(*args, **kwargs)
    finally:
        st.session_state = original


def invoke_dbms_agent(thread_id: str, message: str) -> tuple[str, str | None]:
    from apps.dbms_assistant.agent import invoke_agent
    session_store.update(thread_id, {"thread_id": thread_id, "subject": "dbms"})
    return _with_session(thread_id, invoke_agent, message, thread_id)


def invoke_networking_agent(thread_id: str, message: str) -> tuple[str, None]:
    from apps.networking_assistant.agent import invoke_agent
    session_store.update(thread_id, {"thread_id": thread_id, "subject": "networking"})
    result = _with_session(thread_id, invoke_agent, message, thread_id)
    # networking agent returns (response,) not (response, pending)
    if isinstance(result, tuple):
        return result[0], None
    return result, None


def notify_dbms_approval(thread_id: str, result_message: str) -> None:
    from apps.dbms_assistant.agent import notify_agent_approval
    _with_session(thread_id, notify_agent_approval, result_message, thread_id)
