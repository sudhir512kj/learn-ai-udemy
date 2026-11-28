import re
import json
import psycopg2
import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

from apps.dbms_assistant.config import PG_CONFIG


def _get_table_names(schema_sql: str) -> list[str]:
    """Extract table names from CREATE TABLE statements."""
    return re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)", schema_sql, re.IGNORECASE)


def analyze_query_plan(student_sql: str) -> dict:
    """
    Run EXPLAIN ANALYZE on the student's SQL against the active workbook schema
    and return the execution plan with a plain-English interpretation.
    Always runs in a rolled-back transaction — no data persists.
    """
    workbook = st.session_state.get("active_workbook")
    if not workbook:
        return {"status": "error", "error": "No active workbook found."}

    schema_sql = workbook["schema_sql"]
    seed_sql = workbook["seed_sql"]

    conn = None
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = False
        cur = conn.cursor()

        cur.execute(schema_sql)
        cur.execute(seed_sql)

        try:
            cur.execute(f"EXPLAIN ANALYZE {student_sql}")
            plan_rows = cur.fetchall()
            plan_text = "\n".join(row[0] for row in plan_rows)
        except Exception as e:
            conn.rollback()
            return {"status": "error", "error": str(e)}

        conn.rollback()

        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
        prompt = f"""A student ran this SQL query:

{student_sql}

PostgreSQL EXPLAIN ANALYZE output:
{plan_text}

Interpret this execution plan for a beginner:
1. What strategy PostgreSQL chose (seq scan, index scan, hash join, etc.)
2. The most expensive operation and why
3. One concrete suggestion to improve performance (e.g., add an index, rewrite a subquery)
Keep it concise."""
        interpretation = llm.invoke([HumanMessage(content=prompt)]).content

        return {
            "status": "ok",
            "plan": plan_text,
            "interpretation": interpretation,
        }

    except psycopg2.OperationalError as e:
        return {"status": "db_error", "error": f"Could not connect to PostgreSQL: {e}"}
    finally:
        if conn:
            conn.close()


def track_learning_progress() -> dict:
    """
    Read step_results from session state and generate a personalized learning summary:
    topics mastered, weak areas, and next recommended topic.
    """
    workbook = st.session_state.get("active_workbook")
    step_results = st.session_state.get("step_results", [])

    if not workbook or not step_results:
        return {"status": "error", "error": "No completed workbook data found."}

    steps = workbook["steps"]
    topic = workbook.get("topic", "unknown")

    step_summaries = []
    for i, result in enumerate(step_results):
        step = steps[i] if i < len(steps) else {}
        step_summaries.append({
            "step": i + 1,
            "query_type": step.get("query_type", "SELECT"),
            "problem": step.get("problem", ""),
            "correct": result["correct"],
            "attempts": result["attempts"],
            "hints_used": result["hints_used"],
        })

    passed = sum(1 for r in step_results if r["correct"])
    total = len(step_results)
    total_attempts = sum(r["attempts"] for r in step_results)
    total_hints = sum(r["hints_used"] for r in step_results)

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    prompt = f"""A student just completed a SQL workbook on "{topic}".

Here is their performance per step:
{json.dumps(step_summaries, indent=2)}

Summary: {passed}/{total} steps correct, {total_attempts} total attempts, {total_hints} hints used.

Provide a personalized learning summary:
1. What they did well (mastered concepts)
2. Where they struggled (weak areas based on attempts and hints)
3. One specific next topic to study to address their weakest area

Keep it encouraging and actionable. 3-5 sentences."""
    summary = llm.invoke([HumanMessage(content=prompt)]).content

    return {
        "status": "ok",
        "passed": passed,
        "total": total,
        "total_attempts": total_attempts,
        "total_hints": total_hints,
        "summary": summary,
    }


def evaluate_student_sql(student_sql: str) -> dict:
    """
    Run student SQL against the current workbook step schema in a rolled-back transaction.
    Handles both SELECT (result comparison) and DML (before/after state comparison).
    """
    workbook = st.session_state.get("active_workbook")
    if not workbook:
        return {"status": "error", "error": "No active workbook found. Please create a workbook first."}

    step_index = st.session_state.get("current_step", 0)
    if step_index >= len(workbook["steps"]):
        return {"status": "error", "error": "All steps are already completed."}

    step = workbook["steps"][step_index]
    schema_sql = workbook["schema_sql"]
    seed_sql = workbook["seed_sql"]
    expected_sql = step["expected_sql"]
    query_type = step.get("query_type", "SELECT")
    table_names = _get_table_names(schema_sql)

    conn = None
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = False
        cur = conn.cursor()

        cur.execute(schema_sql)
        cur.execute(seed_sql)

        if query_type == "SELECT":
            cur.execute(expected_sql)
            expected_rows = cur.fetchall()
            expected_cols = [desc[0] for desc in cur.description]

            try:
                cur.execute(student_sql)
                student_rows = cur.fetchall()
                student_cols = [desc[0] for desc in cur.description]
            except Exception as e:
                conn.rollback()
                return {"status": "error", "error": str(e)}

            conn.rollback()
            is_correct = sorted(student_rows) == sorted(expected_rows) and student_cols == expected_cols
            result = {
                "status": "correct" if is_correct else "incorrect",
                "query_type": "SELECT",
                "student_columns": student_cols,
                "student_rows": [list(r) for r in student_rows],
            }
            if not is_correct:
                result["expected_columns"] = expected_cols
                result["expected_rows"] = [list(r) for r in expected_rows]
            if is_correct:
                result["expected_sql"] = expected_sql

        else:
            # DML: compare before/after table state
            before_state = {}
            for table in table_names:
                cur.execute(f"SELECT * FROM {table} ORDER BY 1")
                before_state[table] = {
                    "columns": [d[0] for d in cur.description],
                    "rows": [list(r) for r in cur.fetchall()]
                }

            cur.execute(expected_sql)
            expected_after = {}
            for table in table_names:
                cur.execute(f"SELECT * FROM {table} ORDER BY 1")
                expected_after[table] = {
                    "columns": [d[0] for d in cur.description],
                    "rows": [list(r) for r in cur.fetchall()]
                }

            conn.rollback()
            cur.execute(schema_sql)
            cur.execute(seed_sql)

            try:
                cur.execute(student_sql)
                student_after = {}
                for table in table_names:
                    cur.execute(f"SELECT * FROM {table} ORDER BY 1")
                    student_after[table] = {
                        "columns": [d[0] for d in cur.description],
                        "rows": [list(r) for r in cur.fetchall()]
                    }
            except Exception as e:
                conn.rollback()
                return {"status": "error", "error": str(e)}

            conn.rollback()
            is_correct = student_after == expected_after
            result = {
                "status": "correct" if is_correct else "incorrect",
                "query_type": "DML",
                "before_state": before_state,
                "student_after": student_after,
            }
            if not is_correct:
                result["expected_after"] = expected_after
            if is_correct:
                result["expected_sql"] = expected_sql

        return result

    except psycopg2.OperationalError as e:
        return {"status": "db_error", "error": f"Could not connect to PostgreSQL: {e}"}
    finally:
        if conn:
            conn.close()
