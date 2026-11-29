"""
Networking AI Learning Assistant
----------------------------------
Usage (standalone):  streamlit run apps/pages/2_Networking_Assistant.py
Usage (multi-page):  streamlit run apps/home.py  (appears in sidebar automatically)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))  # noqa: E402

import uuid  # noqa: E402
import traceback  # noqa: E402
import streamlit as st  # noqa: E402
from langchain_core.messages import HumanMessage, AIMessage  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from apps.networking_assistant.agent import invoke_agent  # noqa: E402

load_dotenv()

st.set_page_config(page_title="Networking Assistant", page_icon="🌐", layout="wide")

_SESSION_KEYS = ["messages", "thread_id"]


def _default_session(name: str) -> dict:
    return {"messages": [], "thread_id": f"net-{name}-{uuid.uuid4().hex[:8]}"}


def _load_session(name: str) -> None:
    data = st.session_state.sessions[name]
    for key in _SESSION_KEYS:
        if key in data:
            st.session_state[key] = data[key]
        else:
            st.session_state.pop(key, None)


def _save_session(name: str) -> None:
    st.session_state.sessions[name] = {
        key: st.session_state[key] for key in _SESSION_KEYS if key in st.session_state
    }


def _switch_session(name: str) -> None:
    _save_session(st.session_state.net_active_session)
    st.session_state.net_active_session = name
    _load_session(name)


def _new_session() -> None:
    n = len(st.session_state.sessions) + 1
    name = f"Session {n}"
    while name in st.session_state.sessions:
        n += 1
        name = f"Session {n}"
    st.session_state.sessions[name] = _default_session(name)
    _switch_session(name)


# ── Bootstrap ─────────────────────────────────────────────────────────────────
# Use net_* prefixed keys to avoid collision with DBMS session state
if "net_sessions" not in st.session_state:
    st.session_state.net_sessions = {"Session 1": _default_session("Session 1")}
    st.session_state.sessions = st.session_state.net_sessions  # alias for helpers
if "net_active_session" not in st.session_state:
    st.session_state.net_active_session = "Session 1"
    _load_session("Session 1")
if "messages" not in st.session_state:
    st.session_state.messages = []
if "thread_id" not in st.session_state:
    st.session_state.thread_id = st.session_state.net_sessions["Session 1"]["thread_id"]

# Keep sessions alias in sync
st.session_state.sessions = st.session_state.net_sessions

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🌐 Networking Assistant")
    st.subheader("💬 Sessions")
    session_names = list(st.session_state.net_sessions.keys())
    selected = st.selectbox(
        "Active session",
        session_names,
        index=session_names.index(st.session_state.net_active_session),
        label_visibility="collapsed",
    )
    if selected != st.session_state.net_active_session:
        _switch_session(selected)
        st.rerun()
    st.button("➕ New Session", on_click=_new_session, use_container_width=True)

# ── Main Chat ─────────────────────────────────────────────────────────────────
st.title("🌐 Networking Learning Assistant")
st.caption("Your AI tutor for Computer Networking — ask about protocols, OSI model, TCP/IP, routing, and more!")
st.divider()

for msg in st.session_state.messages:
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        st.markdown(msg.content)

if not st.session_state.messages:
    st.markdown("**Try asking:**")
    cols = st.columns(3)
    starters = [
        "Explain the OSI model layers",
        "What is the difference between TCP and UDP?",
        "Generate a quiz on subnetting",
    ]
    for col, prompt in zip(cols, starters):
        if col.button(prompt, use_container_width=True):
            st.session_state.pending_input = prompt
            st.rerun()

user_input = st.chat_input("Ask anything about networking...")
if "pending_input" in st.session_state:
    user_input = st.session_state.pop("pending_input")

if user_input:
    st.session_state.messages.append(HumanMessage(content=user_input))
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.spinner("Thinking..."):
        try:
            response = invoke_agent(user_input, st.session_state.thread_id)
        except StopIteration:
            response = "⚠️ I wasn't able to generate a response. Please try rephrasing your question."
        except Exception as e:
            print(traceback.format_exc())
            response = f"⚠️ Something went wrong:\n```\n{str(e)}\n```"
            st.exception(e)

    with st.chat_message("assistant"):
        st.markdown(response)
    st.session_state.messages.append(AIMessage(content=response))
    _save_session(st.session_state.net_active_session)
    st.rerun()
