"""
FastAPI backend for the Learn AI platform.

Run:
    uvicorn apps.api.main:app --reload --port 8000

Endpoints:
    POST /api/dbms/chat
    POST /api/dbms/evaluate
    POST /api/dbms/approve
    POST /api/networking/chat
    POST /api/networking/evaluate
    GET  /api/session/{thread_id}
    DELETE /api/session/{thread_id}
"""

import uuid
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from apps.api import session_store
from apps.api.agent_runner import invoke_dbms_agent, invoke_networking_agent, notify_dbms_approval
from apps.api.evaluators import (
    evaluate_student_sql,
    analyze_query_plan,
    track_dbms_progress,
    evaluate_networking_answer,
    track_networking_progress,
)
from apps.dbms_assistant.routing import is_sql_submission, is_hint_request as dbms_hint
from apps.networking_assistant.routing import is_hint_request as net_hint
from apps.shared.study_tools import ensure_notes_table

load_dotenv()

app = FastAPI(title="Learn AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response models ─────────────────────────────────────────────────

class NewSessionResponse(BaseModel):
    thread_id: str


class ChatRequest(BaseModel):
    thread_id: str
    message: str


class ChatResponse(BaseModel):
    response: str
    pending_sql: str | None = None
    workbook_advanced: bool = False
    workbook_complete: bool = False
    xp_gained: int = 0
    new_badges: list = []
    total_xp: int = 0
    level: int = 1


class EvalRequest(BaseModel):
    thread_id: str
    answer: str


class ApproveRequest(BaseModel):
    thread_id: str
    approved: bool
    sql: str


# ── Session ───────────────────────────────────────────────────────────────────

@app.post("/api/session", response_model=NewSessionResponse)
def new_session():
    thread_id = str(uuid.uuid4())
    return {"thread_id": thread_id}


@app.get("/api/session/{thread_id}")
def get_session(thread_id: str):
    return session_store.get_all(thread_id)


@app.delete("/api/session/{thread_id}")
def clear_session(thread_id: str):
    session_store.clear(thread_id)
    return {"ok": True}


class StepRequest(BaseModel):
    step: int
    subject: str  # "dbms" or "networking"


@app.patch("/api/session/{thread_id}/step")
def set_workbook_step(thread_id: str, req: StepRequest):
    """Directly set current_step for free back/forward navigation."""
    key = "current_step" if req.subject == "dbms" else "net_current_step"
    workbook_key = "active_workbook" if req.subject == "dbms" else "net_active_workbook"
    state = session_store.get_all(thread_id)
    workbook = state.get(workbook_key)
    if not workbook:
        raise HTTPException(status_code=404, detail="No active workbook")
    total = len(workbook.get("steps", []))
    new_step = max(0, min(req.step, total))
    session_store.set(thread_id, key, new_step)
    return {"ok": True, "current_step": new_step}


# ── DBMS ──────────────────────────────────────────────────────────────────────

@app.post("/api/dbms/chat", response_model=ChatResponse)
def dbms_chat(req: ChatRequest):
    try:
        import streamlit as st
        from apps.api.evaluators import _SessionProxy
        original = st.session_state
        st.session_state = _SessionProxy(req.thread_id)
        hint = dbms_hint(req.message)
        sql_sub = is_sql_submission(req.message)
        st.session_state = original

        if hint:
            state = session_store.get_all(req.thread_id)
            workbook = state.get("active_workbook")
            step_index = state.get("current_step", 0)
            hint_level = state.get("hint_level", 0)
            if workbook and step_index < len(workbook["steps"]):
                hints = workbook["steps"][step_index].get("hints", [])
                if hint_level < len(hints):
                    session_store.set(req.thread_id, "hint_level", hint_level + 1)
                    return ChatResponse(response=f"💡 **Hint {hint_level + 1}:** {hints[hint_level]}")
            return ChatResponse(response="You've used all available hints. Give it one more try!")

        # Route SQL workbook submissions through the evaluate endpoint logic
        if sql_sub and session_store.get(req.thread_id, "active_workbook"):
            eval_req = EvalRequest(thread_id=req.thread_id, answer=req.message)
            return dbms_evaluate(eval_req)

        response, pending_sql = invoke_dbms_agent(req.thread_id, req.message)
        return ChatResponse(response=response, pending_sql=pending_sql)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/dbms/evaluate", response_model=ChatResponse)
def dbms_evaluate(req: EvalRequest):
    try:
        state = session_store.get_all(req.thread_id)
        step_index = state.get("current_step", 0)
        attempts = state.get("attempts", 0) + 1
        session_store.set(req.thread_id, "attempts", attempts)

        eval_result = evaluate_student_sql(req.thread_id, req.answer)

        import json
        status = eval_result.get("status")
        if status == "correct":
            agent_message = (
                f"The student's SQL for Step {step_index + 1} is correct.\n"
                f"Congratulate them briefly. Do NOT present the next step — the UI handles that."
            )
        elif status == "error":
            agent_message = (
                f"The student submitted SQL that produced an error: {eval_result.get('error')}\n\n"
                f"Use diagnose_sql_error to explain it clearly. Do NOT present the next step."
            )
        else:
            agent_message = (
                f"The student's SQL for Step {step_index + 1} is incorrect.\n\n"
                f"Details: {json.dumps(eval_result)}\n\n"
                f"Encourage them and give a directional hint. Do NOT reveal the solution or present the next step."
            )

        # Always advance — step gating is student's choice, not correctness
        results = state.get("step_results", [])
        results.append({
            "correct": eval_result.get("status") == "correct",
            "attempts": attempts,
            "hints_used": state.get("hint_level", 0),
        })
        workbook = state.get("active_workbook", {})
        total_steps = len(workbook.get("steps", []))
        new_step = step_index + 1
        session_store.update(req.thread_id, {
            "step_results": results,
            "current_step": new_step,
            "hint_level": 0,
            "attempts": 0,
        })
        workbook_advanced = True
        workbook_complete = new_step >= total_steps

        # Award XP
        from apps.shared.progress import award_xp
        xp_event = "step_correct" if eval_result.get("status") == "correct" else "step_incorrect"
        xp_result = award_xp(req.thread_id, "dbms", xp_event, {
            "hints_used": state.get("hint_level", 0),
            "topic": workbook.get("topic", ""),
        })
        if workbook_complete:
            all_correct = all(r.get("correct") for r in results)
            award_xp(req.thread_id, "dbms", "workbook_complete", {
                "topic": workbook.get("topic", ""),
                "avg_score": 100 if all_correct else 50,
                "all_correct": all_correct,
            })
            plan = analyze_query_plan(req.thread_id, req.answer)
            if plan.get("status") == "ok":
                agent_message += f"\n\nQuery plan interpretation: {plan['interpretation']}"

        elif eval_result.get("status") == "error":
            agent_message = (
                f"The student submitted SQL that produced an error: {eval_result['error']}\n\n"
                f"Use diagnose_sql_error to explain it clearly."
            )

        response, pending_sql = invoke_dbms_agent(req.thread_id, agent_message)

        if workbook_complete:
            progress = track_dbms_progress(req.thread_id)
            if progress.get("status") == "ok":
                response += f"\n\n---\n🧠 **Learning Insights:** {progress['summary']}"

        return ChatResponse(
            response=response,
            pending_sql=pending_sql,
            workbook_advanced=workbook_advanced,
            workbook_complete=workbook_complete,
            xp_gained=xp_result.get("xp_gained", 0),
            new_badges=xp_result.get("new_badges", []),
            total_xp=xp_result.get("total_xp", 0),
            level=xp_result.get("level", 1),
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/dbms/approve")
def dbms_approve(req: ApproveRequest):
    try:
        import psycopg2
        from apps.dbms_assistant.config import PG_CONFIG

        if req.approved:
            try:
                conn = psycopg2.connect(**PG_CONFIG)
                conn.autocommit = True
                cur = conn.cursor()
                cur.execute(req.sql)
                affected = cur.rowcount
                conn.close()
                result_msg = f"✅ Executed successfully. Rows affected: {affected}"
            except Exception as e:
                result_msg = f"❌ Execution failed: {e}"
        else:
            result_msg = "🚫 SQL execution rejected by user."

        session_store.delete(req.thread_id, "pending_sql_approval")
        notify_dbms_approval(req.thread_id, f"User decision: {result_msg}")
        return {"ok": True, "message": result_msg}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/dbms/workbook/{thread_id}")
def get_dbms_workbook(thread_id: str):
    state = session_store.get_all(thread_id)
    workbook = state.get("active_workbook")
    if not workbook:
        return {"workbook": None}

    # Strip expected_sql and hints before sending to client
    safe_steps = [
        {k: v for k, v in step.items() if k not in ("expected_sql", "hints")}
        for step in workbook.get("steps", [])
    ]
    return {
        "workbook": {
            "topic": workbook.get("topic"),
            "schema_sql": workbook.get("schema_sql"),
            "steps": safe_steps,
        },
        "current_step": state.get("current_step", 0),
        "hint_level": state.get("hint_level", 0),
        "attempts": state.get("attempts", 0),
        "step_results": state.get("step_results", []),
    }


# ── Networking ────────────────────────────────────────────────────────────────

@app.post("/api/networking/chat", response_model=ChatResponse)
def networking_chat(req: ChatRequest):
    try:
        import streamlit as st
        from apps.api.evaluators import _SessionProxy
        from apps.networking_assistant.routing import is_workbook_answer
        original = st.session_state
        st.session_state = _SessionProxy(req.thread_id)
        hint = net_hint(req.message)
        is_answer = is_workbook_answer(req.message)
        st.session_state = original

        if hint:
            state = session_store.get_all(req.thread_id)
            workbook = state.get("net_active_workbook")
            step_index = state.get("net_current_step", 0)
            hint_level = state.get("net_hint_level", 0)
            if workbook and step_index < len(workbook["steps"]):
                hints = workbook["steps"][step_index].get("hints", [])
                if hint_level < len(hints):
                    session_store.set(req.thread_id, "net_hint_level", hint_level + 1)
                    return ChatResponse(response=f"💡 **Hint {hint_level + 1}:** {hints[hint_level]}")
            return ChatResponse(response="You've used all available hints. Give it one more try!")

        # Route workbook answers through the evaluate endpoint logic
        if is_answer:
            eval_req = EvalRequest(thread_id=req.thread_id, answer=req.message)
            return networking_evaluate(eval_req)

        response, _ = invoke_networking_agent(req.thread_id, req.message)
        return ChatResponse(response=response)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/networking/evaluate", response_model=ChatResponse)
def networking_evaluate(req: EvalRequest):
    try:
        state = session_store.get_all(req.thread_id)
        step_index = state.get("net_current_step", 0)
        attempts = state.get("net_attempts", 0) + 1
        session_store.set(req.thread_id, "net_attempts", attempts)

        eval_result = evaluate_networking_answer(req.thread_id, req.answer)

        if eval_result.get("status") == "correct":
            agent_message = (
                f"The student answered Step {step_index + 1} correctly (score: {eval_result.get('score')}/100).\n\n"
                f"Feedback: {eval_result.get('feedback', '')}\n\n"
                f"Congratulate them briefly. Do NOT present the next step — the UI will handle that."
            )
        elif eval_result.get("status") == "incorrect":
            agent_message = (
                f"The student answered Step {step_index + 1} incorrectly (score: {eval_result.get('score')}/100).\n\n"
                f"Feedback: {eval_result.get('feedback', '')}\n\n"
                f"Encourage them and give a directional hint. Do NOT reveal the answer or present the next step."
            )
        else:
            agent_message = (
                f"Evaluation error for Step {step_index + 1}: {eval_result.get('error', 'unknown error')}. "
                f"Ask the student to try again."
            )

        # Always advance — step gating is student's choice, not correctness
        results = state.get("net_step_results", [])
        results.append({
            "correct": eval_result.get("status") == "correct",
            "score": eval_result.get("score", 0),
            "attempts": attempts,
            "hints_used": state.get("net_hint_level", 0),
        })
        workbook = state.get("net_active_workbook", {})
        total_steps = len(workbook.get("steps", []))
        new_step = step_index + 1
        session_store.update(req.thread_id, {
            "net_step_results": results,
            "net_current_step": new_step,
            "net_hint_level": 0,
            "net_attempts": 0,
        })
        workbook_advanced = True
        workbook_complete = new_step >= total_steps

        # Award XP
        from apps.shared.progress import award_xp
        xp_event = "step_correct" if eval_result.get("status") == "correct" else "step_incorrect"
        xp_result = award_xp(req.thread_id, "networking", xp_event, {
            "hints_used": state.get("net_hint_level", 0),
            "topic": state.get("net_active_workbook", {}).get("topic", ""),
        })
        if workbook_complete:
            net_results = session_store.get(req.thread_id, "net_step_results") or []
            all_correct = all(r.get("correct") for r in net_results)
            award_xp(req.thread_id, "networking", "workbook_complete", {
                "topic": state.get("net_active_workbook", {}).get("topic", ""),
                "avg_score": sum(r.get("score", 0) for r in net_results) // max(len(net_results), 1),
                "all_correct": all_correct,
            })

        response, _ = invoke_networking_agent(req.thread_id, agent_message)

        if workbook_complete:
            progress = track_networking_progress(req.thread_id)
            if progress.get("status") == "ok":
                response += f"\n\n---\n🧠 **Learning Insights:** {progress['summary']}"

        return ChatResponse(
            response=response,
            workbook_advanced=workbook_advanced,
            workbook_complete=workbook_complete,
            xp_gained=xp_result.get("xp_gained", 0),
            new_badges=xp_result.get("new_badges", []),
            total_xp=xp_result.get("total_xp", 0),
            level=xp_result.get("level", 1),
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/networking/workbook/{thread_id}")
def get_networking_workbook(thread_id: str):
    state = session_store.get_all(thread_id)
    workbook = state.get("net_active_workbook")
    if not workbook:
        return {"workbook": None}

    safe_steps = [
        {k: v for k, v in step.items() if k not in ("expected_answer", "hints", "key_points")}
        for step in workbook.get("steps", [])
    ]
    return {
        "workbook": {"topic": workbook.get("topic"), "steps": safe_steps},
        "current_step": state.get("net_current_step", 0),
        "hint_level": state.get("net_hint_level", 0),
        "attempts": state.get("net_attempts", 0),
        "step_results": state.get("net_step_results", []),
    }


# ── Progress / XP / Badges ────────────────────────────────────────────────────

@app.get("/api/progress/{thread_id}")
def get_progress(thread_id: str):
    from apps.shared.progress import get_progress as _get_progress
    return _get_progress(thread_id)


# ── Engagement (Roleplay + Debate) ────────────────────────────────────────────

class EngagementRequest(BaseModel):
    thread_id: str
    scenario_id: str


@app.post("/api/engagement/roleplay")
def start_roleplay_endpoint(req: EngagementRequest):
    try:
        from apps.shared.engagement import start_roleplay as _start_roleplay
        scenario = _start_roleplay(req.thread_id, req.scenario_id)
        if "error" in scenario:
            raise HTTPException(status_code=404, detail=scenario["error"])
        subject = scenario["subject"]
        opening = (
            f"I'm your {scenario['role']} for this challenge.\n\n"
            f"**{scenario['title']}**\n\n"
            f"{scenario['constraint']}\n\n"
            "Take your time to think through the design. Ask me clarifying questions if needed."
        )
        if subject == "dbms":
            response, _ = invoke_dbms_agent(req.thread_id, opening)
        else:
            response, _ = invoke_networking_agent(req.thread_id, opening)
        return {
            "response": response,
            "mode": "roleplay",
            "scenario_id": req.scenario_id,
            "title": scenario["title"],
            "role": scenario["role"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/engagement/debate")
def start_debate_endpoint(req: EngagementRequest):
    try:
        from apps.shared.engagement import start_debate as _start_debate
        topic = _start_debate(req.thread_id, req.scenario_id)
        if "error" in topic:
            raise HTTPException(status_code=404, detail=topic["error"])
        subject = topic["subject"]
        opening = topic["opening"]
        if subject == "dbms":
            response, _ = invoke_dbms_agent(req.thread_id, opening)
        else:
            response, _ = invoke_networking_agent(req.thread_id, opening)
        return {
            "response": response,
            "mode": "debate",
            "topic_id": req.scenario_id,
            "title": topic["title"],
            "agent_position": topic["agent_position"],
            "student_position": topic["student_position"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/engagement/end")
def end_engagement_endpoint(req: ChatRequest):
    from apps.shared.engagement import end_engagement as _end
    _end(req.thread_id)
    return {"ok": True}


@app.get("/api/engagement/scenarios")
def list_scenarios():
    from apps.shared.engagement import ROLEPLAY_SCENARIOS, DEBATE_TOPICS
    return {
        "roleplay": [
            {"id": k, "title": v["title"], "role": v["role"], "subject": v["subject"]}
            for k, v in ROLEPLAY_SCENARIOS.items()
        ],
        "debate": [
            {
                "id": k, "title": v["title"], "topic": v["topic"],
                "subject": v["subject"], "agent_position": v["agent_position"],
            }
            for k, v in DEBATE_TOPICS.items()
        ],
    }


# ── Notes ──────────────────────────────────────────────────────────────────────────────

@app.get("/api/notes")
def list_notes(
    thread_id: str | None = None,
    subject: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
):
    try:
        import psycopg2
        from apps.dbms_assistant.config import PG_CONFIG
        ensure_notes_table()
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()

        conditions = []
        params = []
        if thread_id:
            conditions.append("thread_id = %s")
            params.append(thread_id)
        if subject:
            conditions.append("subject = %s")
            params.append(subject)
        if from_date:
            conditions.append("created_at >= %s")
            params.append(from_date)
        if to_date:
            conditions.append("created_at <= %s")
            params.append(to_date)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        cur.execute(
            f"SELECT id, thread_id, subject, title, content, created_at FROM notes {where} ORDER BY created_at DESC",
            params,
        )
        rows = cur.fetchall()
        conn.close()
        return [
            {
                "id": str(r[0]),
                "thread_id": r[1],
                "subject": r[2],
                "title": r[3],
                "content": r[4],
                "created_at": r[5].isoformat(),
            }
            for r in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: str):
    try:
        import psycopg2
        from apps.dbms_assistant.config import PG_CONFIG
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("DELETE FROM notes WHERE id = %s", (note_id,))
        conn.close()
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
