# Testing Guide

## Philosophy

The test suite has one hard constraint: **zero API cost**. Every Bedrock/OpenAI call, Chroma query, PostgreSQL connection, and Modal container invocation is mocked. This means:

- Tests run in ~2 seconds with no network access
- Tests pass in CI without any AWS credentials, OpenAI keys, or Modal tokens
- Tests are deterministic — no flaky LLM responses

104 tests across 2 test files cover all business logic in both agents. The Streamlit UI pages, `apps/home.py`, and `apps/shared/llm.py` are excluded from coverage measurement.

---

## Running Tests

```bash
source venv/bin/activate

# Run all tests
pytest tests/ -v

# Run a single file
pytest tests/test_dbms_agent.py -v
pytest tests/test_networking_agent.py -v

# Run a single class
pytest tests/ -v -k TestEvaluateStudentSql

# Run with coverage report
pytest tests/ --cov=apps --cov-report=term-missing --cov-config=pytest.ini
```

Coverage threshold is 70% (set in `pytest.ini`). Current overall coverage: **85%**.

| Module | Coverage |
|---|---|
| `apps/dbms_assistant/` | ~85% |
| `apps/networking_assistant/` | ~85% |
| `apps/shared/agent_builder.py` | ~80% |
| `apps/shared/rag_tools.py` | ~80% |
| `apps/shared/study_tools.py` | ~85% |
| `apps/shared/sandbox.py` | ~75% |
| `apps/shared/llm.py` | excluded (provider switching) |
| `apps/pages/*`, `apps/home.py` | excluded (Streamlit entry points) |

---

## `tests/conftest.py` — Stubs and Fixtures

The conftest stubs all heavy dependencies at `sys.modules` level before any test module is imported:

```python
# Stub streamlit
_st_stub = MagicMock()
_st_stub.session_state = _SessionState()
_st_stub.cache_resource = lambda fn: fn   # @st.cache_resource becomes a no-op
sys.modules.setdefault("streamlit", _st_stub)

# Stub all heavy optional dependencies
for _mod in ("langchain_aws", "boto3", "botocore", "paramiko", "modal"):
    sys.modules.setdefault(_mod, MagicMock())
```

Stubbing `modal` means `apps/shared/sandbox.py` can be imported in tests without Modal installed. Since `USE_MODAL` defaults to `false`, the `@sandboxed` decorator is a passthrough in all tests — no Modal calls are ever made.

Key design decisions:

**`_SessionState` extends `dict`** — supports both `st.session_state["key"]` and `st.session_state.key` access patterns.

**`cache_resource = lambda fn: fn`** — `@st.cache_resource` becomes a passthrough. `load_retriever()` and `build_agent()` are called fresh on every test invocation.

**`sys.modules.setdefault`** — preserves any real module already imported.

### `reset_session_state` fixture

```python
@pytest.fixture(autouse=True)
def reset_session_state():
    import streamlit as st
    st.session_state = _SessionState()
    yield
    st.session_state = _SessionState()
```

`autouse=True` runs before and after every test. Prevents state leakage between tests.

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

## Test Files

### `tests/test_dbms_agent.py` — 61 tests

| Class | Tests |
|---|---|
| `TestSearchDbmsKnowledge` | RAG retrieval, empty results, multi-doc formatting |
| `TestExplainSql` | LLM call, prompt content |
| `TestGenerateQuiz` | Quiz content, topic in prompt |
| `TestCreateWorkbook` | Solution hiding, session state, JSON parsing, fence stripping |
| `TestGetTableNames` | Single/multi table, IF NOT EXISTS, case insensitivity |
| `TestEvaluateStudentSql` | Correct/incorrect SELECT, DML, errors, rollback, connection close |
| `TestIsSqlSubmission` | SQL keyword detection, workbook state checks |
| `TestIsHintRequest` | Hint phrase detection |
| `TestInvokeAgent` | Last AI message extraction, tool call skipping |

### `tests/test_networking_agent.py` — 43 tests

| Class | Tests |
|---|---|
| `TestSimulateSubnetCalculation` | CIDR parsing, host counts, subnet splitting, invalid input |
| `TestCreateNetworkingWorkbook` | Solution hiding, session state, JSON parsing, fence stripping |
| `TestEvaluateNetworkingAnswer` | Score ≥80 = correct, score <80 = incorrect, key points hit/missed |
| `TestNetTrackLearningProgress` | Summary generation, no workbook error |
| `TestIsWorkbookAnswer` | Active workbook check, short input rejection, question rejection |
| `TestNetIsHintRequest` | Hint phrase detection |

---

## Patch Pattern

All modules use `import apps.shared.llm as _llm` (not `from ... import get_llm`). This means patching `apps.shared.llm.get_llm` correctly intercepts all LLM calls regardless of which module makes them.

```python
# Correct — patches the module-level reference
with patch("apps.shared.llm.get_llm", return_value=mock_llm):
    result = explain_sql.invoke({"sql_query": "SELECT 1"})

# Wrong — would not intercept calls in tools.py
with patch("apps.dbms_assistant.tools.get_llm", ...):
    ...
```

### Full patch target reference

| What you're patching | Correct patch target |
|---|---|
| LLM in any tool | `apps.shared.llm.get_llm` |
| `psycopg2.connect` in DBMS evaluator | `apps.dbms_assistant.evaluator.psycopg2.connect` |
| `load_retriever` in DBMS tools | `apps.dbms_assistant.tools.load_retriever` |
| `build_agent` in DBMS agent | `apps.dbms_assistant.agent.build_agent` |
| RAG retriever in networking tools | `apps.networking_assistant.tools.load_retriever` |
