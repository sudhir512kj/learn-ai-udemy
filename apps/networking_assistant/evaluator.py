"""
Networking workbook evaluator — called directly from ui.py, not registered as agent tools.
Uses LLM-as-judge to score free-text answers against key_points and expected_answer.
"""

import json
import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage


def evaluate_networking_answer(student_answer: str) -> dict:
    """
    Score a student's free-text answer for the current workbook step.
    Uses GPT to check coverage of key_points against the expected_answer.
    Returns: {status: correct|incorrect|error, score, feedback, key_points_hit, key_points_missed}
    """
    workbook = st.session_state.get("net_active_workbook")
    if not workbook:
        return {"status": "error", "error": "No active workbook found."}

    step_index = st.session_state.get("net_current_step", 0)
    if step_index >= len(workbook["steps"]):
        return {"status": "error", "error": "All steps already completed."}

    step = workbook["steps"][step_index]
    expected_answer = step["expected_answer"]
    key_points = step["key_points"]
    problem = step["problem"]

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
    prompt = f"""You are evaluating a networking student's answer.

Problem: {problem}

Expected answer (reference): {expected_answer}

Key points that must be covered:
{json.dumps(key_points, indent=2)}

Student's answer: {student_answer}

Evaluate the student's answer and respond ONLY with a valid JSON object:
{{
  "score": <integer 0-100>,
  "key_points_hit": [<list of key points the student covered correctly>],
  "key_points_missed": [<list of key points the student missed or got wrong>],
  "feedback": "<2-3 sentences: what they got right, what was missing, one directional hint if incorrect>"
}}

Scoring guide:
- 80-100: covered all or most key points correctly
- 50-79: covered some key points but missed important ones
- 0-49: answer is incorrect or missing most key points

Be fair but rigorous. Partial credit is fine. Do not reveal the full expected answer."""

    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content.strip()
    if raw.startswith("```"):
        import re
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw.strip())

    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        return {"status": "error", "error": "Evaluator failed to parse response."}

    score = result.get("score", 0)
    is_correct = score >= 80

    return {
        "status": "correct" if is_correct else "incorrect",
        "score": score,
        "feedback": result.get("feedback", ""),
        "key_points_hit": result.get("key_points_hit", []),
        "key_points_missed": result.get("key_points_missed", []),
        "expected_answer": step["expected_answer"] if is_correct else None,
    }


def track_learning_progress() -> dict:
    """
    Generate a personalized learning summary after workbook completion.
    Reads net_step_results from session state.
    """
    workbook = st.session_state.get("net_active_workbook")
    step_results = st.session_state.get("net_step_results", [])

    if not workbook or not step_results:
        return {"status": "error", "error": "No completed workbook data found."}

    steps = workbook["steps"]
    topic = workbook.get("topic", "unknown")

    step_summaries = []
    for i, result in enumerate(step_results):
        step = steps[i] if i < len(steps) else {}
        step_summaries.append({
            "step": i + 1,
            "type": step.get("type", "analysis"),
            "problem": step.get("problem", ""),
            "correct": result["correct"],
            "score": result.get("score", 0),
            "attempts": result["attempts"],
            "hints_used": result["hints_used"],
        })

    passed = sum(1 for r in step_results if r["correct"])
    total = len(step_results)
    avg_score = sum(r.get("score", 0) for r in step_results) // total if total else 0

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    prompt = f"""A student just completed a networking workbook on "{topic}".

Performance per step:
{json.dumps(step_summaries, indent=2)}

Summary: {passed}/{total} steps correct, average score {avg_score}/100.

Provide a personalized learning summary:
1. What they did well (mastered concepts)
2. Where they struggled (weak areas based on scores, attempts, and hints)
3. One specific next topic to study to address their weakest area

Keep it encouraging and actionable. 3-5 sentences."""

    summary = llm.invoke([HumanMessage(content=prompt)]).content

    return {
        "status": "ok",
        "passed": passed,
        "total": total,
        "avg_score": avg_score,
        "summary": summary,
    }
