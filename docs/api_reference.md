# API Reference

Complete reference for every public function, tool, and module across all agents.

---

## `apps/shared/llm.py`

### `get_llm(temperature)`
```python
def get_llm(temperature: float = 0.2) -> BaseChatModel
```
Returns a LangChain chat model based on the `LLM_PROVIDER` env var.

- `bedrock` (default) — `ChatBedrockConverse` with Claude 3.5 Haiku. Credentials from `~/.aws/credentials` or instance role.
- `openai` — `ChatOpenAI` with GPT-4o-mini. Requires `OPENAI_API_KEY`.

All tools use `import apps.shared.llm as _llm` then `_llm.get_llm()` so tests can patch `apps.shared.llm.get_llm` in one place to intercept all LLM calls across all modules.

---

## `apps/shared/sandbox.py`

### `sandboxed(fn)`
```python
def sandboxed(fn: Callable) -> Callable
```
Decorator that optionally runs a tool in an isolated Modal container.

- `USE_MODAL=false` (default) — returns `fn` unchanged. Zero overhead, zero Modal dependency.
- `USE_MODAL=true` — wraps `fn` in a Modal `@app.function` with an isolated image, injects the appropriate secret (`aws-bedrock-secret` or `openai-secret`), and calls `.remote()` on each invocation.

Only decorate tools that are pure compute with no `st.session_state` access. Tools that write to session state (`create_workbook`, `create_networking_workbook`) or need `PG_CONFIG` (`query_postgres`, `execute_postgres`) must run in-process.

---

## `apps/shared/rag_tools.py`

### `make_search_tool(name, description, vector_store_dir)`
```python
def make_search_tool(name: str, description: str, vector_store_dir: str) -> tool
```
Factory that returns a LangChain `@tool` implementing the full hybrid RAG pipeline.

**Pipeline**: `_hybrid_retrieve` → `_rerank` → `_replace_with_window`

#### `_hybrid_retrieve(query, vector_store_dir, candidate_k=10)`
Fetches candidates from dense (Chroma `similarity_search`) and BM25 (`BM25Retriever`) retrievers, merges via reciprocal rank fusion.

#### `_rerank(query, docs, top_n=4)`
Cross-encoder reranker using `cross-encoder/ms-marco-MiniLM-L-2-v2` via LlamaIndex `SentenceTransformerRerank`. Converts LangChain `Document` objects to LlamaIndex `NodeWithScore`, reranks, converts back.

#### `_replace_with_window(docs)`
Replaces bare sentence content with its surrounding 3-sentence window if the `window` metadata key is present (set by `SentenceWindowNodeParser` during ingestion).

#### `_reciprocal_rank_fusion(dense_docs, bm25_docs, k=60)`
Merges two ranked lists using RRF scores: `score = Σ 1/(k + rank)`. Deduplicates by `page_content`.

---

## `apps/shared/study_tools.py`

Subject-agnostic tools registered in both agents.

### `generate_quiz(topic)`
```python
@tool
@sandboxed
def generate_quiz(topic: str) -> str
```
Generates a 3-question MCQ on any topic. Questions are progressively harder with answers and explanations.

**LLM config**: `temperature=0.7`

**Output format**
```
Q1. <question>
A) ...  B) ...  C) ...  D) ...
Answer: B
Explanation: ...
```

---

### `generate_flashcards(topic)`
```python
@tool
@sandboxed
def generate_flashcards(topic: str) -> str
```
Generates 5 flashcard pairs (term → definition + example), progressively more nuanced.

**LLM config**: `temperature=0.5`

**Returns** a JSON string:
```json
{"topic": "...", "cards": [{"term": "...", "definition": "...", "example": "..."}]}
```

Includes a `_parse_plain_text_flashcards()` fallback parser that handles two layouts the LLM commonly produces when it ignores JSON instructions:
- **Layout A**: term + `Definition:` + `Example:` in the same block
- **Layout B**: term alone in one block, `Definition:` + `Example:` in the next block (peeks ahead)

Strips markdown code fences and extracts embedded JSON from prose before falling back to the plain-text parser.

**Agent output rule**: Both DBMS and Networking `SYSTEM_PROMPT` instruct the agent to pass the raw JSON return value verbatim to the frontend — no rewording, no bullet points. The agent may prepend one short sentence (e.g. "Here are your flashcards:") but the JSON must appear unchanged on its own line immediately after. This is required for the React `FlashcardCarousel` component to parse and render the cards.

---

## `apps/shared/agent_builder.py`

### `build_agent(system_prompt, tools)`
```python
@st.cache_resource
def build_agent(system_prompt: str, tools: tuple) -> CompiledGraph
```
Builds and caches the LangGraph ReAct agent. Called once per process lifetime per subject.

**Configuration**
- Model: `get_llm(temperature=0.2)` — Bedrock Claude 3.5 Haiku or OpenAI GPT-4o-mini
- Checkpointer: `MemorySaver()` — in-memory, per `thread_id`
- Prompt: `system_prompt` passed in from subject `config.py`

`tools` is a `tuple` (not list) for `@st.cache_resource` hashability.

---

## `apps/dbms_assistant/config.py`

Single source of truth for DBMS configuration constants.

### `VECTOR_STORE_DIR`
```python
VECTOR_STORE_DIR = "data/dbms"
```
Relative path to the DBMS Chroma vector store directory.

### `PG_CONFIG`
```python
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "postgres",
}
```
Passed directly to `psycopg2.connect(**PG_CONFIG)`. For cloud deployment, replace with `DATABASE_URL` env var parsing.

### `SYSTEM_PROMPT`
Multi-line string injected as the agent's system prompt. Contains tool inventory, behavioral guidelines, out-of-scope rejection instruction, and rules for when to call `query_postgres`.

---

## `apps/dbms_assistant/tools.py`

### `search_dbms_knowledge(query)`
```python
@tool
def search_dbms_knowledge(query: str) -> str
```
Retrieves relevant chunks from the DBMS Chroma vector store using the hybrid RAG pipeline: BM25+dense → RRF → cross-encoder rerank → sentence window replacement.

**Returns** formatted string with chunks separated by `---`. Each chunk includes page number and type metadata. Returns `"No relevant content found in the course material."` if empty.

---

### `explain_sql(sql_query)`
```python
@tool
@sandboxed
def explain_sql(sql_query: str) -> str
```
Breaks down a SQL query clause by clause. Covers expected output and behavior.

**LLM config**: `temperature=0.0`

---

### `compare_sql_approaches(sql_query)`
```python
@tool
@sandboxed
def compare_sql_approaches(sql_query: str) -> str
```
Shows 1–2 alternative ways to write the same query (subquery vs JOIN vs CTE) with structural differences and trade-offs.

**LLM config**: `temperature=0.3`

---

### `diagnose_sql_error(sql_query, error_message)`
```python
@tool
@sandboxed
def diagnose_sql_error(sql_query: str, error_message: str) -> str
```
Translates a raw PostgreSQL error into a beginner-friendly explanation with a directional fix — no correct SQL revealed.

**LLM config**: `temperature=0.0`

---

### `generate_schema_diagram(schema_sql)`
```python
@tool
@sandboxed
def generate_schema_diagram(schema_sql: str) -> str
```
Produces a text-based ERD from CREATE TABLE SQL showing columns, data types, PKs, FKs, and relationships.

**LLM config**: `temperature=0.0`

---

### `create_workbook(topic)`
```python
@tool
def create_workbook(topic: str) -> str
```
Generates a multi-step SQL workbook and stores it in session state. Runs in-process (writes to `st.session_state`).

**Returns** JSON with schema and step problems only — no `expected_sql`, no `hints`:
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

**Side effects** (writes to `st.session_state`):
- `active_workbook` — full workbook including `expected_sql` and `hints`
- `current_step` → `0`, `hint_level` → `0`, `attempts` → `0`, `step_results` → `[]`

**LLM config**: `temperature=0.3`. Strips markdown code fences before JSON parsing.

---

### `query_postgres(sql)`
```python
@tool
def query_postgres(sql: str) -> str
```
Runs a read-only SELECT or introspection query against PostgreSQL. Returns ASCII table with row count footer. Redirects mutating SQL to `execute_postgres`. Runs in-process.

---

### `execute_postgres(sql)`
```python
@tool
def execute_postgres(sql: str) -> str
```
Requests human approval for a mutating SQL statement. Does NOT execute — returns a sentinel string:
```
PENDING_APPROVAL:<sql>
The above SQL requires your approval. Please approve or reject it in the UI.
```
Detected by `invoke_agent()` on the main thread. Runs in-process.

---

## `apps/dbms_assistant/evaluator.py`

Plain Python functions called directly from `ui.py`. Not registered as agent tools. All PostgreSQL access lives here.

### `_get_table_names(schema_sql)`
```python
def _get_table_names(schema_sql: str) -> list[str]
```
Extracts table names from `CREATE TABLE` statements using regex. Handles `IF NOT EXISTS`. Case-preserving.

**Regex**: `r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)"`

---

### `evaluate_student_sql(student_sql)`
```python
def evaluate_student_sql(student_sql: str) -> dict
```
Runs student SQL against the current workbook step in a rolled-back transaction.

**Returns** — one of four shapes:

```python
# No workbook / all steps done
{"status": "error", "error": "..."}

# DB connection failure
{"status": "db_error", "error": "Could not connect to PostgreSQL: ..."}

# SELECT correct
{"status": "correct", "query_type": "SELECT", "student_columns": [...], "student_rows": [...], "expected_sql": "..."}

# SELECT incorrect
{"status": "incorrect", "query_type": "SELECT", "student_columns": [...], "student_rows": [...], "expected_columns": [...], "expected_rows": [...]}

# DML correct
{"status": "correct", "query_type": "DML", "before_state": {...}, "student_after": {...}, "expected_sql": "..."}

# DML incorrect
{"status": "incorrect", "query_type": "DML", "before_state": {...}, "student_after": {...}, "expected_after": {...}}
```

`expected_sql` only included when `status == "correct"`. `conn.rollback()` and `conn.close()` always called in `finally`.

---

### `analyze_query_plan(student_sql)`
```python
def analyze_query_plan(student_sql: str) -> dict
```
Runs `EXPLAIN ANALYZE` on a correct submission and interprets the plan via LLM.

**Returns** `{"status": "ok", "plan": "...", "interpretation": "..."}` or `{"status": "error/db_error", "error": "..."}`.

**LLM config**: `temperature=0.3`. Reads `active_workbook` from session state for schema/seed setup.

---

### `track_learning_progress()`
```python
def track_learning_progress() -> dict
```
Generates a personalized learning summary after workbook completion. Reads `active_workbook` and `step_results` from session state.

**Returns** `{"status": "ok", "passed": N, "total": N, "total_attempts": N, "total_hints": N, "summary": "..."}`.

**LLM config**: `temperature=0.3`.

---

## `apps/dbms_assistant/routing.py`

### `is_sql_submission(text)`
```python
def is_sql_submission(text: str) -> bool
```
Returns `True` if: active workbook exists, current step is not complete, and `text` contains `SELECT|INSERT|UPDATE|DELETE|WITH` (word boundary, case-insensitive).

### `is_hint_request(text)`
```python
def is_hint_request(text: str) -> bool
```
Returns `True` if `text` matches `r"\b(hint|clue|help me|stuck|don.t know)\b"` (case-insensitive).

---

## `apps/dbms_assistant/agent.py`

### `invoke_agent(user_message, thread_id)`
```python
def invoke_agent(user_message: str, thread_id: str) -> tuple[str, str | None]
```
Invokes the agent and returns `(response, pending_sql)`. Scans only messages added in the current invocation (via `before_count` snapshot) to prevent stale `PENDING_APPROVAL` re-triggers.

### `notify_agent_approval(result_message, thread_id)`
```python
def notify_agent_approval(result_message: str, thread_id: str) -> None
```
Injects approval/rejection outcome into agent memory via `agent.update_state()` — no new LLM call, no new ReAct loop.

---

## `apps/networking_assistant/config.py`

### `VECTOR_STORE_DIR`
```python
VECTOR_STORE_DIR = "data/networking"
```

### `SYSTEM_PROMPT`
Lists all 5 networking tools with behavioral guidelines.

---

## `apps/networking_assistant/tools.py`

### `search_networking_knowledge(query)`
```python
@tool
def search_networking_knowledge(query: str) -> str
```
Retrieves relevant chunks from the networking Chroma vector store using the hybrid RAG pipeline (BM25+dense → RRF → cross-encoder rerank → sentence window replacement). Vector store built from the [SystemsApproach/book](https://github.com/SystemsApproach/book) GitHub repo via `process_github_repo.py`.

---

### `simulate_subnet_calculation(cidr)`
```python
@tool
@sandboxed
def simulate_subnet_calculation(cidr: str) -> str
```
Pure Python CIDR calculation using the `ipaddress` module. No LLM call, no network access.

**Input**: CIDR string like `"192.168.1.0/24"` or `"10.0.0.0/16 split into /20"`.

**Returns**: network address, broadcast, subnet mask, wildcard mask, binary mask, usable host range, host count. For split requests, lists all resulting subnets (capped at 16 displayed).

---

### `create_networking_workbook(topic)`
```python
@tool
def create_networking_workbook(topic: str) -> str
```
Generates a multi-step networking workbook and stores it in `net_*` session state keys. Runs in-process.

**Returns** JSON with topic and step problems only — no `expected_answer`, no `hints`:
```json
{
  "topic": "...",
  "total_steps": 3,
  "steps": [
    {"step": 1, "type": "analysis", "problem": "..."},
    {"step": 2, "type": "calculation", "problem": "..."},
    {"step": 3, "type": "design", "problem": "..."}
  ]
}
```

Step types: `analysis`, `calculation`, `design`, `troubleshooting`.

**Side effects** (writes to `st.session_state`):
- `net_active_workbook` — full workbook including `expected_answer`, `key_points`, `hints`
- `net_current_step` → `0`, `net_hint_level` → `0`, `net_attempts` → `0`, `net_step_results` → `[]`

**LLM config**: `temperature=0.3`. Strips markdown code fences before JSON parsing.

---

## `apps/networking_assistant/evaluator.py`

### `evaluate_networking_answer(student_answer)`
```python
def evaluate_networking_answer(student_answer: str) -> dict
```
LLM-as-judge evaluation of a free-text answer against `key_points` and `expected_answer` for the current workbook step.

**Returns**:
```python
{
    "status": "correct" | "incorrect" | "error",
    "score": 0-100,           # ≥80 = correct
    "feedback": "...",
    "key_points_hit": [...],
    "key_points_missed": [...],
    "expected_answer": "..."  # only included when correct
}
```

**LLM config**: `temperature=0.0`. Reads `net_active_workbook` and `net_current_step` from session state.

---

### `track_learning_progress()` (networking)
```python
def track_learning_progress() -> dict
```
Generates a personalized learning summary after networking workbook completion. Reads `net_active_workbook` and `net_step_results` from session state.

**Returns** `{"status": "ok", "passed": N, "total": N, "avg_score": N, "summary": "..."}`.

**LLM config**: `temperature=0.3`.

---

## `apps/networking_assistant/routing.py`

### `is_workbook_answer(text)`
```python
def is_workbook_answer(text: str) -> bool
```
Returns `True` if: `net_active_workbook` exists, current step is not complete, text is ≥20 characters, and text does not end with `?` (rejects questions).

### `is_hint_request(text)`
```python
def is_hint_request(text: str) -> bool
```
Same regex as DBMS: `r"\b(hint|clue|help me|stuck|don.t know)\b"` (case-insensitive).

---

## Patch Target Reference

All modules use `import apps.shared.llm as _llm`. Always patch at the shared module level:

| What you're patching | Correct patch target |
|---|---|
| LLM in any tool or evaluator | `apps.shared.llm.get_llm` |
| `psycopg2.connect` in DBMS evaluator | `apps.dbms_assistant.evaluator.psycopg2.connect` |
| Hybrid retrieval in any search tool | `apps.shared.rag_tools._hybrid_retrieve` |
| Cross-encoder reranker | `apps.shared.rag_tools._rerank` |
| `build_agent` in DBMS agent | `apps.dbms_assistant.agent.build_agent` |
| `build_agent` in networking agent | `apps.networking_assistant.agent.build_agent` |

---

## `apps/api/` — FastAPI Layer

### `apps/api/session_store.py`

Thread-safe in-memory store replacing `st.session_state` for the FastAPI layer.

```python
def get(thread_id: str, key: str, default=None)
def set(thread_id: str, key: str, value)
def get_all(thread_id: str) -> dict
def update(thread_id: str, data: dict)
def delete(thread_id: str, key: str)
def clear(thread_id: str)
```

### `apps/api/evaluators.py`

`_SessionProxy` patches `st.session_state` per-thread before calling existing evaluator functions, restores after. Wrappers: `evaluate_student_sql`, `evaluate_networking_answer`, `track_dbms_progress`, `track_networking_progress`, `analyze_query_plan`.

### `apps/api/agent_runner.py`

Same proxy pattern. Functions: `invoke_dbms_agent`, `invoke_networking_agent`, `notify_dbms_approval`.

### `apps/api/main.py` — Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/session` | Create new thread_id |
| GET | `/api/session/{thread_id}` | Get all session state |
| DELETE | `/api/session/{thread_id}` | Clear session |
| POST | `/api/dbms/chat` | DBMS agent chat |
| POST | `/api/dbms/evaluate` | Evaluate student SQL |
| POST | `/api/dbms/approve` | Approve/reject pending SQL |
| GET | `/api/dbms/workbook/{thread_id}` | Get workbook state (strips secrets) |
| POST | `/api/networking/chat` | Networking agent chat |
| POST | `/api/networking/evaluate` | Evaluate networking answer |
| GET | `/api/networking/workbook/{thread_id}` | Get workbook state (strips secrets) |

CORS allows `localhost:5173` and `localhost:3000` for local development.
