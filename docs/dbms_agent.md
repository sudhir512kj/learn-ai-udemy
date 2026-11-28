# DBMS AI Learning Assistant — Documentation

## Overview

The DBMS AI Learning Assistant is a Streamlit-based AI agent that helps technical students learn Database Management Systems. It combines Retrieval-Augmented Generation (RAG) over a DBMS course PDF with a live PostgreSQL connection to provide an interactive, hands-on learning experience.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Streamlit UI                        │
│  ┌─────────────┐          ┌────────────────────────┐ │
│  │  Chat Panel │          │   Workbook Sidebar     │ │
│  │             │          │  - Step progress bar   │ │
│  │  Messages   │          │  - Current problem     │ │
│  │  Input box  │          │  - Schema viewer       │ │
│  │             │          │  - Hint button         │ │
│  └──────┬──────┘          │  - Completion summary  │ │
│         │                 └────────────────────────┘ │
└─────────┼───────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────┐
│     UI Routing Layer     │
│  is_sql_submission()?   │──► evaluate_student_sql() ──► PostgreSQL
│  is_hint_request()?     │──► serve hint from session state
│  else                   │──► invoke_agent()
└─────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────┐
│              LangGraph ReAct Agent                   │
│         (MemorySaver — per thread_id)                │
│                                                      │
│  Tools:                                              │
│  ├── search_dbms_knowledge  ──► Chroma Vector Store  │
│  ├── explain_sql            ──► GPT-4o-mini          │
│  ├── generate_quiz          ──► GPT-4o-mini          │
│  └── create_workbook        ──► GPT-4o-mini          │
└─────────────────────────────────────────────────────┘
```

---

## Components

### RAG Pipeline

| Component | Detail |
|---|---|
| Vector Store | Chroma, persisted at `data/dbms/` |
| Source Document | `data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf` |
| Embedding Model | `text-embedding-3-small` (OpenAI) |
| Retrieval Strategy | MMR (Maximal Marginal Relevance), k=4, lambda=0.7 |
| Chunk Types | `theory`, `code`, `image` (with GPT-generated descriptions) |

The vector store is built separately using `process_document.py`. The agent queries it via the `search_dbms_knowledge` tool for all conceptual DBMS questions.

---

### Agent Tools

#### `search_dbms_knowledge(query)`
Retrieves relevant chunks from the DBMS vector store using MMR search. Returns page number, content type, and text for each result. Always called before answering conceptual questions.

#### `explain_sql(sql_query)`
Sends a SQL query to GPT-4o-mini with a structured prompt to break it down clause by clause. Does not use RAG — purely LLM-based.

#### `generate_quiz(topic)`
Generates a 3-question multiple choice quiz on any DBMS topic. Questions are progressively harder. Includes answers and explanations.

#### `create_workbook(topic)`
Generates a multi-step SQL workbook. Returns only the schema and problem statements to the agent — `expected_sql` and `hints` are stored in `st.session_state` and never exposed to the agent.

**Workbook JSON structure (internal):**
```json
{
  "topic": "SQL aggregations",
  "schema_sql": "CREATE TABLE ...",
  "seed_sql": "INSERT INTO ...",
  "steps": [
    {
      "step": 1,
      "query_type": "SELECT",
      "problem": "Find the total sales per department",
      "expected_sql": "SELECT department, SUM(sales) FROM ...",
      "hints": [
        "Think about how to group rows",
        "You need GROUP BY and an aggregate function",
        "Try: SELECT department, SUM(sales) FROM orders GROUP BY department"
      ]
    },
    {
      "step": 2,
      "query_type": "SELECT",
      "problem": "...",
      "expected_sql": "...",
      "hints": ["...", "...", "..."]
    },
    {
      "step": 3,
      "query_type": "DML",
      "problem": "Update all orders with sales > 1000 to status = 'premium'",
      "expected_sql": "UPDATE orders SET status = 'premium' WHERE sales > 1000",
      "hints": ["...", "...", "..."]
    }
  ]
}
```

---

### SQL Evaluation (`evaluate_student_sql`)

This is a plain Python function — **not an agent tool** — called directly from the UI layer. This avoids the LangGraph `ToolMessage` history mismatch issue.

**SELECT evaluation:**
- Runs `expected_sql` and `student_sql` against the seeded schema
- Compares result sets (order-independent via `sorted()`)
- Compares column names

**DML evaluation:**
- Captures table state before any changes
- Runs `expected_sql`, captures after state
- Rolls back, re-seeds, runs `student_sql`, captures after state
- Compares expected after state vs student after state table by table

All queries run inside a single transaction that is **always rolled back** — no data is ever persisted.

---

### Progressive Hint System

Hints are stored per step in `st.session_state.active_workbook["steps"][i]["hints"]` — a list of 3 strings going from vague to near-solution.

| Hint Level | Style |
|---|---|
| Hint 1 | Structural — which SQL concept to use |
| Hint 2 | Clause-level — which specific clause or function |
| Hint 3 | Near-solution — partial query shown |

The UI tracks `hint_level` per step. When the student types "hint", "help me", "stuck", etc., the next hint is served directly from session state without calling the agent.

---

### Multi-step Workbook Flow

```
create_workbook("topic")
        │
        ▼
  Step 1 presented
        │
   student submits SQL
        │
        ▼
  evaluate_student_sql()
        │
   ┌────┴────┐
correct?    incorrect?
   │              │
advance       encourage +
to Step 2     hint available
        │
   Step 2 presented
        │
       ...
        │
   Step N complete
        │
        ▼
  Completion Summary
  (attempts, hints used per step)
```

---

## Session State Reference

| Key | Type | Description |
|---|---|---|
| `messages` | `list[HumanMessage \| AIMessage]` | Chat history for UI rendering |
| `thread_id` | `str` | LangGraph MemorySaver thread identifier |
| `active_workbook` | `dict` | Full workbook including expected_sql and hints |
| `current_step` | `int` | 0-based index of the current workbook step |
| `hint_level` | `int` | Number of hints revealed for the current step |
| `attempts` | `int` | Number of SQL submissions for the current step |
| `step_results` | `list[dict]` | Per-step result: `{correct, attempts, hints_used}` |

---

## PostgreSQL Setup

The agent connects to a local PostgreSQL instance (Postgres.app on macOS).

**Default config (`PG_CONFIG` in `dbms_agent.py`):**
```python
PG_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "postgres",
    "user": "postgres",
}
```

Update `user` to match your local Postgres username. All workbook queries run in a rolled-back transaction — no permanent schema or data changes are made.

---

## Environment Variables

Set in `.env` at the project root:

```env
OPENAI_API_KEY=<your_openai_api_key>
```

---

## Running the App

```bash
# Install dependencies
pip install -r requirements.txt

# Build the DBMS vector store (only needed once)
python process_document.py data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf data/dbms

# Run the assistant
streamlit run dbms_agent.py
```

---

## File Structure

```
learn-ai-udemy/
├── dbms_agent.py           # Main agent + Streamlit UI
├── process_document.py     # PDF → Chroma vector store builder
├── requirements.txt        # Python dependencies
├── .env                    # API keys
├── data/
│   └── dbms/
│       ├── DATABASE_MANAGEMENT_SYSTEMS.pdf
│       └── chroma.sqlite3  # Vector store
└── docs/
    └── dbms_agent.md       # This file
```

---

## Extending the Agent

To add a new tool:
1. Define a function decorated with `@tool` with a clear docstring (the agent reads this to decide when to call it)
2. Add it to the `tools` list in `build_agent()`
3. Add a bullet point describing it in `SYSTEM_PROMPT`
4. Clear `@st.cache_resource` by restarting the app

To add more course material to RAG:
```bash
python process_document.py data/new_book.pdf data/dbms
```
This appends new chunks to the existing Chroma vector store.
