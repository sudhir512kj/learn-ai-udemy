# DBMS AI Learning Assistant — Technical Documentation

> This document covers component responsibilities, tool reference, SQL evaluation engine, session state, and design decisions.
> For deeper coverage see: [Architecture](architecture.md) · [API Reference](api_reference.md) · [Testing Guide](testing.md) · [Deployment Guide](deployment.md)

## Overview

The DBMS AI Learning Assistant is a Streamlit-based AI agent that helps technical students learn Database Management Systems. It combines Retrieval-Augmented Generation (RAG) over a DBMS course PDF with a live PostgreSQL evaluation engine to provide an interactive, hands-on learning experience.

The project is structured as a multi-app monorepo under `apps/`, with a shared `pipeline/` for data ingestion and `tests/` for full mock-based unit coverage.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Streamlit UI                          │
│   ┌──────────────────┐         ┌────────────────────────┐   │
│   │    Chat Panel    │         │    Workbook Sidebar    │   │
│   │  Messages        │         │  - Step progress bar   │   │
│   │  Input box       │         │  - Current problem     │   │
│   │  Starter prompts │         │  - Schema viewer       │   │
│   └────────┬─────────┘         │  - Hint button         │   │
│            │                   │  - Learning insights   │   │
└────────────┼───────────────────┴────────────────────────┘───┘
             │
             ▼
┌──────────────────────────────────────┐
│           UI Routing Layer           │
│  is_sql_submission()?  ──────────────┼──► evaluate_student_sql()
│                        ──────────────┼──► analyze_query_plan()   ──► PostgreSQL
│  on SQL error          ──────────────┼──► diagnose_sql_error (via agent)
│  is_hint_request()?    ──────────────┼──► serve hint from session state
│  on workbook complete  ──────────────┼──► track_learning_progress()
│  else                  ──────────────┼──► invoke_agent()
└──────────────────────────────────────┘
             │
             ▼
┌──────────────────────────────────────────────────────────────┐
│                   LangGraph ReAct Agent                      │
│              (MemorySaver — per thread_id)                   │
│                                                              │
│  Tools:                                                      │
│  ├── search_dbms_knowledge   ──► Chroma Vector Store (RAG)   │
│  ├── explain_sql             ──► GPT-4o-mini                 │
│  ├── generate_quiz           ──► GPT-4o-mini                 │
│  ├── create_workbook         ──► GPT-4o-mini                 │
│  ├── compare_sql_approaches  ──► GPT-4o-mini                 │
│  ├── diagnose_sql_error      ──► GPT-4o-mini                 │
│  ├── generate_schema_diagram ──► GPT-4o-mini                 │
│  └── generate_flashcards     ──► GPT-4o-mini                 │
└──────────────────────────────────────────────────────────────┘
```

---

## File Structure

```
learn-ai-udemy/
├── apps/
│   ├── dbms_assistant/
│   │   ├── config.py        # PG_CONFIG, VECTOR_STORE_DIR, SYSTEM_PROMPT
│   │   ├── tools.py         # All @tool decorated agent functions (8 tools)
│   │   ├── evaluator.py     # evaluate_student_sql, analyze_query_plan, track_learning_progress
│   │   ├── routing.py       # is_sql_submission, is_hint_request
│   │   ├── agent.py         # build_agent, invoke_agent (LangGraph ReAct)
│   │   └── ui.py            # Streamlit UI — entry point
│   └── intro_chatbot/
│       └── app.py           # Simple RAG chatbot for Intro to AI course
├── pipeline/
│   └── process_document.py  # PDF → Chroma vector store builder
├── data/
│   ├── dbms/
│   │   ├── DATABASE_MANAGEMENT_SYSTEMS.pdf
│   │   └── chroma.sqlite3   # Built by pipeline/process_document.py
│   └── intro-to-ai/
│       ├── Intro_to_AI_transcript.pdf
│       └── chroma.sqlite3
├── docs/
│   └── dbms_agent.md        # This file
├── notebooks/               # Experimental notebooks (finetune, RAG, GPT from scratch)
├── tests/
│   ├── conftest.py          # Streamlit stub + session state reset fixture
│   └── test_dbms_agent.py   # 47 unit tests, zero API cost
├── .env                     # OPENAI_API_KEY (never committed)
├── conftest.py              # Root conftest — adds project root to sys.path
├── pytest.ini
└── requirements.txt
```

---

## Module Responsibilities

### `apps/dbms_assistant/config.py`
Single source of truth for all configuration:
- `VECTOR_STORE_DIR` — path to the Chroma vector store for DBMS content
- `PG_CONFIG` — PostgreSQL connection parameters
- `SYSTEM_PROMPT` — full agent instruction set including all tool descriptions and behavioral guidelines

### `apps/dbms_assistant/tools.py`
All `@tool` decorated functions registered with the LangGraph agent. Each tool's docstring is what the agent reads to decide when to invoke it. Also contains `load_retriever()` cached with `@st.cache_resource`.

### `apps/dbms_assistant/evaluator.py`
Plain Python functions called directly from the UI layer — **not agent tools**. These functions access PostgreSQL and `st.session_state` directly, which would cause LangGraph `ToolMessage` history mismatches if registered as tools.

### `apps/dbms_assistant/routing.py`
Two lightweight routing helpers used by the UI to decide how to handle each user message before invoking the agent.

### `apps/dbms_assistant/agent.py`
Builds and caches the LangGraph ReAct agent. `invoke_agent()` handles thread-based memory via `MemorySaver` and extracts the final non-tool-call `AIMessage` from the result.

### `apps/dbms_assistant/ui.py`
Streamlit entry point. Owns the full UI rendering loop: sidebar workbook panel, chat history, starter prompts, and the routing logic that decides between SQL evaluation, hint serving, and agent invocation.

---

## Components

### RAG Pipeline

| Component | Detail |
|---|---|
| Vector Store | Chroma, persisted at `data/dbms/` |
| Source Document | `data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf` |
| Embedding Model | `text-embedding-3-small` (OpenAI) |
| Retrieval Strategy | Hybrid BM25+dense → RRF → cross-encoder rerank → sentence window |
| Chunk Types | `theory`, `code`, `image` (with LLM-generated descriptions) |
| Chunking | `SentenceWindowNodeParser(window_size=3)` for theory chunks |

The vector store is built once using `pipeline/process_document.py`. The agent queries it via `search_dbms_knowledge` for all conceptual DBMS questions. MMR is used over standard similarity search to reduce redundant chunks in results.

---

### Agent Tools

All tools live in `apps/dbms_assistant/tools.py` and are registered in `build_agent()` in `apps/dbms_assistant/agent.py`.

#### `search_dbms_knowledge(query)`
Retrieves relevant chunks from the DBMS Chroma vector store using MMR search (k=4, lambda=0.7). Returns page number, content type, and text for each result. Always called before answering conceptual questions.

#### `explain_sql(sql_query)`
Sends a SQL query to GPT-4o-mini with a structured prompt to break it down clause by clause. Covers expected output and behavior. Does not use RAG — purely LLM-based.

#### `generate_quiz(topic)`
Generates a 3-question multiple choice quiz on any DBMS topic. Questions are progressively harder with answers and explanations.

#### `create_workbook(topic)`
Generates a multi-step SQL workbook with shared schema, seed data, and 3 steps (2 SELECT + 1 DML). Returns only schema and problem statements to the agent — `expected_sql` and `hints` are stored in `st.session_state` and never exposed to the agent or the LLM.

#### `compare_sql_approaches(sql_query)`
Given a correct SQL query, generates 1-2 alternative approaches (subquery vs JOIN vs CTE) with structural differences and readability/performance trade-offs. Called proactively after a correct submission.

#### `diagnose_sql_error(sql_query, error_message)`
Takes a student's SQL and a raw Postgres error message. Explains what went wrong, why it happened, and gives a directional fix — without revealing the correct solution. Called by the agent when the UI routing layer detects a SQL execution error.

#### `generate_schema_diagram(schema_sql)`
Produces a text-based ERD from CREATE TABLE SQL showing columns, data types, PKs, FKs, and relationships in ASCII format. Called when a student asks to visualize or understand the workbook schema.

#### `generate_flashcards(topic)`
Generates 5 flashcard pairs (term → definition + example) for any DBMS topic, progressively more nuanced. Suggested when a student wants to review or memorize key concepts.

#### `query_postgres(sql)`
Runs a read-only SELECT or introspection query against the connected PostgreSQL database. Used to inspect live table schemas, list tables, check existing data, and run any SELECT the user requests. Redirects mutating SQL to `execute_postgres`.

#### `execute_postgres(sql)`
Requests human approval to run a mutating SQL statement. Returns a `PENDING_APPROVAL:` sentinel string — the SQL is held in `st.session_state.pending_sql_approval` and displayed in an approval banner above the chat input. Never executes SQL directly.

---

### UI-Layer Functions (not agent tools)

These live in `apps/dbms_assistant/evaluator.py` and are called directly from `ui.py`. They are intentionally kept out of the agent tool registry to avoid the LangGraph `ToolMessage` history mismatch — when a `@tool` function writes to `st.session_state`, LangGraph's `MemorySaver` replays the tool call on the next Streamlit rerun, causing a `ValueError: Found AIMessages with tool_calls that do not have a corresponding ToolMessage`.

#### `evaluate_student_sql(student_sql)`
Runs student SQL against the workbook schema in a rolled-back Postgres transaction.
- **SELECT**: compares result sets (order-independent via `sorted()`) and column names
- **DML**: captures before/after table state for all tables, compares expected vs student state

#### `analyze_query_plan(student_sql)`
Runs `EXPLAIN ANALYZE` on a correct submission inside a rolled-back transaction, then uses GPT-4o-mini to interpret the plan — scan strategy, most expensive operation, and one performance suggestion. Result is appended to the agent's response after a correct submission.

#### `track_learning_progress()`
Reads `step_results` from session state after workbook completion. Generates a personalized summary: what was mastered, where the student struggled (based on attempts and hints used), and the next recommended topic. Displayed in the sidebar as a learning insights panel.

---

### SQL Evaluation Engine

All queries run inside a single transaction that is **always rolled back** — no data ever persists in the database.

**SELECT evaluation:**
1. Execute `schema_sql` + `seed_sql`
2. Run `expected_sql`, capture rows and column names
3. Run `student_sql`, capture rows and column names
4. Compare: `sorted(student_rows) == sorted(expected_rows)` and column names match
5. Rollback

**DML evaluation:**
1. Execute `schema_sql` + `seed_sql`
2. Capture `before_state` for all tables
3. Run `expected_sql`, capture `expected_after` for all tables
4. Rollback, re-execute `schema_sql` + `seed_sql`
5. Run `student_sql`, capture `student_after` for all tables
6. Compare `student_after == expected_after` table by table
7. Rollback

---

### Progressive Hint System

Hints are stored per step in `st.session_state.active_workbook["steps"][i]["hints"]` — a list of 3 strings going from vague to near-solution. They are never sent to the agent.

| Hint Level | Style |
|---|---|
| Hint 1 | Structural — which SQL concept to use |
| Hint 2 | Clause-level — which specific clause or function |
| Hint 3 | Near-solution — partial query shown |

The UI tracks `hint_level` per step. When the student types "hint", "help me", "stuck", etc., `is_hint_request()` intercepts the message and serves the next hint directly from session state — no agent call is made.

---

### Multi-step Workbook Flow

```
create_workbook("topic")
        │
        ▼
  Step 1 presented (SELECT)
        │
   student submits SQL
        │
        ▼
  evaluate_student_sql()
        │
   ┌────┴────────────────┐
correct?              incorrect?
   │                       │
analyze_query_plan()   encourage +
   │                   hint available
   │                       │
   │              student re-submits
   │
advance to Step 2
        │
       ...
        │
   Step N complete
        │
        ▼
  track_learning_progress()
  Learning insights shown in sidebar
```

**Workbook JSON structure (stored in session state, never sent to agent):**
```json
{
  "topic": "SQL aggregations",
  "schema_sql": "CREATE TABLE orders (...)",
  "seed_sql": "INSERT INTO orders VALUES (...)",
  "steps": [
    {
      "step": 1,
      "query_type": "SELECT",
      "problem": "Find total sales per department",
      "expected_sql": "SELECT department, SUM(sales) FROM orders GROUP BY department",
      "hints": [
        "Think about how to group rows",
        "You need GROUP BY and an aggregate function",
        "Try: SELECT department, SUM(...) FROM orders GROUP BY department"
      ]
    },
    { "step": 2, "query_type": "SELECT", "..." : "..." },
    { "step": 3, "query_type": "DML", "..." : "..." }
  ]
}
```

**What the agent receives (no secrets):**
```json
{
  "topic": "SQL aggregations",
  "schema_sql": "CREATE TABLE orders (...)",
  "total_steps": 3,
  "steps": [
    { "step": 1, "query_type": "SELECT", "problem": "Find total sales per department" },
    { "step": 2, "query_type": "SELECT", "problem": "..." },
    { "step": 3, "query_type": "DML",    "problem": "..." }
  ]
}
```

---

### UI Routing Logic

`routing.py` provides two functions used by `ui.py` to intercept messages before they reach the agent:

**`is_sql_submission(text)`**
Returns `True` if:
- An active workbook exists in session state
- The current step index is within bounds
- The text contains a SQL keyword (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `WITH`)

**`is_hint_request(text)`**
Returns `True` if the text contains hint-seeking phrases: `hint`, `clue`, `help me`, `stuck`, `don't know`.

The full routing decision tree in `ui.py`:
```
user_input
    │
    ├── is_sql_submission()? ──► evaluate_student_sql()
    │                              ├── correct  ──► analyze_query_plan() + advance step
    │                              ├── incorrect ──► agent feedback
    │                              └── error    ──► agent calls diagnose_sql_error()
    │
    ├── is_hint_request()? ──► serve from session_state (no agent call)
    │
    └── else ──► invoke_agent()
```

---

## Session State Reference

| Key | Type | Description |
|---|---|---|
| `sessions` | `dict` | All named sessions: `{name: {messages, thread_id, ...}}` |
| `active_session` | `str` | Name of the currently active session |
| `messages` | `list[HumanMessage \| AIMessage]` | Chat history for UI rendering |
| `thread_id` | `str` | LangGraph MemorySaver thread identifier for the active session |
| `active_workbook` | `dict` | Full workbook including `expected_sql` and `hints` |
| `current_step` | `int` | 0-based index of the current workbook step |
| `hint_level` | `int` | Number of hints revealed for the current step |
| `attempts` | `int` | Number of SQL submissions for the current step |
| `step_results` | `list[dict]` | Per-step result: `{correct, attempts, hints_used}` |
| `pending_input` | `str` | Starter prompt clicked — consumed on next rerun |
| `pending_sql_approval` | `str` | Mutating SQL awaiting human approval (set by `execute_postgres` sentinel detection) |

---

## PostgreSQL Setup

The agent connects to a local PostgreSQL instance (Postgres.app on macOS).

**Config in `apps/dbms_assistant/config.py`:**
```python
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "postgres",
}
```

Update `user` to match your local Postgres username. All workbook queries run in rolled-back transactions — no permanent schema or data changes are ever made.

---

## Environment Variables

Set in `.env` at the project root (never committed):

```env
OPENAI_API_KEY=<your_openai_api_key>
```

---

## Running the Apps

```bash
# Activate venv
source venv/bin/activate

# DBMS Learning Assistant
streamlit run apps/dbms_assistant/ui.py

# Intro to AI Chatbot
streamlit run apps/intro_chatbot/app.py
```

---

## Building the Vector Stores

Run once after cloning, or whenever new course material is added:

```bash
# DBMS assistant
python pipeline/process_document.py data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf data/dbms

# Intro to AI chatbot
python pipeline/process_document.py data/intro-to-ai/Intro_to_AI_transcript.pdf data/intro-to-ai
```

`process_document.py` extracts theory, code, and image chunks from the PDF (with OCR fallback for scanned pages), splits theory chunks with `TokenTextSplitter`, and upserts all chunks into the Chroma vector store at the given output directory.

---

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v
```

- 61 tests across 15 test classes
- Zero API cost — all Bedrock/OpenAI, Chroma, and PostgreSQL calls are mocked
- Streamlit is stubbed via `tests/conftest.py` — no running server needed

| Class | What it covers |
|---|---|
| `TestSearchDbmsKnowledge` | Hybrid RAG retrieval, empty results, multi-doc formatting |
| `TestExplainSql` | LLM call, prompt content |
| `TestGenerateQuiz` | Quiz content, topic in prompt |
| `TestCreateWorkbook` | Solution hiding, session state, JSON parsing, fence stripping |
| `TestGetTableNames` | Single/multi table, IF NOT EXISTS, case insensitivity |
| `TestEvaluateStudentSql` | Correct/incorrect SELECT, DML, errors, rollback, connection close |
| `TestIsSqlSubmission` | SQL keyword detection, workbook state checks |
| `TestIsHintRequest` | Hint phrase detection |
| `TestInvokeAgent` | Last AI message extraction, tool call skipping |
| `TestGenerateFlashcards` | JSON output, plain-text fallback parser |
| `TestCompareSqlApproaches` | Alternatives, SQL in prompt |
| `TestDiagnoseSqlError` | Diagnosis, error+SQL in prompt |
| `TestGenerateSchemaDiagram` | Diagram output |
| `TestQueryPostgres` | Mutating redirect, no rows, formatted table, connection error |
| `TestSharedInvokeAgent` | PENDING_APPROVAL sentinel, update_state |

---

## Extending the Agent

### Add a new agent tool
1. Define a function with `@tool` decorator in `apps/dbms_assistant/tools.py` — the docstring is what the agent reads to decide when to call it
2. Add it to the `tools` list in `build_agent()` in `apps/dbms_assistant/agent.py`
3. Add a bullet describing it in `SYSTEM_PROMPT` in `apps/dbms_assistant/config.py`
4. Restart the app to clear `@st.cache_resource`

### Add a UI-layer function (Postgres or session state access)
1. Add the function to `apps/dbms_assistant/evaluator.py`
2. Import and call it directly from `apps/dbms_assistant/ui.py`
3. Do NOT register it as a `@tool` — this avoids the LangGraph ToolMessage history mismatch

### Add more course material to RAG
```bash
python pipeline/process_document.py data/new_book.pdf data/dbms
```
This appends new chunks to the existing Chroma vector store without rebuilding from scratch.

---

## Design Decisions

### Why are evaluation functions not agent tools?
When a `@tool` function writes to `st.session_state`, LangGraph's `MemorySaver` replays the tool call on the next Streamlit rerun. This causes a `ValueError: Found AIMessages with tool_calls that do not have a corresponding ToolMessage` because the replayed tool call has no matching response in the new message thread. Moving all Postgres and session state access to plain UI-layer functions eliminates this entirely.

### Why does `execute_postgres` return a sentinel string instead of writing to session state?
LangGraph runs tools in a background thread that has no Streamlit `ScriptRunContext`. Any
`st.session_state` write from inside a tool is silently dropped. The sentinel string
`PENDING_APPROVAL:<sql>` is returned to the main thread via the tool result, where
`invoke_agent()` detects it and sets session state safely.

### Why does `invoke_agent` scan only new messages for PENDING_APPROVAL?
LangGraph `MemorySaver` keeps the full message history per `thread_id`. Scanning all
messages would re-detect old `PENDING_APPROVAL` ToolMessages from previous turns and
re-show the approval banner on every subsequent prompt. Snapshotting `before_count` before
invoking and slicing `messages[before_count:]` limits detection to the current turn only.

### Why use `update_state` instead of `invoke` in `notify_agent_approval`?
Calling `agent.invoke()` with the approval result triggers a full ReAct loop. The agent
sees the result and decides to call `execute_postgres` again as a follow-up action, creating
an infinite approval loop. `agent.update_state()` writes directly to the MemorySaver
checkpoint without invoking the LLM.

### Why are sessions in-memory only?
The current multi-session implementation stores all session data in `st.session_state`,
which is per-browser-tab and lost on refresh. For persistent multi-user sessions, sessions
would need to be stored in PostgreSQL keyed by a stable user identifier (email from OAuth,
or a username hash). The `thread_id` pattern `user_id:session_id` would isolate LangGraph
memory per user.

### Why is `expected_sql` never sent to the agent?
The agent uses `MemorySaver` which persists the full message history per `thread_id`. If `expected_sql` were included in any message, it would be visible in the conversation history and the agent could inadvertently reveal it. Storing it only in `st.session_state` keeps it completely out of the LLM context.

### Why MMR over standard similarity search?
DBMS course material has many near-duplicate chunks (e.g., repeated definitions across chapters). MMR (Maximal Marginal Relevance) balances relevance with diversity, returning chunks that are both relevant to the query and different from each other — giving the agent broader context per retrieval call.
