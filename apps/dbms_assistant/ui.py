"""
DBMS AI Learning Assistant
----------------------------
An AI agent that helps technical students learn Database Management Systems.
It uses RAG over a pre-built DBMS vector store and provides tools for:
  - Answering DBMS questions from course material
  - Explaining SQL queries step-by-step
  - Generating concept quizzes to test understanding
  - Creating multi-step SQL workbooks (SELECT + DML) with progressive hints
  - Running and evaluating student SQL solutions against a live PostgreSQL database
  - Tracking student progress across workbook steps

Usage:
    streamlit run apps/dbms_assistant/ui.py
"""

import json
import traceback
import uuid
import psycopg2
import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage
from dotenv import load_dotenv

from apps.dbms_assistant.agent import invoke_agent, notify_agent_approval
from apps.dbms_assistant.evaluator import evaluate_student_sql, analyze_query_plan, track_learning_progress
from apps.dbms_assistant.routing import is_sql_submission, is_hint_request
from apps.dbms_assistant.config import PG_CONFIG
from apps.shared.flashcard_ui import render_flashcards

load_dotenv()

st.set_page_config(page_title="DBMS Learning Assistant", page_icon="🗄️", layout="wide")

_SESSION_KEYS = ["messages", "thread_id", "active_workbook", "current_step",
                 "hint_level", "attempts", "step_results", "pending_sql_approval"]


def _default_session(name: str) -> dict:
    return {"messages": [], "thread_id": f"dbms-{name}-{uuid.uuid4().hex[:8]}"}


def _load_session(name: str) -> None:
    """Copy the named session's state into st.session_state top-level keys."""
    data = st.session_state.sessions[name]
    for key in _SESSION_KEYS:
        if key in data:
            st.session_state[key] = data[key]
        else:
            st.session_state.pop(key, None)


def _save_session(name: str) -> None:
    """Persist current top-level keys back into the named session store."""
    st.session_state.sessions[name] = {
        key: st.session_state[key] for key in _SESSION_KEYS if key in st.session_state
    }


# ── Bootstrap session store ───────────────────────────────────────────────────
if "sessions" not in st.session_state:
    st.session_state.sessions = {"Session 1": _default_session("Session 1")}
if "active_session" not in st.session_state:
    st.session_state.active_session = "Session 1"
    _load_session("Session 1")
if "messages" not in st.session_state:
    st.session_state.messages = []
if "thread_id" not in st.session_state:
    st.session_state.thread_id = st.session_state.sessions[st.session_state.active_session]["thread_id"]


def _switch_session(name: str) -> None:
    _save_session(st.session_state.active_session)
    st.session_state.active_session = name
    _load_session(name)


def _new_session() -> None:
    n = len(st.session_state.sessions) + 1
    name = f"Session {n}"
    while name in st.session_state.sessions:
        n += 1
        name = f"Session {n}"
    st.session_state.sessions[name] = _default_session(name)
    _switch_session(name)


# ── Sidebar: Session Switcher + Workbook Panel ─────────────────────────────────
with st.sidebar:
    st.title("📋 Workbook Panel")

    st.subheader("💬 Sessions")
    session_names = list(st.session_state.sessions.keys())
    selected = st.selectbox(
        "Active session",
        session_names,
        index=session_names.index(st.session_state.active_session),
        label_visibility="collapsed",
    )
    if selected != st.session_state.active_session:
        _switch_session(selected)
        st.rerun()
    st.button("➕ New Session", on_click=_new_session, use_container_width=True)
    st.divider()

    workbook = st.session_state.get("active_workbook")
    if workbook:
        steps = workbook["steps"]
        current_step = st.session_state.get("current_step", 0)
        total = len(steps)
        completed = len(st.session_state.get("step_results", []))

        st.markdown(f"**Topic:** {workbook.get('topic', '')}")
        st.progress(completed / total, text=f"Step {min(current_step + 1, total)} of {total}")
        st.divider()

        for i, _step in enumerate(steps):
            results = st.session_state.get("step_results", [])
            if i < len(results):
                icon = "✅" if results[i]["correct"] else "❌"
                attempts = results[i]["attempts"]
                hints_used = results[i]["hints_used"]
                st.markdown(f"{icon} **Step {i+1}** — {attempts} attempt(s), {hints_used} hint(s)")
            elif i == current_step:
                st.markdown(f"🔵 **Step {i+1}** ← current")
            else:
                st.markdown(f"⬜ Step {i+1}")

        st.divider()

        if current_step < total:
            step = steps[current_step]
            st.markdown("**Current Problem:**")
            st.info(step["problem"])
            st.markdown(f"**Query type:** `{step.get('query_type', 'SELECT')}`")

            with st.expander("View Schema"):
                st.code(workbook["schema_sql"], language="sql")

            hint_level = st.session_state.get("hint_level", 0)
            hints = step.get("hints", [])
            if hint_level < len(hints):
                if st.button(f"💡 Get Hint ({hint_level + 1}/{len(hints)})"):
                    st.session_state.hint_level += 1
                    st.rerun()
            if hint_level > 0:
                for i in range(hint_level):
                    st.warning(f"Hint {i+1}: {hints[i]}")

        if current_step >= total:
            st.success("🎉 Workbook Complete!")
            results = st.session_state.get("step_results", [])
            total_attempts = sum(r["attempts"] for r in results)
            total_hints = sum(r["hints_used"] for r in results)
            passed = sum(1 for r in results if r["correct"])
            st.markdown(f"**Summary:** {passed}/{total} steps passed")
            st.markdown(f"**Total attempts:** {total_attempts}")
            st.markdown(f"**Total hints used:** {total_hints}")
            progress = track_learning_progress()
            if progress.get("status") == "ok":
                st.info(f"🧠 **Learning Insights:** {progress['summary']}")
            if st.button("🔄 Start New Workbook"):
                for key in ["active_workbook", "current_step", "hint_level", "attempts", "step_results"]:
                    st.session_state.pop(key, None)
                st.rerun()
    else:
        st.caption("No active workbook. Ask the agent to create one!")
        st.markdown("**Example:** *'Create a workbook on SQL joins'*")

# ── Main Chat ─────────────────────────────────────────────────────────────────
st.title("🗄️ DBMS Learning Assistant")
st.caption("Your AI tutor for Database Management Systems — ask concepts, get SQL explained, or take a quiz!")
st.divider()

for i, msg in enumerate(st.session_state.messages):
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        if role == "assistant" and not render_flashcards(msg.content, carousel_key=f"dbms_fc_{i}"):
            st.markdown(msg.content)
        elif role == "user":
            st.markdown(msg.content)

if not st.session_state.messages:
    st.markdown("**Try asking:**")
    cols = st.columns(3)
    starters = [
        "What is normalization in DBMS?",
        "Explain this SQL: SELECT * FROM orders JOIN customers ON orders.customer_id = customers.id",
        "Create a workbook on SQL aggregations",
    ]
    for col, prompt in zip(cols, starters):
        if col.button(prompt, use_container_width=True):
            st.session_state.pending_input = prompt
            st.rerun()


# ── Human-in-the-loop: SQL approval banner ───────────────────────────────────
def _approve_sql():
    pending_sql = st.session_state.pending_sql_approval
    conn = None
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(pending_sql)
        affected = cur.rowcount
        result_msg = f"✅ Executed successfully. Rows affected: {affected}"
    except Exception as e:
        result_msg = f"❌ Execution failed: {e}"
    finally:
        if conn:
            conn.close()
    del st.session_state.pending_sql_approval
    st.session_state.messages.append(AIMessage(content=result_msg))
    notify_agent_approval(f"User approved and executed the SQL. Result: {result_msg}", st.session_state.thread_id)


def _reject_sql():
    del st.session_state.pending_sql_approval
    reject_msg = "🚫 SQL execution rejected by user."
    st.session_state.messages.append(AIMessage(content=reject_msg))
    notify_agent_approval("User rejected the SQL execution. Do not retry it.", st.session_state.thread_id)


if "pending_sql_approval" in st.session_state:
    st.warning("⚠️ **Agent wants to run a mutating SQL statement. Approve or reject it.**")
    st.code(st.session_state.pending_sql_approval, language="sql")
    col_approve, col_reject = st.columns(2)
    col_approve.button("✅ Approve & Run", type="primary", use_container_width=True, on_click=_approve_sql)
    col_reject.button("❌ Reject", use_container_width=True, on_click=_reject_sql)

user_input = st.chat_input("Ask anything about DBMS...")
if "pending_input" in st.session_state:
    user_input = st.session_state.pop("pending_input")

if user_input:
    st.session_state.messages.append(HumanMessage(content=user_input))
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.spinner("Thinking..."):
        try:
            pending_sql = None
            if is_sql_submission(user_input):
                st.session_state.attempts = st.session_state.get("attempts", 0) + 1
                eval_result = evaluate_student_sql(user_input)
                eval_json = json.dumps(eval_result)

                step_index = st.session_state.get("current_step", 0)
                workbook = st.session_state.get("active_workbook", {})
                total_steps = len(workbook.get("steps", []))

                agent_message = (
                    f"The student submitted this SQL for Step {step_index + 1}:\n```sql\n{user_input}\n```\n\n"
                    f"Evaluation result:\n```json\n{eval_json}\n```\n\n"
                    f"Give the student clear feedback. "
                    f"If correct, congratulate them and show the expected_sql from the result. "
                    f"If incorrect, encourage them and give a conceptual hint without revealing the solution."
                )
                response, pending_sql = invoke_agent(agent_message, st.session_state.thread_id)

                if eval_result.get("status") == "correct":
                    results = st.session_state.get("step_results", [])
                    results.append({
                        "correct": True,
                        "attempts": st.session_state.get("attempts", 1),
                        "hints_used": st.session_state.get("hint_level", 0)
                    })
                    st.session_state.step_results = results
                    st.session_state.current_step = step_index + 1
                    st.session_state.hint_level = 0
                    st.session_state.attempts = 0

                    plan_result = analyze_query_plan(user_input)
                    if plan_result.get("status") == "ok":
                        response += f"\n\n---\n📊 **Query Plan:** {plan_result['interpretation']}"

                    if st.session_state.current_step < total_steps:
                        next_step = workbook["steps"][st.session_state.current_step]
                        response += f"\n\n---\n**Step {st.session_state.current_step + 1}:** {next_step['problem']}"

                elif eval_result.get("status") == "error":
                    agent_message = (
                        f"The student submitted this SQL for Step {step_index + 1}:\n```sql\n{user_input}\n```\n\n"
                        f"It produced this error: {eval_result['error']}\n\n"
                        f"Use the `diagnose_sql_error` tool to explain the error clearly, "
                        f"then encourage the student to try again."
                    )
                    response, pending_sql = invoke_agent(agent_message, st.session_state.thread_id)

            elif is_hint_request(user_input):
                workbook = st.session_state.get("active_workbook")
                step_index = st.session_state.get("current_step", 0)
                hint_level = st.session_state.get("hint_level", 0)
                if workbook and step_index < len(workbook["steps"]):
                    hints = workbook["steps"][step_index].get("hints", [])
                    if hint_level < len(hints):
                        st.session_state.hint_level += 1
                        response = f"💡 **Hint {hint_level + 1}:** {hints[hint_level]}"
                    else:
                        response = "You've used all available hints. Give it one more try — you're close!"
                else:
                    response, pending_sql = invoke_agent(user_input, st.session_state.thread_id)
            else:
                response, pending_sql = invoke_agent(user_input, st.session_state.thread_id)

            if pending_sql:
                st.session_state.pending_sql_approval = pending_sql

        except StopIteration:
            response = "⚠️ I wasn't able to generate a response. Please try rephrasing your question."
        except Exception as e:
            print(traceback.format_exc())
            response = f"⚠️ Something went wrong:\n```\n{str(e)}\n```"
            st.exception(e)

    with st.chat_message("assistant"):
        last_idx = len(st.session_state.messages)  # index of the message about to be appended
        if not render_flashcards(response, carousel_key=f"dbms_fc_{last_idx}"):
            st.markdown(response)
    st.session_state.messages.append(AIMessage(content=response))
    _save_session(st.session_state.active_session)
    st.rerun()
