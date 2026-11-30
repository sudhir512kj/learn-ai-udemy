"""
Networking AI Learning Assistant
----------------------------------
Usage (standalone):  streamlit run apps/pages/2_Networking_Assistant.py
Usage (multi-page):  streamlit run apps/home.py  (appears in sidebar automatically)
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))  # noqa: E402

import json  # noqa: E402
import uuid  # noqa: E402
import traceback  # noqa: E402
import streamlit as st  # noqa: E402
from langchain_core.messages import HumanMessage, AIMessage  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from apps.networking_assistant.agent import invoke_agent  # noqa: E402
from apps.networking_assistant.evaluator import evaluate_networking_answer, track_learning_progress  # noqa: E402
from apps.networking_assistant.routing import is_workbook_answer, is_hint_request  # noqa: E402
from apps.shared.flashcard_ui import render_flashcards  # noqa: E402

load_dotenv()

st.set_page_config(page_title="Networking Assistant", page_icon="🌐", layout="wide")

# All keys prefixed with net_ to avoid collision with DBMS session state
_SESSION_KEYS = [
    "net_messages", "net_thread_id",
    "net_active_workbook", "net_current_step",
    "net_hint_level", "net_attempts", "net_step_results",
]


def _default_session(name: str) -> dict:
    return {"net_messages": [], "net_thread_id": f"net-{name}-{uuid.uuid4().hex[:8]}"}


def _load_session(name: str) -> None:
    data = st.session_state.net_sessions[name]
    for key in _SESSION_KEYS:
        if key in data:
            st.session_state[key] = data[key]
        else:
            st.session_state.pop(key, None)


def _save_session(name: str) -> None:
    st.session_state.net_sessions[name] = {
        key: st.session_state[key] for key in _SESSION_KEYS if key in st.session_state
    }


def _switch_session(name: str) -> None:
    _save_session(st.session_state.net_active_session)
    st.session_state.net_active_session = name
    _load_session(name)


def _new_session() -> None:
    n = len(st.session_state.net_sessions) + 1
    name = f"Session {n}"
    while name in st.session_state.net_sessions:
        n += 1
        name = f"Session {n}"
    st.session_state.net_sessions[name] = _default_session(name)
    _switch_session(name)


# ── Bootstrap ─────────────────────────────────────────────────────────────────
if "net_sessions" not in st.session_state:
    st.session_state.net_sessions = {"Session 1": _default_session("Session 1")}
if "net_active_session" not in st.session_state:
    st.session_state.net_active_session = "Session 1"
    _load_session("Session 1")
if "net_messages" not in st.session_state:
    st.session_state.net_messages = []
if "net_thread_id" not in st.session_state:
    st.session_state.net_thread_id = st.session_state.net_sessions["Session 1"]["net_thread_id"]

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📋 Workbook Panel")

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
    st.divider()

    workbook = st.session_state.get("net_active_workbook")
    if workbook:
        steps = workbook["steps"]
        current_step = st.session_state.get("net_current_step", 0)
        total = len(steps)
        completed = len(st.session_state.get("net_step_results", []))

        st.markdown(f"**Topic:** {workbook.get('topic', '')}")
        st.progress(completed / total, text=f"Step {min(current_step + 1, total)} of {total}")
        st.divider()

        for i, _step in enumerate(steps):
            results = st.session_state.get("net_step_results", [])
            if i < len(results):
                icon = "✅" if results[i]["correct"] else "❌"
                score = results[i].get("score", "?")
                attempts = results[i]["attempts"]
                hints_used = results[i]["hints_used"]
                st.markdown(f"{icon} **Step {i+1}** — score: {score}/100, {attempts} attempt(s), {hints_used} hint(s)")
            elif i == current_step:
                st.markdown(f"🔵 **Step {i+1}** ← current")
            else:
                st.markdown(f"⬜ Step {i+1}")

        st.divider()

        if current_step < total:
            step = steps[current_step]
            st.markdown("**Current Problem:**")
            st.info(step["problem"])
            st.markdown(f"**Type:** `{step.get('type', 'analysis')}`")

            hint_level = st.session_state.get("net_hint_level", 0)
            hints = step.get("hints", [])
            if hint_level < len(hints):
                if st.button(f"💡 Get Hint ({hint_level + 1}/{len(hints)})"):
                    st.session_state.net_hint_level += 1
                    st.rerun()
            if hint_level > 0:
                for i in range(hint_level):
                    st.warning(f"Hint {i+1}: {hints[i]}")

        if current_step >= total:
            st.success("🎉 Workbook Complete!")
            results = st.session_state.get("net_step_results", [])
            total_attempts = sum(r["attempts"] for r in results)
            total_hints = sum(r["hints_used"] for r in results)
            passed = sum(1 for r in results if r["correct"])
            avg_score = sum(r.get("score", 0) for r in results) // total if total else 0
            st.markdown(f"**Summary:** {passed}/{total} steps passed")
            st.markdown(f"**Avg score:** {avg_score}/100")
            st.markdown(f"**Total attempts:** {total_attempts}")
            st.markdown(f"**Total hints used:** {total_hints}")
            progress = track_learning_progress()
            if progress.get("status") == "ok":
                st.info(f"🧠 **Learning Insights:** {progress['summary']}")
            if st.button("🔄 Start New Workbook"):
                for key in ["net_active_workbook", "net_current_step", "net_hint_level",
                            "net_attempts", "net_step_results"]:
                    st.session_state.pop(key, None)
                st.rerun()
    else:
        st.caption("No active workbook. Ask the agent to create one!")
        st.markdown("**Example:** *'Create a workbook on subnetting'*")

# ── Main Chat ─────────────────────────────────────────────────────────────────
st.title("🌐 Networking Learning Assistant")
st.caption("Your AI tutor for Computer Networking — ask about protocols, OSI model, TCP/IP, routing, and more!")
st.divider()

for i, msg in enumerate(st.session_state.net_messages):
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        if role == "assistant" and not render_flashcards(msg.content, carousel_key=f"net_fc_{i}"):
            st.markdown(msg.content)
        elif role == "user":
            st.markdown(msg.content)

if not st.session_state.net_messages:
    st.markdown("**Try asking:**")
    cols = st.columns(3)
    starters = [
        "Explain the OSI model layers",
        "Calculate subnets for 192.168.1.0/24 split into /26",
        "Create a workbook on subnetting",
    ]
    for col, prompt in zip(cols, starters):
        if col.button(prompt, use_container_width=True):
            st.session_state.net_pending_input = prompt
            st.rerun()

user_input = st.chat_input("Ask anything about networking...")
if "net_pending_input" in st.session_state:
    user_input = st.session_state.pop("net_pending_input")

if user_input:
    st.session_state.net_messages.append(HumanMessage(content=user_input))
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.spinner("Thinking..."):
        try:
            if is_hint_request(user_input):
                workbook = st.session_state.get("net_active_workbook")
                step_index = st.session_state.get("net_current_step", 0)
                hint_level = st.session_state.get("net_hint_level", 0)
                hints = workbook["steps"][step_index].get("hints", [])
                if hint_level < len(hints):
                    st.session_state.net_hint_level += 1
                    response = f"💡 **Hint {hint_level + 1}:** {hints[hint_level]}"
                else:
                    response = "You've used all available hints. Give it one more try — you're close!"

            elif is_workbook_answer(user_input):
                step_index = st.session_state.get("net_current_step", 0)
                st.session_state.net_attempts = st.session_state.get("net_attempts", 0) + 1
                eval_result = evaluate_networking_answer(user_input)
                eval_json = json.dumps(eval_result)

                workbook = st.session_state.get("net_active_workbook", {})
                total_steps = len(workbook.get("steps", []))

                agent_message = (
                    f"The student submitted this answer for Step {step_index + 1}:\n\n"
                    f"{user_input}\n\n"
                    f"Evaluation result:\n```json\n{eval_json}\n```\n\n"
                    f"Give the student clear feedback based on the evaluation. "
                    f"If correct (status=correct), congratulate them and reveal the expected_answer. "
                    f"If incorrect, encourage them — point to what they got right and what was missing "
                    f"without giving away the full answer."
                )
                response = invoke_agent(agent_message, st.session_state.net_thread_id)

                if eval_result.get("status") == "correct":
                    results = st.session_state.get("net_step_results", [])
                    results.append({
                        "correct": True,
                        "score": eval_result.get("score", 100),
                        "attempts": st.session_state.get("net_attempts", 1),
                        "hints_used": st.session_state.get("net_hint_level", 0),
                    })
                    st.session_state.net_step_results = results
                    st.session_state.net_current_step = step_index + 1
                    st.session_state.net_hint_level = 0
                    st.session_state.net_attempts = 0

                    if st.session_state.net_current_step < total_steps:
                        next_step = workbook["steps"][st.session_state.net_current_step]
                        response += (
                            f"\n\n---\n**Step {st.session_state.net_current_step + 1} "
                            f"({next_step['type']}):** {next_step['problem']}"
                        )
                else:
                    # Record incorrect attempt (don't advance step)
                    results = st.session_state.get("net_step_results", [])
                    # Only append if this step not yet recorded
                    if len(results) == step_index:
                        results.append({
                            "correct": False,
                            "score": eval_result.get("score", 0),
                            "attempts": st.session_state.get("net_attempts", 1),
                            "hints_used": st.session_state.get("net_hint_level", 0),
                        })
                        st.session_state.net_step_results = results

            else:
                response = invoke_agent(user_input, st.session_state.net_thread_id)

        except StopIteration:
            response = "⚠️ I wasn't able to generate a response. Please try rephrasing your question."
        except Exception as e:
            print(traceback.format_exc())
            response = f"⚠️ Something went wrong:\n```\n{str(e)}\n```"
            st.exception(e)

    with st.chat_message("assistant"):
        last_idx = len(st.session_state.net_messages)
        if not render_flashcards(response, carousel_key=f"net_fc_{last_idx}"):
            st.markdown(response)
    st.session_state.net_messages.append(AIMessage(content=response))
    _save_session(st.session_state.net_active_session)
    st.rerun()
