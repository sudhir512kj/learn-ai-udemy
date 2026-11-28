# Testing Guide

## Philosophy

The test suite has one hard constraint: **zero API cost**. Every OpenAI call, Chroma query, and PostgreSQL connection is mocked. This means:

- Tests run in ~2 seconds with no network access
- Tests pass in CI without any secrets configured
- Tests are deterministic — no flaky LLM responses

47 tests across 9 classes cover all business logic in `tools.py`, `evaluator.py`, `routing.py`, and `agent.py`. The Streamlit UI (`ui.py`) and intro chatbot (`app.py`) are excluded from coverage measurement — they are Streamlit entry points that require a running server to test meaningfully.

---

## Running Tests

```bash
source venv/bin/activate

# Run all tests
pytest tests/ -v

# Run a single class
pytest tests/ -v -k TestEvaluateStudentSql

# Run with coverage report
pytest tests/ --cov=apps --cov-report=term-missing --cov-config=pytest.ini

# Run a single test
pytest tests/ -v -k test_select_correct_answer
```

Coverage threshold is 70% (set in `pytest.ini`). Current coverage by module:

| Module | Coverage | Notes |
|---|---|---|
| `config.py` | 100% | Constants only |
| `routing.py` | 100% | Fully tested |
| `tools.py` | 80% | `load_retriever` init lines excluded (cached) |
| `agent.py` | 78% | Agent invocation lines require mock setup |
| `evaluator.py` | 62% | `analyze_query_plan` and `track_learning_progress` not yet tested |

---

## `tests/conftest.py` — Streamlit Stub

The biggest challenge in testing this codebase is that `tools.py`, `evaluator.py`, and `routing.py` all import `streamlit` at module level. Streamlit raises errors when imported outside a running server context.

The solution is to stub `streamlit` in `sys.modules` before any test module is imported:

```python
# conftest.py runs before any test collection

class _SessionState(dict):
    """Dict with attribute-style access — mirrors st.session_state behavior."""
    def __getattr__(self, key):
        try: return self[key]
        except KeyError: raise AttributeError(key)
    def __setattr__(self, key, value): self[key] = value
    def __delattr__(self, key):
        try: del self[key]
        except KeyError: raise AttributeError(key)

_st_stub = MagicMock()
_st_stub.session_state = _SessionState()
_st_stub.cache_resource = lambda fn: fn   # @st.cache_resource becomes a no-op

sys.modules.setdefault("streamlit", _st_stub)
```

Key design decisions:

**`_SessionState` extends `dict`** — this allows both `st.session_state["key"]` and `st.session_state.key` access patterns, matching real Streamlit behavior. Tests can set state with either syntax.

**`cache_resource = lambda fn: fn`** — `@st.cache_resource` becomes a passthrough decorator. This means `load_retriever()` and `build_agent()` are called fresh on every test invocation, which is what we want — no cross-test caching.

**`sys.modules.setdefault`** — uses `setdefault` not direct assignment, so if Streamlit is somehow already imported (e.g., in a future test environment that supports it), the real module is preserved.

### `reset_session_state` fixture

```python
@pytest.fixture(autouse=True)
def reset_session_state():
    import streamlit as st
    st.session_state = _SessionState()
    yield
    st.session_state = _SessionState()
```

`autouse=True` means this runs before and after every single test automatically. This prevents state leakage between tests — a test that sets `active_workbook` won't affect the next test.

---

## Shared Fixtures

### `mock_doc`
A `MagicMock` with `.page_content` and `.metadata` set to realistic values. Used by RAG tests.

```python
@pytest.fixture
def mock_doc():
    doc = MagicMock()
    doc.page_content = "A transaction is an atomic unit of work in a database."
    doc.metadata = {"page": 1, "type": "concept"}
    return doc
```

### `mock_retriever`
A `MagicMock` whose `.invoke()` returns `[mock_doc]`. Passed to `load_retriever` patches.

### `sample_workbook`
A complete workbook dict with 2 steps (1 SELECT, 1 DML). Used by evaluator and routing tests.

```python
{
    "topic": "aggregations",
    "schema_sql": "CREATE TABLE employees (id SERIAL PRIMARY KEY, name TEXT, salary INT)",
    "seed_sql": "INSERT INTO employees VALUES (1,'Alice',70000),(2,'Bob',50000)",
    "steps": [
        {
            "step": 1, "query_type": "SELECT",
            "problem": "Find all employees with salary > 60000",
            "expected_sql": "SELECT * FROM employees WHERE salary > 60000",
            "hints": ["Think about filtering", "Use WHERE clause", "WHERE salary > 60000"]
        },
        {
            "step": 2, "query_type": "DML",
            "problem": "Give all employees a 10% raise",
            "expected_sql": "UPDATE employees SET salary = salary * 1.1",
            "hints": ["Think about UPDATE", "Use SET", "UPDATE employees SET salary = salary * 1.1"]
        }
    ]
}
```

### `_fake_conn(rows, cols)`
Helper function (not a fixture) that builds a fake `psycopg2` connection:

```python
def _fake_conn(rows, cols):
    cur = MagicMock()
    cur.fetchall.return_value = rows
    cur.description = [(col,) for col in cols]
    conn = MagicMock()
    conn.cursor.return_value = cur
    return conn, cur
```

`cur.description` is set as a list of tuples because `psycopg2` cursor descriptions are tuples where `[0]` is the column name. The evaluator accesses `desc[0]` for each item.

---

## Test Classes

### `TestSearchDbmsKnowledge`

Tests the RAG retrieval tool. All tests patch `load_retriever` to avoid Chroma disk access.

**`test_returns_formatted_results`**
Verifies the output contains the page number and chunk content from the mock doc.

**`test_returns_no_content_message_when_empty`**
Verifies the fallback message when the retriever returns an empty list.

**`test_multiple_docs_separated_by_divider`**
Verifies that multiple chunks are joined with `---` separators.

**Patch target**: `apps.dbms_assistant.tools.load_retriever`

---

### `TestExplainSql`

Tests the SQL explanation tool. Patches `ChatOpenAI` to avoid OpenAI API calls.

**`test_returns_llm_explanation`**
Verifies the tool returns the LLM's `.content` and that `llm.invoke` was called exactly once.

**`test_passes_sql_in_prompt`**
Verifies the SQL string appears in the prompt sent to the LLM:
```python
prompt_content = mock_llm.invoke.call_args[0][0][0].content
assert "SELECT id FROM orders" in prompt_content
```
`call_args[0][0][0]` navigates: positional args → first arg (the messages list) → first message → `.content`.

**Patch target**: `apps.dbms_assistant.tools.ChatOpenAI`

---

### `TestGenerateQuiz`

Tests quiz generation. Same pattern as `TestExplainSql`.

**`test_returns_quiz_content`** — verifies `Q1` appears in output.

**`test_topic_included_in_prompt`** — verifies the topic string appears in the LLM prompt.

---

### `TestCreateWorkbook`

The most complex tool test — `create_workbook` has side effects on `st.session_state`.

**`test_returns_schema_and_steps_without_expected_sql`**
The core security test. Parses the returned JSON and asserts that neither `expected_sql` nor `hints` appear in any step:
```python
for step in parsed["steps"]:
    assert "expected_sql" not in step
    assert "hints" not in step
```

**`test_stores_full_workbook_in_session_state`**
Verifies the full workbook (with `expected_sql`) is stored in `st.session_state.active_workbook`:
```python
assert st.session_state["active_workbook"]["steps"][0]["expected_sql"] == (
    sample_workbook["steps"][0]["expected_sql"]
)
```

**`test_strips_markdown_code_fences`**
LLMs sometimes wrap JSON in ` ```json ... ``` ` despite instructions. Verifies the fence-stripping regex works:
```python
fenced = f"```json\n{json.dumps(sample_workbook)}\n```"
mock_llm.invoke.return_value = MagicMock(content=fenced)
result = create_workbook.invoke({"topic": "joins"})
assert "schema_sql" in json.loads(result)
```

**`test_returns_error_on_invalid_json`**
Verifies graceful handling when the LLM returns non-JSON content.

**`test_resets_step_tracking_in_session`**
Sets `current_step=2` and `hint_level=3` before calling `create_workbook`, then verifies both are reset to 0.

---

### `TestGetTableNames`

Unit tests for the `_get_table_names` regex helper. No mocking needed.

| Test | Input | Expected |
|---|---|---|
| `test_single_table` | `CREATE TABLE orders (...)` | `["orders"]` |
| `test_multiple_tables` | Two CREATE TABLE statements | `["customers", "orders"]` |
| `test_if_not_exists` | `CREATE TABLE IF NOT EXISTS products (...)` | `["products"]` |
| `test_case_insensitive` | `create table Employees (...)` | `["Employees"]` |
| `test_empty_sql` | `""` | `[]` |

---

### `TestEvaluateStudentSql`

The largest test class — 9 tests covering all evaluation paths. All tests patch `psycopg2.connect`.

**`test_returns_error_when_no_active_workbook`**
Calls `evaluate_student_sql` with no workbook in session state. Verifies `status == "error"`.

**`test_returns_error_when_all_steps_completed`**
Sets `current_step=2` on a 2-step workbook. Verifies `status == "error"` with "completed" in message.

**`test_db_connection_failure`**
Patches `psycopg2.connect` to raise `psycopg2.OperationalError`. Verifies `status == "db_error"`.

**`test_select_correct_answer`**
The happy path for SELECT evaluation:
```python
rows = [(1, "Alice", 70000)]
cols = ["id", "name", "salary"]
conn, cur = _fake_conn(rows, cols)
cur.fetchall.side_effect = [rows, rows]  # expected then student — same rows
```
Verifies `status == "correct"`, `query_type == "SELECT"`, `"expected_sql" in result`, and `conn.rollback.assert_called_once()`.

**`test_select_incorrect_answer`**
Sets `cur.fetchall.side_effect = [expected_rows, student_rows]` where student returns extra rows. Verifies `status == "incorrect"`, `"expected_sql" not in result`, `"expected_rows" in result`.

**`test_select_student_sql_error`**
Uses `cur.execute.side_effect = [None, None, None, Exception("syntax error")]` — first 3 executes succeed (schema, seed, expected), 4th (student) raises. Verifies `status == "error"`.

**`test_rollback_always_called`**
Verifies `conn.rollback.assert_called()` even on the happy path.

**`test_connection_closed_on_exception`**
Sets `cur.execute.side_effect = Exception("unexpected mid-query error")` to trigger the `finally` block. Verifies `conn.close.assert_called_once()`. Note: this test uses `pytest.raises` because the exception propagates (it's not a `psycopg2.OperationalError`).

**`test_dml_correct_answer`**
Sets `current_step=1` (the DML step). Uses `cur.fetchall.side_effect = [before, after, after]` — before state, expected after, student after (same). Verifies `status == "correct"`, `query_type == "DML"`.

**`test_dml_incorrect_answer`**
Uses `cur.fetchall.side_effect = [before, expected_after, student_after]` where student_after differs. Verifies `status == "incorrect"`, `"expected_after" in result`.

---

### `TestIsSqlSubmission`

**`test_returns_false_without_active_workbook`**
No session state setup — verifies `False` even for valid SQL.

**`test_detects_sql_keywords`** (parametrized)
Sets up a valid workbook at step 0, then tests 5 SQL patterns:
- `SELECT * FROM orders`
- `INSERT INTO orders VALUES (1)`
- `UPDATE orders SET status = 'closed'`
- `DELETE FROM orders WHERE id = 1`
- `WITH cte AS (SELECT 1) SELECT * FROM cte`

**`test_returns_false_when_all_steps_done`**
Sets `current_step=2` on a 2-step workbook. Verifies `False`.

**`test_rejects_non_sql`** (parametrized)
Tests 3 natural language strings that should return `False`.

---

### `TestIsHintRequest`

**`test_detects_hint_requests`** (parametrized)
Tests 5 hint-seeking phrases: `"give me a hint"`, `"I need a clue"`, `"help me please"`, `"I'm stuck"`, `"I don't know what to do"`.

**`test_rejects_non_hint_text`** (parametrized)
Tests 3 non-hint strings: SQL query, conceptual question, workbook request.

---

### `TestInvokeAgent`

**`test_returns_last_ai_message`**
Patches `build_agent` to return a mock agent whose `.invoke()` returns a message list with one `HumanMessage` and one `AIMessage`. Verifies the `AIMessage` content is returned as the first element of the tuple and `pending_sql` is `None`.

**`test_skips_tool_call_messages`**
Creates an `AIMessage` with `tool_calls` set (simulating a mid-ReAct tool invocation) followed by a clean `AIMessage`. Verifies only the clean message content is returned:
```python
tool_msg = AIMessage(content="")
tool_msg.tool_calls = [{"name": "search_dbms_knowledge", "args": {}}]
final_msg = AIMessage(content="Final answer.")
mock_agent.invoke.return_value = {"messages": [tool_msg, final_msg]}
result = invoke_agent("explain indexing", "thread-1")
assert result == "Final answer."
```

---

## Adding New Tests

### For a new agent tool

```python
class TestMyNewTool:

    def test_returns_expected_output(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="expected output")
        with patch("apps.dbms_assistant.tools.ChatOpenAI", return_value=mock_llm):
            result = my_new_tool.invoke({"param": "value"})
        assert "expected" in result

    def test_param_in_prompt(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="output")
        with patch("apps.dbms_assistant.tools.ChatOpenAI", return_value=mock_llm):
            my_new_tool.invoke({"param": "test_value"})
        prompt = mock_llm.invoke.call_args[0][0][0].content
        assert "test_value" in prompt
```

### For a new evaluator function

```python
class TestMyEvaluatorFunction:

    def test_happy_path(self, sample_workbook):
        st.session_state["active_workbook"] = sample_workbook
        # set up any other session state needed
        conn, cur = _fake_conn(rows=[(1,)], cols=["id"])
        with patch("apps.dbms_assistant.evaluator.psycopg2.connect", return_value=conn):
            result = my_evaluator_function()
        assert result["status"] == "ok"

    def test_no_workbook(self):
        result = my_evaluator_function()
        assert result["status"] == "error"
```

### Patch path rules

Always patch at the import location, not the definition location:

| What you're patching | Correct patch target |
|---|---|
| `ChatOpenAI` in `tools.py` | `apps.dbms_assistant.tools.ChatOpenAI` |
| `psycopg2.connect` in `evaluator.py` | `apps.dbms_assistant.evaluator.psycopg2.connect` |
| `load_retriever` in `tools.py` | `apps.dbms_assistant.tools.load_retriever` |
| `build_agent` in `agent.py` | `apps.dbms_assistant.agent.build_agent` |
