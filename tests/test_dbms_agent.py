"""
Tests for dbms_assistant
- Zero API cost: all OpenAI, Chroma, and PostgreSQL calls are mocked
- streamlit is stubbed in conftest.py before this module is imported
- Run: pytest tests/ -v
"""

import json
import pytest
import streamlit as st
from unittest.mock import MagicMock, patch

from apps.dbms_assistant.tools import (
    search_dbms_knowledge,
    explain_sql,
    create_workbook,
    compare_sql_approaches,
    diagnose_sql_error,
    generate_schema_diagram,
    query_postgres,
)
from apps.shared.study_tools import generate_quiz, generate_flashcards
from apps.dbms_assistant.evaluator import evaluate_student_sql, _get_table_names
from apps.dbms_assistant.routing import is_sql_submission, is_hint_request
from apps.dbms_assistant.agent import invoke_agent


# ── Shared fixtures ────────────────────────────────────────────────────────────

@pytest.fixture
def mock_doc():
    doc = MagicMock()
    doc.page_content = "A transaction is an atomic unit of work in a database."
    doc.metadata = {"page": 1, "type": "concept"}
    return doc


@pytest.fixture
def mock_retriever(mock_doc):
    r = MagicMock()
    r.invoke.return_value = [mock_doc]
    return r


@pytest.fixture
def sample_workbook():
    return {
        "topic": "aggregations",
        "schema_sql": "CREATE TABLE employees (id SERIAL PRIMARY KEY, name TEXT, salary INT)",
        "seed_sql": "INSERT INTO employees VALUES (1,'Alice',70000),(2,'Bob',50000)",
        "steps": [
            {
                "step": 1,
                "query_type": "SELECT",
                "problem": "Find all employees with salary > 60000",
                "expected_sql": "SELECT * FROM employees WHERE salary > 60000",
                "hints": ["Think about filtering", "Use WHERE clause", "WHERE salary > 60000"]
            },
            {
                "step": 2,
                "query_type": "DML",
                "problem": "Give all employees a 10% raise",
                "expected_sql": "UPDATE employees SET salary = salary * 1.1",
                "hints": ["Think about UPDATE", "Use SET", "UPDATE employees SET salary = salary * 1.1"]
            }
        ]
    }


def _fake_conn(rows, cols):
    """Build a fake psycopg2 connection whose cursor returns given rows/cols."""
    cur = MagicMock()
    cur.fetchall.return_value = rows
    cur.description = [(col,) for col in cols]
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn, cur


# ── 1. search_dbms_knowledge ───────────────────────────────────────────────────

class TestSearchDbmsKnowledge:

    def test_returns_formatted_results(self, mock_retriever, mock_doc):
        with patch("apps.shared.rag_tools._hybrid_retrieve", return_value=[mock_doc]), \
             patch("apps.shared.rag_tools._rerank", return_value=[mock_doc]):
            result = search_dbms_knowledge.invoke({"query": "What is a transaction?"})
        assert "Page 1" in result
        assert mock_doc.page_content in result

    def test_returns_no_content_message_when_empty(self):
        with patch("apps.shared.rag_tools._hybrid_retrieve", return_value=[]):
            result = search_dbms_knowledge.invoke({"query": "unknown topic"})
        assert "No relevant content" in result

    def test_multiple_docs_separated_by_divider(self, mock_doc):
        with patch("apps.shared.rag_tools._hybrid_retrieve", return_value=[mock_doc, mock_doc]), \
             patch("apps.shared.rag_tools._rerank", return_value=[mock_doc, mock_doc]):
            result = search_dbms_knowledge.invoke({"query": "joins"})
        assert "---" in result


# ── 2. explain_sql ─────────────────────────────────────────────────────────────

class TestExplainSql:

    def test_returns_llm_explanation(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="SELECT fetches rows. WHERE filters them.")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = explain_sql.invoke({"sql_query": "SELECT * FROM users WHERE age > 18"})
        assert "SELECT" in result
        mock_llm.invoke.assert_called_once()

    def test_passes_sql_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="explanation")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            explain_sql.invoke({"sql_query": "SELECT id FROM orders"})
        prompt_content = mock_llm.invoke.call_args[0][0][0].content
        assert "SELECT id FROM orders" in prompt_content


# ── 3. generate_quiz ───────────────────────────────────────────────────────────

class TestGenerateQuiz:

    def test_returns_quiz_content(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="Q1. What is normalization?\nA) ...\nAnswer: A")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = generate_quiz.invoke({"topic": "normalization"})
        assert "Q1" in result

    def test_topic_included_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="quiz content")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            generate_quiz.invoke({"topic": "indexing"})
        prompt_content = mock_llm.invoke.call_args[0][0][0].content
        assert "indexing" in prompt_content


# ── 4. create_workbook ─────────────────────────────────────────────────────────

class TestCreateWorkbook:

    def test_returns_schema_and_steps_without_expected_sql(self, sample_workbook):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_workbook))
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):  # noqa: E501
            result = create_workbook.invoke({"topic": "aggregations"})
        parsed = json.loads(result)
        assert "schema_sql" in parsed
        assert "steps" in parsed
        for step in parsed["steps"]:
            assert "expected_sql" not in step
            assert "hints" not in step

    def test_stores_full_workbook_in_session_state(self, sample_workbook):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_workbook))
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            create_workbook.invoke({"topic": "aggregations"})
        assert st.session_state["active_workbook"]["steps"][0]["expected_sql"] == (
            sample_workbook["steps"][0]["expected_sql"]
        )

    def test_strips_markdown_code_fences(self, sample_workbook):
        mock_llm = MagicMock()
        fenced = f"```json\n{json.dumps(sample_workbook)}\n```"
        mock_llm.invoke.return_value = MagicMock(content=fenced)
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = create_workbook.invoke({"topic": "joins"})
        assert "schema_sql" in json.loads(result)

    def test_returns_error_on_invalid_json(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="not valid json at all")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = create_workbook.invoke({"topic": "subqueries"})
        assert "Failed to generate workbook" in result

    def test_resets_step_tracking_in_session(self, sample_workbook):
        st.session_state["current_step"] = 2
        st.session_state["hint_level"] = 3
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_workbook))
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            create_workbook.invoke({"topic": "aggregations"})
        assert st.session_state["current_step"] == 0
        assert st.session_state["hint_level"] == 0


# ── 5. _get_table_names ────────────────────────────────────────────────────────

class TestGetTableNames:

    def test_single_table(self):
        assert _get_table_names("CREATE TABLE orders (id SERIAL PRIMARY KEY)") == ["orders"]

    def test_multiple_tables(self):
        sql = "CREATE TABLE customers (id INT); CREATE TABLE orders (id INT);"
        assert _get_table_names(sql) == ["customers", "orders"]

    def test_if_not_exists(self):
        assert _get_table_names("CREATE TABLE IF NOT EXISTS products (id INT)") == ["products"]

    def test_case_insensitive(self):
        assert _get_table_names("create table Employees (id int)") == ["Employees"]

    def test_empty_sql(self):
        assert _get_table_names("") == []


# ── 6. evaluate_student_sql ────────────────────────────────────────────────────

class TestEvaluateStudentSql:

    def test_returns_error_when_no_active_workbook(self):
        result = evaluate_student_sql("SELECT 1")
        assert result["status"] == "error"
        assert "No active workbook" in result["error"]

    def test_returns_error_when_all_steps_completed(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 2  # beyond last step index 1
        result = evaluate_student_sql("SELECT 1")
        assert result["status"] == "error"
        assert "completed" in result["error"]

    def test_db_connection_failure(self, sample_workbook):
        import psycopg2
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", side_effect=psycopg2.OperationalError("refused")):
            result = evaluate_student_sql("SELECT 1")
        assert result["status"] == "db_error"
        assert "PostgreSQL" in result["error"]

    def test_select_correct_answer(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        rows = [(1, "Alice", 70000)]
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(rows, cols)
        cur.fetchall.side_effect = [rows, rows]  # expected then student
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = evaluate_student_sql("SELECT * FROM employees WHERE salary > 60000")
        assert result["status"] == "correct"
        assert result["query_type"] == "SELECT"
        assert "expected_sql" in result
        conn.rollback.assert_called_once()

    def test_select_incorrect_answer(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        expected_rows = [(1, "Alice", 70000)]
        student_rows = [(1, "Alice", 70000), (2, "Bob", 50000)]
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(expected_rows, cols)
        cur.fetchall.side_effect = [expected_rows, student_rows]
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = evaluate_student_sql("SELECT * FROM employees")
        assert result["status"] == "incorrect"
        assert "expected_sql" not in result
        assert "expected_rows" in result

    def test_select_student_sql_error(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        rows = [(1, "Alice", 70000)]
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(rows, cols)
        # schema, seed, expected succeed; student execute raises
        cur.execute.side_effect = [None, None, None, Exception("syntax error")]
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = evaluate_student_sql("SELEC broken")
        assert result["status"] == "error"
        assert "syntax error" in result["error"]

    def test_rollback_always_called(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        rows = [(1, "Alice", 70000)]
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(rows, cols)
        cur.fetchall.side_effect = [rows, rows]
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            evaluate_student_sql("SELECT * FROM employees WHERE salary > 60000")
        conn.rollback.assert_called()

    def test_connection_closed_on_exception(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        conn = MagicMock()
        conn.autocommit = False
        conn.cursor.return_value.execute.side_effect = Exception("unexpected mid-query error")
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            with pytest.raises(Exception, match="unexpected mid-query error"):
                evaluate_student_sql("SELECT 1")
        conn.close.assert_called_once()

    def test_dml_correct_answer(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 1  # DML step
        before = [(1, "Alice", 70000), (2, "Bob", 50000)]
        after = [(1, "Alice", 77000), (2, "Bob", 55000)]
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(before, cols)
        cur.fetchall.side_effect = [before, after, after]
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = evaluate_student_sql("UPDATE employees SET salary = salary * 1.1")
        assert result["status"] == "correct"
        assert result["query_type"] == "DML"
        assert "expected_sql" in result

    def test_dml_incorrect_answer(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 1
        before = [(1, "Alice", 70000), (2, "Bob", 50000)]
        expected_after = [(1, "Alice", 77000), (2, "Bob", 55000)]
        student_after = [(1, "Alice", 70000), (2, "Bob", 50000)]  # no change
        cols = ["id", "name", "salary"]
        conn, cur = _fake_conn(before, cols)
        cur.fetchall.side_effect = [before, expected_after, student_after]
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = evaluate_student_sql("SELECT 1")
        assert result["status"] == "incorrect"
        assert "expected_sql" not in result
        assert "expected_after" in result


# ── 7. is_sql_submission ───────────────────────────────────────────────────────

class TestIsSqlSubmission:

    def test_returns_false_without_active_workbook(self):
        assert is_sql_submission("SELECT * FROM users") is False

    @pytest.mark.parametrize("sql", [
        "SELECT * FROM orders",
        "INSERT INTO orders VALUES (1)",
        "UPDATE orders SET status = 'closed'",
        "DELETE FROM orders WHERE id = 1",
        "WITH cte AS (SELECT 1) SELECT * FROM cte",
    ])
    def test_detects_sql_keywords(self, sql, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        assert is_sql_submission(sql) is True

    def test_returns_false_when_all_steps_done(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 2
        assert is_sql_submission("SELECT 1") is False

    @pytest.mark.parametrize("text", [
        "What is normalization?",
        "Give me a hint",
        "Can you explain joins?",
    ])
    def test_rejects_non_sql(self, text, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        st.session_state["current_step"] = 0
        assert is_sql_submission(text) is False


# ── 8. is_hint_request ────────────────────────────────────────────────────────

class TestIsHintRequest:

    @pytest.mark.parametrize("text", [
        "give me a hint",
        "I need a clue",
        "help me please",
        "I'm stuck",
        "I don't know what to do",
    ])
    def test_detects_hint_requests(self, text):
        assert is_hint_request(text) is True

    @pytest.mark.parametrize("text", [
        "SELECT * FROM orders",
        "What is a primary key?",
        "Create a workbook on joins",
    ])
    def test_rejects_non_hint_text(self, text):
        assert is_hint_request(text) is False


# ── 9. invoke_agent ────────────────────────────────────────────────────────────

class TestInvokeAgent:

    def test_returns_last_ai_message(self):
        from langchain_core.messages import AIMessage, HumanMessage
        mock_agent = MagicMock()
        mock_agent.invoke.return_value = {
            "messages": [
                HumanMessage(content="What is a join?"),
                AIMessage(content="A join combines rows from two tables."),
            ]
        }
        with patch("apps.shared.agent_builder.build_agent", return_value=mock_agent):
            result, pending_sql = invoke_agent("What is a join?", "thread-1")
        assert result == "A join combines rows from two tables."
        assert pending_sql is None

    def test_skips_tool_call_messages(self):
        from langchain_core.messages import AIMessage
        tool_msg = AIMessage(content="")
        tool_msg.tool_calls = [{"name": "search_dbms_knowledge", "args": {}}]
        final_msg = AIMessage(content="Final answer.")
        mock_agent = MagicMock()
        mock_agent.invoke.return_value = {"messages": [tool_msg, final_msg]}
        with patch("apps.shared.agent_builder.build_agent", return_value=mock_agent):
            result, pending_sql = invoke_agent("explain indexing", "thread-1")
        assert result == "Final answer."
        assert pending_sql is None


# ── 10. generate_flashcards (shared) ──────────────────────────────────────────

class TestGenerateFlashcards:

    def test_returns_flashcard_content(self):
        import json as _json
        mock_llm = MagicMock()
        card = {"term": "ACID", "definition": "Atomicity, Consistency, Isolation, Durability",
                "example": "A bank transfer"}
        mock_llm.invoke.return_value = MagicMock(
            content=_json.dumps({"topic": "transactions", "cards": [card]})
        )
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = generate_flashcards.invoke({"topic": "transactions"})
        data = _json.loads(result)
        assert data["topic"] == "transactions"
        assert len(data["cards"]) == 1
        assert data["cards"][0]["term"] == "ACID"

    def test_topic_included_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content='{"topic": "indexing", "cards": []}')
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            generate_flashcards.invoke({"topic": "indexing"})
        prompt_content = mock_llm.invoke.call_args[0][0][0].content
        assert "indexing" in prompt_content

    def test_parses_plain_text_fallback(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=(
            "Indexing\n\n"
            "Definition: A data structure for fast retrieval.\n"
            "Example: Index on employee_id.\n"
        ))
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = generate_flashcards.invoke({"topic": "indexing"})
        import json
        data = json.loads(result)
        assert data["topic"] == "indexing"
        assert data["cards"][0]["term"] == "Indexing"

    def test_system_prompt_requires_verbatim_json_output(self):
        """Both agent system prompts must instruct the agent to pass flashcard JSON verbatim."""
        from apps.dbms_assistant.config import SYSTEM_PROMPT as DBMS_PROMPT
        from apps.networking_assistant.config import SYSTEM_PROMPT as NET_PROMPT
        for prompt in (DBMS_PROMPT, NET_PROMPT):
            assert "verbatim" in prompt or "EXACTLY as-is" in prompt or "MUST output" in prompt


# ── 11. compare_sql_approaches ───────────────────────────────────────────────

class TestCompareSqlApproaches:

    def test_returns_alternatives(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="Alternative 1: use CTE")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = compare_sql_approaches.invoke({"sql_query": "SELECT * FROM orders"})
        assert "Alternative" in result

    def test_sql_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="alternatives")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            compare_sql_approaches.invoke({"sql_query": "SELECT id FROM orders"})
        assert "SELECT id FROM orders" in mock_llm.invoke.call_args[0][0][0].content


# ── 12. diagnose_sql_error ────────────────────────────────────────────────────

class TestDiagnoseSqlError:

    def test_returns_diagnosis(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="The error means column does not exist.")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = diagnose_sql_error.invoke({
                "sql_query": "SELECT x FROM t",
                "error_message": 'column "x" does not exist',
            })
        assert "error" in result.lower()

    def test_error_and_sql_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="diagnosis")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            diagnose_sql_error.invoke({
                "sql_query": "SELECT bad FROM t",
                "error_message": "syntax error",
            })
        prompt = mock_llm.invoke.call_args[0][0][0].content
        assert "SELECT bad FROM t" in prompt
        assert "syntax error" in prompt


# ── 13. generate_schema_diagram ───────────────────────────────────────────────

class TestGenerateSchemaDiagram:

    def test_returns_diagram(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="+----+\n| id |\n+----+")
        with patch("apps.shared.llm.get_llm", return_value=mock_llm):
            result = generate_schema_diagram.invoke(
                {"schema_sql": "CREATE TABLE orders (id INT PRIMARY KEY)"}
            )
        assert "+" in result


# ── 14. query_postgres ────────────────────────────────────────────────────────

class TestQueryPostgres:

    def test_redirects_mutating_sql(self):
        result = query_postgres.invoke({"sql": "INSERT INTO t VALUES (1)"})
        assert "execute_postgres" in result

    def test_returns_no_rows_message(self):
        conn = MagicMock()
        cur = MagicMock()
        cur.description = [("id",)]
        cur.fetchall.return_value = []
        conn.cursor.return_value = cur
        with patch("apps.dbms_assistant.tools.psycopg2.connect", return_value=conn):
            result = query_postgres.invoke({"sql": "SELECT id FROM t"})
        assert "no rows" in result

    def test_returns_formatted_table(self):
        conn = MagicMock()
        cur = MagicMock()
        cur.description = [("id",), ("name",)]
        cur.fetchall.return_value = [(1, "Alice")]
        conn.cursor.return_value = cur
        with patch("apps.dbms_assistant.tools.psycopg2.connect", return_value=conn):
            result = query_postgres.invoke({"sql": "SELECT id, name FROM t"})
        assert "Alice" in result
        assert "(1 row)" in result

    def test_connection_error(self):
        import psycopg2
        with patch(
            "apps.dbms_assistant.tools.psycopg2.connect",
            side_effect=psycopg2.OperationalError("refused"),
        ):
            result = query_postgres.invoke({"sql": "SELECT 1"})
        assert "Connection error" in result


class TestSharedInvokeAgent:

    def test_detects_pending_approval_sentinel(self):
        from langchain_core.messages import AIMessage, ToolMessage
        from apps.shared.agent_builder import invoke_agent as shared_invoke

        tool_msg = ToolMessage(
            content="PENDING_APPROVAL:INSERT INTO t VALUES (1)\nneeds approval",
            tool_call_id="1",
        )
        final_msg = AIMessage(content="Awaiting your approval.")
        mock_agent = MagicMock()
        mock_agent.get_state.return_value = MagicMock(values={"messages": []})
        mock_agent.invoke.return_value = {"messages": [tool_msg, final_msg]}

        with patch("apps.shared.agent_builder.build_agent", return_value=mock_agent):
            response, pending = shared_invoke(
                "insert a row", "t-1", "prompt", (),
                pending_approval_prefix="PENDING_APPROVAL:",
            )
        assert pending == "INSERT INTO t VALUES (1)"
        assert response == "Awaiting your approval."

    def test_no_pending_when_prefix_empty(self):
        from langchain_core.messages import AIMessage, ToolMessage
        from apps.shared.agent_builder import invoke_agent as shared_invoke

        tool_msg = ToolMessage(
            content="PENDING_APPROVAL:INSERT INTO t VALUES (1)",
            tool_call_id="1",
        )
        final_msg = AIMessage(content="Done.")
        mock_agent = MagicMock()
        mock_agent.get_state.return_value = MagicMock(values={"messages": []})
        mock_agent.invoke.return_value = {"messages": [tool_msg, final_msg]}

        with patch("apps.shared.agent_builder.build_agent", return_value=mock_agent):
            response, pending = shared_invoke(
                "do something", "t-1", "prompt", (), pending_approval_prefix="",
            )
        assert pending is None
        assert response == "Done."

    def test_notify_agent_approval_calls_update_state(self):
        from apps.shared.agent_builder import notify_agent_approval

        mock_agent = MagicMock()
        with patch("apps.shared.agent_builder.build_agent", return_value=mock_agent):
            notify_agent_approval("approved", "t-1", "prompt", ())
        mock_agent.update_state.assert_called_once()
