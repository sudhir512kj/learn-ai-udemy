# Learn AI — DBMS Learning Assistant

An AI-powered learning platform for Database Management Systems. Built with LangGraph, RAG over course PDFs, and a live PostgreSQL evaluation engine. Students can ask conceptual questions, get SQL explained, take quizzes, work through multi-step SQL workbooks, and receive personalized feedback — all from a Streamlit chat interface.

---

## Table of Contents

- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Features](#features)
- [Agent Tools](#agent-tools)
- [Workbook System](#workbook-system)
- [SQL Evaluation Engine](#sql-evaluation-engine)
- [Setup](#setup)
- [Running the Apps](#running-the-apps)
- [Running Tests](#running-tests)
- [Building the Vector Store](#building-the-vector-store)
- [Session State Reference](#session-state-reference)
- [Extending the Agent](#extending-the-agent)

## Detailed Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System overview, execution flow, state management, ToolMessage mismatch, ReAct loop, RAG pipeline, PostgreSQL engine, caching, workbook security |
| [docs/api_reference.md](docs/api_reference.md) | Every function, parameter, return value, and behavior across all 6 modules |
| [docs/testing.md](docs/testing.md) | Test strategy, conftest design, all 9 test classes, mocking patterns, adding new tests |
| [docs/deployment.md](docs/deployment.md) | Dockerfile, Render, AWS Lightsail, AWS ECS, GCP Cloud Run, environment variables, CI/CD pipeline, secrets setup |
| [docs/dbms_agent.md](docs/dbms_agent.md) | Component responsibilities, tool reference, SQL evaluation engine, session state, design decisions |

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
┌────────────────────────────────┐
│        UI Routing Layer        │
│  is_sql_submission()?  ────────┼──► evaluate_student_sql()
│                        ────────┼──► analyze_query_plan()    ──► PostgreSQL
│  is_hint_request()?    ────────┼──► serve hint from session state
│  pending_sql_approval? ────────┼──► Approve/Reject banner
│  else                  ────────┼──► invoke_agent()
│  on SQL error          ────────┼──► diagnose_sql_error (via agent)
│  on workbook complete  ────────┼──► track_learning_progress()
└────────────────────────────────┘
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
│  ├── generate_flashcards     ──► GPT-4o-mini                 │
│  ├── query_postgres          ──► PostgreSQL (read-only)       │
│  └── execute_postgres        ──► Human-in-the-loop approval   │
└──────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
learn-ai-udemy/
├── apps/
│   ├── dbms_assistant/
│   │   ├── config.py        # PG_CONFIG, VECTOR_STORE_DIR, SYSTEM_PROMPT
│   │   ├── tools.py         # All @tool decorated agent functions (10 tools)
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
│   │   └── DATABASE_MANAGEMENT_SYSTEMS.pdf
│   └── intro-to-ai/
│       └── Intro_to_AI_transcript.pdf
├── docs/
│   └── dbms_agent.md        # Detailed component documentation
├── notebooks/
│   ├── finetune_custom_llm.ipynb
│   ├── fnq_chatbot.ipynb
│   ├── gpt_from_scratch.ipynb
│   └── rag_finetuned_chatbot.ipynb
├── tests/
│   ├── conftest.py          # Streamlit stub, session state reset fixture
│   └── test_dbms_agent.py   # 47 unit tests, zero API cost
├── .env                     # OPENAI_API_KEY (never committed)
├── .gitignore
├── conftest.py              # Root conftest — adds project root to sys.path
├── pytest.ini
└── requirements.txt
```

---

## Features

| Feature | Description |
|---|---|
| RAG Q&A | Answers DBMS questions from course PDF using MMR retrieval over Chroma |
| SQL Explainer | Breaks down any SQL query clause by clause |
| Quiz Generator | 3-question MCQ on any DBMS topic, progressively harder |
| SQL Workbook | Multi-step SELECT + DML problems with hidden solutions |
| Progressive Hints | 3-level hint system per step — vague → clause-level → near-solution |
| SQL Evaluation | Runs student SQL against live Postgres in a rolled-back transaction |
| Query Plan Analysis | `EXPLAIN ANALYZE` on correct submissions with plain-English interpretation |
| SQL Error Diagnosis | Translates raw Postgres errors into beginner-friendly explanations |
| Alternative Approaches | Shows subquery vs JOIN vs CTE alternatives after a correct answer |
| Schema Diagram | Text-based ERD from CREATE TABLE SQL |
| Flashcards | 5 term→definition cards for any DBMS topic |
| Learning Progress | Personalized summary of mastered concepts and weak areas at workbook completion |
| Conversation Memory | LangGraph MemorySaver maintains context per session thread |
| Multi-Session | Multiple independent named sessions per browser tab, switchable from sidebar |
| Live DB Queries | Agent can query real Postgres schema and data via `query_postgres` |
| Human-in-the-Loop | Mutating SQL (INSERT/UPDATE/DELETE/CREATE etc.) requires user approval before execution |

---

## Agent Tools

All tools live in `apps/dbms_assistant/tools.py` and are registered in `build_agent()`.

### `search_dbms_knowledge(query)`
Retrieves relevant chunks from the DBMS Chroma vector store using MMR search (k=4, lambda=0.7). Returns page number, content type, and text. Always called before answering conceptual questions.

### `explain_sql(sql_query)`
Sends a SQL query to GPT-4o-mini with a structured prompt to break it down clause by clause. Covers expected output and behavior.

### `generate_quiz(topic)`
Generates a 3-question multiple choice quiz on any DBMS topic. Questions are progressively harder with answers and explanations.

### `create_workbook(topic)`
Generates a multi-step SQL workbook with shared schema, seed data, and 3 steps (2 SELECT + 1 DML). Returns only schema and problem statements to the agent — `expected_sql` and `hints` are stored in `st.session_state` and never exposed.

### `compare_sql_approaches(sql_query)`
Given a correct SQL query, generates 1-2 alternative approaches (subquery vs JOIN vs CTE) with structural differences and readability/performance trade-offs.

### `diagnose_sql_error(sql_query, error_message)`
Takes a student's SQL and a raw Postgres error message. Explains what went wrong, why it happened, and gives a directional fix — without revealing the correct solution.

### `generate_schema_diagram(schema_sql)`
Produces a text-based ERD from CREATE TABLE SQL showing columns, data types, PKs, FKs, and relationships in ASCII format.

### `generate_flashcards(topic)`
Generates 5 flashcard pairs (term → definition + example) for any DBMS topic, progressively more nuanced.

---

### UI-Layer Functions (not agent tools)

These live in `apps/dbms_assistant/evaluator.py` and are called directly from `ui.py` to avoid the LangGraph ToolMessage history mismatch.

### `evaluate_student_sql(student_sql)`
Runs student SQL against the workbook schema in a rolled-back Postgres transaction.
- **SELECT**: compares result sets (order-independent) and column names
- **DML**: captures before/after table state for all tables, compares expected vs student state

### `analyze_query_plan(student_sql)`
Runs `EXPLAIN ANALYZE` on a correct submission, then uses GPT to interpret the plan — scan strategy, most expensive operation, and one performance suggestion.

### `track_learning_progress()`
Reads `step_results` from session state after workbook completion. Generates a personalized summary: what was mastered, where the student struggled, and the next recommended topic.

---

## Workbook System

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
   ┌────┴────┐
correct?   incorrect?
   │             │
analyze_      encourage +
query_plan()  hint available
   │
advance to Step 2
        │
       ...
        │
   Step N complete
        │
        ▼
  track_learning_progress()
  Completion Summary in sidebar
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
    { "step": 2, "query_type": "SELECT", ... },
    { "step": 3, "query_type": "DML", ... }
  ]
}
```

---

## SQL Evaluation Engine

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

## Setup

**Prerequisites:**
- Python 3.11+
- [Postgres.app](https://postgresapp.com/) (macOS) or any PostgreSQL 14+ instance
- OpenAI API key

**1. Clone the repo**
```bash
git clone git@github.com:sudhir512kj/learn-ai-udemy.git
cd learn-ai-udemy
```

**2. Create and activate virtual environment**
```bash
python -m venv venv
source venv/bin/activate
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Set environment variables**
```bash
cp .env.example .env
# Edit .env and add your key:
# OPENAI_API_KEY=sk-...
```

**5. Configure PostgreSQL**

Update `PG_CONFIG` in `apps/dbms_assistant/config.py` to match your local Postgres:
```python
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "your_postgres_username",
}
```

**6. Build the vector stores**
```bash
# DBMS assistant
python pipeline/process_document.py data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf data/dbms

# Intro to AI chatbot
python pipeline/process_document.py data/intro-to-ai/Intro_to_AI_transcript.pdf data/intro-to-ai
```

---

## Running the Apps

**DBMS Learning Assistant:**
```bash
streamlit run apps/dbms_assistant/ui.py
```

**Intro to AI Chatbot:**
```bash
streamlit run apps/intro_chatbot/app.py
```

---

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v
```

- 47 tests across 9 test classes
- Zero API cost — all OpenAI, Chroma, and PostgreSQL calls are mocked
- Streamlit is stubbed via `tests/conftest.py` — no running server needed

**Test classes:**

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
| `pending_sql_approval` | `str` | Mutating SQL awaiting human approval |

---

## Extending the Agent

**Add a new agent tool:**
1. Define a function with `@tool` decorator in `apps/dbms_assistant/tools.py` — the docstring is what the agent reads to decide when to call it
2. Add it to the `tools` list in `build_agent()` in `apps/dbms_assistant/agent.py`
3. Add a bullet describing it in `SYSTEM_PROMPT` in `apps/dbms_assistant/config.py`
4. Restart the app to clear `@st.cache_resource`

**Add a UI-layer function (Postgres access):**
1. Add the function to `apps/dbms_assistant/evaluator.py`
2. Import and call it directly from `apps/dbms_assistant/ui.py`
3. Do NOT register it as an `@tool` — this avoids the LangGraph ToolMessage history mismatch

**Add more course material to RAG:**
```bash
python pipeline/process_document.py data/new_book.pdf data/dbms
```
This appends new chunks to the existing Chroma vector store.

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM | GPT-4o-mini (OpenAI) |
| Agent Framework | LangGraph ReAct |
| Agent Memory | LangGraph MemorySaver |
| RAG / Vector Store | Chroma + `text-embedding-3-small` |
| PDF Processing | PyMuPDF + Tesseract OCR |
| Database | PostgreSQL (psycopg2) |
| UI | Streamlit |
| Testing | pytest + unittest.mock |
