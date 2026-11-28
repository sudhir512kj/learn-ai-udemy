# API Reference

Complete reference for every public function, tool, and module in `apps/dbms_assistant/`.

---

## `config.py`

Single source of truth for all configuration constants. No functions — import the constants directly.

### `VECTOR_STORE_DIR`
```python
VECTOR_STORE_DIR = "data/dbms"
```
Relative path to the Chroma vector store directory. Resolved relative to the working directory where Streamlit is launched (project root). Must match the `output_dir` argument used when running `pipeline/process_document.py`.

### `PG_CONFIG`
```python
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "postgres",
}
```
Passed directly to `psycopg2.connect(**PG_CONFIG)`. No password field — assumes peer authentication or a `.pgpass` file. Update `user` to match your local Postgres username.

For cloud deployment, replace with environment variable parsing:
```python
from urllib.parse import urlparse
import os
_db = urlparse(os.getenv("DATABASE_URL", ""))
PG_CONFIG = {
    "host": _db.hostname or "localhost",
    "port": _db.port or 5432,
    "dbname": (_db.path or "/postgres").lstrip("/"),
    "user": _db.username or "postgres",
    "password": _db.password or "",
}
```

### `SYSTEM_PROMPT`
Multi-line string injected as the agent's system prompt in `build_agent()`. Contains:
- Tool inventory with one-line descriptions of each tool
- Behavioral guidelines (when to use each tool, what to never reveal, how to handle errors)
- Out-of-scope rejection instruction
- Rule requiring `query_postgres` before any mutating SQL to fetch live schema
- Rule requiring `query_postgres` to gather full db context before any task

The agent reads tool docstrings to decide *how* to call tools, but reads `SYSTEM_PROMPT` to decide *when* to call them and how to behave overall.

---

## `tools.py`

All `@tool` decorated functions registered with the LangGraph agent. Each function's docstring is the agent's decision signal — keep docstrings precise and action-oriented.

### `load_retriever()`
```python
@st.cache_resource
def load_retriever() -> VectorStoreRetriever
```
Initializes and caches the Chroma retriever. Called inside `search_dbms_knowledge` on every invocation, but the `@st.cache_resource` decorator ensures it only runs once per process lifetime.

- Embedding model: `text-embedding-3-small`
- Search type: `mmr` (Maximal Marginal Relevance)
- `k=4` — returns 4 chunks per query
- `lambda_mult=0.7` — 70% relevance, 30% diversity

---

### `search_dbms_knowledge(query)`
```python
@tool
def search_dbms_knowledge(query: str) -> str
```
Retrieves relevant chunks from the DBMS Chroma vector store.

**Parameters**
- `query` — natural language question or topic to search for

**Returns**
Formatted string with each chunk separated by `---`. Each chunk includes:
```
[Page N | Type: theory/code/image]
<chunk text>
```
Returns `"No relevant content found in the course material."` if the vector store returns no results.

**When the agent calls it**
Before answering any conceptual DBMS question. The `SYSTEM_PROMPT` instructs the agent to always call this first for conceptual questions.

**Notes**
- Does not call OpenAI for the retrieval itself — only the embedding model is used (cheap, fast)
- `type` metadata distinguishes theory text, code examples, and image descriptions

---

### `explain_sql(sql_query)`
```python
@tool
def explain_sql(sql_query: str) -> str
```
Breaks down a SQL query clause by clause.

**Parameters**
- `sql_query` — any SQL string (valid or example)

**Returns**
LLM-generated structured explanation covering each clause, expected output, and behavior.

**LLM config**: `gpt-4o-mini`, `temperature=0.0` (deterministic — SQL explanations should be consistent)

**Prompt structure**
```
You are a SQL expert and teacher.
Break down the following SQL query clause by clause...
SQL Query: {sql_query}
```

---

### `generate_quiz(topic)`
```python
@tool
def generate_quiz(topic: str) -> str
```
Generates a 3-question multiple choice quiz.

**Parameters**
- `topic` — DBMS topic string (e.g., `"normalization"`, `"indexing"`, `"transactions"`)

**Returns**
Formatted quiz string with questions, options A–D, correct answer, and explanation per question. Questions are progressively harder.

**LLM config**: `gpt-4o-mini`, `temperature=0.7` (some variation in question phrasing is desirable)

**Output format**
```
Q1. <question>
A) ...  B) ...  C) ...  D) ...
Answer: B
Explanation: ...

Q2. ...
Q3. ...
```

---

### `compare_sql_approaches(sql_query)`
```python
@tool
def compare_sql_approaches(sql_query: str) -> str
```
Shows 1–2 alternative ways to write the same query.

**Parameters**
- `sql_query` — a correct SQL query the student just submitted

**Returns**
For each alternative: the SQL, structural differences from the original, and readability/performance trade-offs.

**LLM config**: `gpt-4o-mini`, `temperature=0.3`

**When the agent calls it**
Proactively after a correct workbook submission, per `SYSTEM_PROMPT` instruction: *"After a correct submission, proactively offer `compare_sql_approaches` to show alternatives."*

---

### `diagnose_sql_error(sql_query, error_message)`
```python
@tool
def diagnose_sql_error(sql_query: str, error_message: str) -> str
```
Translates a raw PostgreSQL error into a beginner-friendly explanation.

**Parameters**
- `sql_query` — the student's SQL that caused the error
- `error_message` — the raw error string from `psycopg2` (e.g., `"syntax error at or near 'FORM'"`)

**Returns**
Three-part explanation:
1. What the error means in plain English
2. Why it occurred in this specific query
3. A directional fix — conceptual guidance without writing the correct SQL

**LLM config**: `gpt-4o-mini`, `temperature=0.0` (error diagnosis should be precise)

**When the agent calls it**
When `ui.py` detects `eval_result["status"] == "error"` and passes the error to the agent with an explicit instruction to use this tool.

---

### `generate_schema_diagram(schema_sql)`
```python
@tool
def generate_schema_diagram(schema_sql: str) -> str
```
Produces a text-based ERD from CREATE TABLE SQL.

**Parameters**
- `schema_sql` — one or more `CREATE TABLE` statements

**Returns**
ASCII ERD showing:
- Each table with columns and data types
- Primary keys (marked `PK`)
- Foreign keys (marked `FK`) with referenced table/column
- Relationship descriptions (one-to-many, etc.)
- 2–3 sentence summary of relationships

**LLM config**: `gpt-4o-mini`, `temperature=0.0`

---

### `generate_flashcards(topic)`
```python
@tool
def generate_flashcards(topic: str) -> str
```
Generates 5 flashcard pairs for a DBMS topic.

**Parameters**
- `topic` — DBMS topic string

**Returns**
5 cards in this format:
```
Card 1
Term: <term>
Definition: <1-2 sentence definition>
Example: <SQL snippet or analogy>
```
Cards are progressively more nuanced (basic definition → subtle distinctions).

**LLM config**: `gpt-4o-mini`, `temperature=0.5`

---

### `create_workbook(topic)`
```python
@tool
def create_workbook(topic: str) -> str
```
Generates a multi-step SQL workbook and stores it in session state.

**Parameters**
- `topic` — SQL topic (e.g., `"SQL joins"`, `"aggregations"`, `"window functions"`)

**Returns**
JSON string with schema and step problems only — no `expected_sql`, no `hints`:
```json
{
  "topic": "...",
  "schema_sql": "CREATE TABLE ...",
  "total_steps": 3,
  "steps": [
    {"step": 1, "query_type": "SELECT", "problem": "..."},
    {"step": 2, "query_type": "SELECT", "problem": "..."},
    {"step": 3, "query_type": "DML",    "problem": "..."}
  ]
}
```
Returns `"Failed to generate workbook: <error>"` if the LLM response is not valid JSON.

**Side effects** (writes to `st.session_state`):
- `active_workbook` — full workbook dict including `expected_sql` and `hints`
- `current_step` → `0`
- `hint_level` → `0`
- `attempts` → `0`
- `step_results` → `[]`

**LLM config**: `gpt-4o-mini`, `temperature=0.3`

**JSON parsing**
Strips markdown code fences (` ```json ... ``` `) before parsing. This handles LLMs that wrap JSON in fences despite being instructed not to.

---

### `query_postgres(sql)`
```python
@tool
def query_postgres(sql: str) -> str
```
Runs a read-only SELECT or introspection query against the connected PostgreSQL database.

**Returns** ASCII table with row count footer, or an error string.

**Mutating SQL guard**: if `sql` matches `_MUTATING` regex, returns a redirect message to use `execute_postgres` instead.

**When the agent calls it**: before any INSERT/UPDATE/DELETE to fetch exact column names and data types; before any database task to understand current state.

---

### `execute_postgres(sql)`
```python
@tool
def execute_postgres(sql: str) -> str
```
Requests human approval to run a mutating SQL statement. The SQL is **not executed** — returns a sentinel string for `ui.py` to detect.

**Returns**
```
PENDING_APPROVAL:<sql>
The above SQL requires your approval. Please approve or reject it in the UI.
```

Does NOT write to `st.session_state` — tools run in a background thread with no Streamlit `ScriptRunContext`. The sentinel is detected by `invoke_agent()` on the main thread.

---


---

## `evaluator.py`

Plain Python functions called directly from `ui.py`. Not registered as agent tools. All PostgreSQL access lives here.

### `_get_table_names(schema_sql)`
```python
def _get_table_names(schema_sql: str) -> list[str]
```
Extracts table names from `CREATE TABLE` statements using regex.

**Parameters**
- `schema_sql` — one or more `CREATE TABLE` statements

**Returns**
List of table name strings. Handles `IF NOT EXISTS` syntax. Case-preserving (returns names as written in SQL).

**Regex**: `r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)"`

**Examples**
```python
_get_table_names("CREATE TABLE orders (id INT)")
# → ["orders"]

_get_table_names("CREATE TABLE IF NOT EXISTS products (id INT)")
# → ["products"]

_get_table_names("CREATE TABLE a (id INT); CREATE TABLE b (id INT)")
# → ["a", "b"]
```

---

### `evaluate_student_sql(student_sql)`
```python
def evaluate_student_sql(student_sql: str) -> dict
```
Runs student SQL against the current workbook step in a rolled-back transaction.

**Parameters**
- `student_sql` — the SQL string submitted by the student

**Returns** — one of four shapes:

**Error (no workbook or step out of bounds)**
```python
{"status": "error", "error": "No active workbook found. Please create a workbook first."}
{"status": "error", "error": "All steps are already completed."}
```

**DB connection failure**
```python
{"status": "db_error", "error": "Could not connect to PostgreSQL: <psycopg2 error>"}
```

**SELECT — correct**
```python
{
    "status": "correct",
    "query_type": "SELECT",
    "student_columns": ["col1", "col2"],
    "student_rows": [[val1, val2], ...],
    "expected_sql": "SELECT ..."   # only included when correct
}
```

**SELECT — incorrect**
```python
{
    "status": "incorrect",
    "query_type": "SELECT",
    "student_columns": [...],
    "student_rows": [...],
    "expected_columns": [...],
    "expected_rows": [...]
}
```

**SELECT — student SQL error**
```python
{"status": "error", "error": "<psycopg2 exception message>"}
```

**DML — correct**
```python
{
    "status": "correct",
    "query_type": "DML",
    "before_state": {"table_name": {"columns": [...], "rows": [...]}},
    "student_after": {"table_name": {"columns": [...], "rows": [...]}},
    "expected_sql": "UPDATE ..."   # only included when correct
}
```

**DML — incorrect**
```python
{
    "status": "incorrect",
    "query_type": "DML",
    "before_state": {...},
    "student_after": {...},
    "expected_after": {...}
}
```

**Correctness logic**
- SELECT: `sorted(student_rows) == sorted(expected_rows) and student_cols == expected_cols`
- DML: `student_after == expected_after` (dict equality, table by table)

**Transaction guarantee**: `conn.rollback()` is always called in the `finally` block. `conn.close()` is also always called in `finally`.

---

### `analyze_query_plan(student_sql)`
```python
def analyze_query_plan(student_sql: str) -> dict
```
Runs `EXPLAIN ANALYZE` on a correct submission and interprets the plan.

**Parameters**
- `student_sql` — the correct SQL just submitted

**Returns**

**Success**
```python
{
    "status": "ok",
    "plan": "Seq Scan on employees  (cost=0.00..1.02 rows=2 width=44)...",
    "interpretation": "PostgreSQL chose a sequential scan because..."
}
```

**Error**
```python
{"status": "error", "error": "<message>"}
{"status": "db_error", "error": "Could not connect to PostgreSQL: <message>"}
```

**Reads from `st.session_state`**: `active_workbook` (for `schema_sql` and `seed_sql`)

**LLM interpretation prompt** asks for:
1. Scan strategy chosen (seq scan, index scan, hash join, etc.)
2. Most expensive operation and why
3. One concrete performance suggestion

**Transaction guarantee**: always rolled back, never persists.

---

### `track_learning_progress()`
```python
def track_learning_progress() -> dict
```
Generates a personalized learning summary after workbook completion.

**Parameters**: none — reads entirely from `st.session_state`

**Reads from `st.session_state`**:
- `active_workbook` — for topic and step problem descriptions
- `step_results` — list of `{correct, attempts, hints_used}` per step

**Returns**

**Success**
```python
{
    "status": "ok",
    "passed": 2,
    "total": 3,
    "total_attempts": 7,
    "total_hints": 3,
    "summary": "You showed strong understanding of GROUP BY... struggled with..."
}
```

**Error**
```python
{"status": "error", "error": "No completed workbook data found."}
```

**LLM prompt** includes per-step breakdown (query type, problem, correct/incorrect, attempts, hints used) and asks for:
1. What the student did well (mastered concepts)
2. Where they struggled (based on attempts and hints)
3. One specific next topic to study

**LLM config**: `gpt-4o-mini`, `temperature=0.3`

---

## `routing.py`

Two lightweight functions that intercept messages before they reach the agent.

### `is_sql_submission(text)`
```python
def is_sql_submission(text: str) -> bool
```
Returns `True` if all three conditions hold:
1. `st.session_state.active_workbook` exists
2. `st.session_state.current_step < len(workbook["steps"])`
3. `text` contains a SQL keyword: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `WITH`

**Regex**: `r"\b(SELECT|INSERT|UPDATE|DELETE|WITH)\b"` (case-insensitive)

**Why `WITH`?** CTEs start with `WITH` — without this, `WITH cte AS (SELECT ...) SELECT ...` would not be detected as a SQL submission.

**Returns `False` when**:
- No active workbook (student hasn't started one)
- All steps completed (prevents re-evaluation after workbook is done)
- Text is a natural language question that happens to contain a SQL keyword (e.g., "What does SELECT do?" — this returns `False` because the regex requires a word boundary, but "SELECT * FROM" returns `True`)

---

### `is_hint_request(text)`
```python
def is_hint_request(text: str) -> bool
```
Returns `True` if `text` contains any hint-seeking phrase.

**Regex**: `r"\b(hint|clue|help me|stuck|don.t know)\b"` (case-insensitive)

The `.` in `don.t` matches both `don't` and `dont`.

**Does not check** whether a workbook is active — hint requests outside a workbook context fall through to `invoke_agent()` in `ui.py`.

---

## `agent.py`

### `build_agent()`
```python
@st.cache_resource
def build_agent() -> CompiledGraph
```
Builds and caches the LangGraph ReAct agent. Called once per process lifetime.

**Configuration**
- Model: `gpt-4o-mini`, `temperature=0.2` (slight creativity for explanations, mostly deterministic)
- Tools: all 8 `@tool` functions from `tools.py`
- Checkpointer: `MemorySaver()` — in-memory, per `thread_id`
- Prompt: `SYSTEM_PROMPT` from `config.py`

**Returns** a compiled LangGraph `CompiledGraph` object.

**Note**: `MemorySaver` is instantiated inside `build_agent()`. Because `@st.cache_resource` caches the return value, the same `MemorySaver` instance (and therefore the same conversation history) persists across all Streamlit reruns for the lifetime of the server process.

---

### `invoke_agent(user_message, thread_id)`
```python
def invoke_agent(user_message: str, thread_id: str) -> tuple[str, str | None]
```
Invokes the agent and returns the final response plus any pending SQL.

**Parameters**
- `user_message` — the message to send
- `thread_id` — LangGraph MemorySaver key

**Returns** `(response, pending_sql)` where `pending_sql` is the SQL string if
`execute_postgres` was called this turn, else `None`. Only scans messages added in the
current invocation (uses `before_count` snapshot) to prevent stale re-triggers.

**Raises** `StopIteration` if no qualifying `AIMessage` is found (caught in `ui.py`).

**Thread config**
```python
config = {"configurable": {"thread_id": thread_id}}
result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
```

---

### `notify_agent_approval(result_message, thread_id)`
```python
def notify_agent_approval(result_message: str, thread_id: str) -> None
```
Injects the approval/rejection outcome into the agent memory without triggering a new LLM call.

Uses `agent.update_state()` not `agent.invoke()` — writes a `HumanMessage` directly into the
MemorySaver checkpoint so the agent knows the action completed, without starting a new ReAct
loop that could trigger another `execute_postgres` call.


---

## `ui.py`

Entry point — run with `streamlit run apps/dbms_assistant/ui.py`. Not importable as a module (Streamlit executes it as a script). No public functions.

### Sidebar rendering
Runs unconditionally on every rerun. Reads `st.session_state` to render:
- **Session switcher**: dropdown of all named sessions + New Session button. Switching calls `_switch_session()` which saves current state and loads the selected session.
- Progress bar: `completed / total` steps
- Per-step status icons (✅ correct, ❌ incorrect, 🔵 current, ⬜ pending)
- Current problem statement and query type
- Schema expander with `st.code(schema_sql, language="sql")`
- Hint button: increments `hint_level` and calls `st.rerun()`
- Revealed hints displayed as `st.warning()` blocks
- Completion summary with `track_learning_progress()` result
- "Start New Workbook" button that clears all workbook session state keys

### Chat rendering
- Renders all messages from `st.session_state.messages`
- Starter prompt buttons set `st.session_state.pending_input` and call `st.rerun()`
- `pending_input` is consumed (popped) at the top of the input handling block

### Input handling
```python
if is_sql_submission(user_input):
    # evaluate → agent feedback → optionally analyze_query_plan
elif is_hint_request(user_input):
    # serve from session_state
else:
    # invoke_agent
```

After every response, `st.session_state.messages.append(AIMessage(...))` and `st.rerun()` is called to re-render the chat with the new message.
