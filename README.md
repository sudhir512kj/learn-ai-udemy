# Learn AI — Multi-Agent Learning Platform

An AI-powered learning platform for technical subjects. Built with LangGraph, RAG over course PDFs, AWS Bedrock (Claude 3.5 Haiku), and a live PostgreSQL evaluation engine. Students can ask conceptual questions, get SQL/networking concepts explained, take quizzes, work through multi-step workbooks, and receive personalized feedback — all from a React+TypeScript frontend backed by a FastAPI API layer, with a legacy Streamlit multi-page interface also available.

---

## Table of Contents

- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Features](#features)
- [Agent Tools](#agent-tools)
- [Workbook System](#workbook-system)
- [SQL Evaluation Engine](#sql-evaluation-engine)
- [RAG Pipeline](#rag-pipeline)
- [Modal Sandbox](#modal-sandbox)
- [Setup](#setup)
- [Running the Apps](#running-the-apps)
- [Running Tests](#running-tests)
- [Building the Vector Stores](#building-the-vector-stores)
- [Session State Reference](#session-state-reference)
- [Extending the Platform](#extending-the-platform)

## Detailed Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System overview, execution flow, state management, ToolMessage mismatch, ReAct loop, RAG pipeline, PostgreSQL engine, caching, workbook security |
| [docs/api_reference.md](docs/api_reference.md) | Every function, parameter, return value, and behavior across all modules |
| [docs/testing.md](docs/testing.md) | Test strategy, conftest design, all test classes, mocking patterns, adding new tests |
| [docs/deployment.md](docs/deployment.md) | Dockerfile, Render, AWS Lightsail, AWS ECS, GCP Cloud Run, environment variables, CI/CD pipeline, secrets setup |
| [docs/security.md](docs/security.md) | Threat model, IAM strategy, prompt injection analysis, auditing, Bedrock Guardrails, Modal sandbox isolation, performance impact, security checklist |
| [docs/dbms_agent.md](docs/dbms_agent.md) | DBMS agent component responsibilities, tool reference, SQL evaluation engine, session state, design decisions |

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│              React + TypeScript Frontend (Vite)                  │
│                                                                  │
│   pages/Home.tsx              Subject selector                   │
│   pages/ChatPage.tsx          Chat UI, multi-session dropdown    │
│   components/FlashcardCarousel.tsx  Stacked card + 3D flip       │
│   components/WorkbookPanel.tsx      Step progress sidebar        │
│   components/SqlApprovalBanner.tsx  Human-in-the-loop UI         │
│   api/client.ts               Typed fetch wrappers               │
└──────────────────────────────┬───────────────────────────────────┘
                               │ HTTP (localhost:8000)
                               ▼
┌──────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend (apps/api/)                   │
│                                                                  │
│   main.py          POST /api/dbms/chat, /api/dbms/evaluate       │
│                    POST /api/networking/chat, /evaluate          │
│                    POST /api/session, /api/dbms/approve          │
│                    GET  /api/dbms/workbook/{id}                  │
│   agent_runner.py  _SessionProxy patches st.session_state        │
│   evaluators.py    Wrappers for evaluate_student_sql etc.        │
│   session_store.py Thread-safe in-memory session store           │
└──────────────────────────────┬───────────────────────────────────┘
                               │
             ┌─────────────────┴──────────────────┐
             ▼                                    ▼
┌────────────────────────┐          ┌─────────────────────────────┐
│    DBMS Agent          │          │    Networking Agent         │
│  UI Routing Layer      │          │  UI Routing Layer           │
│  is_sql_submission()?  │          │  is_workbook_answer()?      │
│  is_hint_request()?    │          │  is_hint_request()?         │
│  pending_sql_approval? │          │                             │
└──────────┬─────────────┘          └──────────────┬──────────────┘
           │                                       │
           ▼                                       ▼
┌──────────────────────────────────────────────────────────────────┐
│                    apps/shared/                                  │
│                                                                  │
│  agent_builder.py   build_agent(system_prompt, tools)            │
│  llm.py             get_llm(temperature) — Bedrock / OpenAI      │
│  rag_tools.py       make_search_tool() — hybrid BM25+dense RAG   │
│  study_tools.py     generate_quiz, generate_flashcards (JSON)    │
│  sandbox.py         @sandboxed decorator — Modal isolation       │
└──────────────────────────────────────────────────────────────────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────┐
│                  LangGraph ReAct Agent                           │
│             (MemorySaver — per thread_id)                        │
│                                                                  │
│  DBMS Tools:                                                     │
│  ├── search_dbms_knowledge    ──► Hybrid RAG (BM25+dense+rerank) │
│  ├── explain_sql              ──► Bedrock [sandboxed]            │
│  ├── compare_sql_approaches   ──► Bedrock [sandboxed]            │
│  ├── diagnose_sql_error       ──► Bedrock [sandboxed]            │
│  ├── generate_schema_diagram  ──► Bedrock [sandboxed]            │
│  ├── create_workbook          ──► Bedrock (in-process)           │
│  ├── query_postgres           ──► PostgreSQL read-only           │
│  └── execute_postgres         ──► Human-in-the-loop approval     │
│                                                                  │
│  Networking Tools:                                               │
│  ├── search_networking_knowledge ──► Hybrid RAG (BM25+dense)     │
│  ├── simulate_subnet_calculation ──► Pure Python [sandboxed]     │
│  └── create_networking_workbook  ──► Bedrock (in-process)        │
│                                                                  │
│  Shared Tools (both agents):                                     │
│  ├── generate_quiz            ──► Bedrock [sandboxed]            │
│  └── generate_flashcards      ──► Bedrock [sandboxed] → JSON     │
└──────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
learn-ai-udemy/
├── apps/
│   ├── shared/
│   │   ├── agent_builder.py   # build_agent(system_prompt, tools) — LangGraph ReAct
│   │   ├── llm.py             # get_llm(temperature) — Bedrock/OpenAI factory
│   │   ├── rag_tools.py       # make_search_tool() — hybrid BM25+dense+rerank pipeline
│   │   ├── study_tools.py     # generate_quiz, generate_flashcards (returns JSON)
│   │   ├── flashcard_ui.py    # Streamlit flashcard renderer (legacy)
│   │   └── sandbox.py         # @sandboxed decorator — Modal isolation (USE_MODAL=false default)
│   ├── api/
│   │   ├── main.py            # FastAPI app — all REST endpoints
│   │   ├── agent_runner.py    # invoke_dbms_agent, invoke_networking_agent
│   │   ├── evaluators.py      # _SessionProxy + evaluator wrappers
│   │   └── session_store.py   # Thread-safe in-memory session store
│   ├── dbms_assistant/
│   │   ├── config.py          # PG_CONFIG, VECTOR_STORE_DIR, SYSTEM_PROMPT
│   │   ├── tools.py           # DBMS-specific @tool functions (8 tools)
│   │   ├── evaluator.py       # evaluate_student_sql, analyze_query_plan, track_learning_progress
│   │   ├── routing.py         # is_sql_submission, is_hint_request
│   │   ├── agent.py           # build_agent wrapper, invoke_agent
│   │   └── ui.py              # Streamlit UI — DBMS entry point (legacy)
│   ├── networking_assistant/
│   │   ├── config.py          # VECTOR_STORE_DIR, SYSTEM_PROMPT
│   │   ├── tools.py           # Networking-specific @tool functions (3 tools)
│   │   ├── evaluator.py       # evaluate_networking_answer, track_learning_progress
│   │   ├── routing.py         # is_workbook_answer, is_hint_request
│   │   └── agent.py           # build_agent wrapper, invoke_agent
│   ├── intro_chatbot/
│   │   └── app.py             # Simple RAG chatbot for Intro to AI course
│   ├── pages/
│   │   ├── 1_DBMS_Assistant.py
│   │   └── 2_Networking_Assistant.py
│   └── home.py                # Streamlit landing page (legacy)
├── frontend/                  # React + TypeScript frontend (Vite)
│   ├── src/
│   │   ├── api/client.ts      # Typed fetch wrappers for all FastAPI endpoints
│   │   ├── components/
│   │   │   ├── ChatMessage.tsx          # Markdown + flashcard extraction
│   │   │   ├── FlashcardCarousel.tsx    # Stacked cards, drag-to-swipe, 3D flip
│   │   │   ├── FlashcardCarousel.css    # 3D CSS (backface-visibility, preserve-3d)
│   │   │   ├── WorkbookPanel.tsx        # Step progress sidebar
│   │   │   └── SqlApprovalBanner.tsx    # Human-in-the-loop approve/reject
│   │   ├── pages/
│   │   │   ├── Home.tsx       # Subject selector landing page
│   │   │   └── ChatPage.tsx   # Full chat UI with multi-session support
│   │   └── types/index.ts     # Shared TypeScript interfaces
│   ├── package.json
│   └── vite.config.ts
├── pipeline/
│   ├── process_document.py    # PDF → Chroma vector store (SentenceWindowNodeParser)
│   ├── process_github_repo.py # GitHub repo → Chroma vector store
│   └── build_vector_stores.sh # Shell script — builds all vector stores
├── data/
│   ├── dbms/
│   │   └── DATABASE_MANAGEMENT_SYSTEMS.pdf
│   ├── networking/            # Built from GitHub repo (SystemsApproach/book)
│   └── intro-to-ai/
│       └── Intro_to_AI_transcript.pdf
├── docs/
│   ├── architecture.md
│   ├── api_reference.md
│   ├── testing.md
│   ├── deployment.md
│   ├── security.md
│   └── dbms_agent.md
├── tests/
│   ├── conftest.py            # Streamlit stub, session state reset, modal/boto3 stubs
│   ├── test_dbms_agent.py     # 61 tests — DBMS agent
│   ├── test_networking_agent.py # 43 tests — Networking agent
│   └── test_mcp_server.py     # 37 tests — MCP server
├── .env                       # LLM_PROVIDER, AWS_DEFAULT_REGION, USE_MODAL (never committed)
├── .flake8                    # max-line-length = 120
├── .gitignore
├── conftest.py                # Root conftest — adds project root to sys.path
├── pytest.ini
└── requirements.txt
```

---

## Features

| Feature | Agent | Description |
|---|---|---|
| RAG Q&A | Both | Hybrid BM25+dense retrieval with cross-encoder reranking over Chroma |
| SQL Explainer | DBMS | Breaks down any SQL query clause by clause |
| Quiz Generator | Both | 3-question MCQ on any topic, progressively harder |
| SQL Workbook | DBMS | Multi-step SELECT + DML problems with hidden solutions |
| Networking Workbook | Networking | Multi-step analysis/calculation/design problems with LLM-as-judge evaluation |
| Progressive Hints | Both | 3-level hint system per step — vague → specific → near-solution |
| SQL Evaluation | DBMS | Runs student SQL against live Postgres in a rolled-back transaction |
| Networking Evaluation | Networking | LLM-as-judge scores free-text answers against key points (≥80 = correct) |
| Query Plan Analysis | DBMS | `EXPLAIN ANALYZE` on correct submissions with plain-English interpretation |
| SQL Error Diagnosis | DBMS | Translates raw Postgres errors into beginner-friendly explanations |
| Subnet Calculator | Networking | Pure Python CIDR calculation — network, broadcast, hosts, subnet splitting |
| Alternative Approaches | DBMS | Shows subquery vs JOIN vs CTE alternatives after a correct answer |
| Schema Diagram | DBMS | Text-based ERD from CREATE TABLE SQL |
| Flashcards | Both | 5 term→definition cards with 2-column CSS grid, dynamic height (CSS grid stacking), 3D flip on click, progress bar |
| Learning Progress | Both | Personalized summary of mastered concepts and weak areas at workbook completion |
| Conversation Memory | Both | LangGraph MemorySaver maintains context per session thread |
| Multi-Session | Both | Multiple independent named sessions per browser tab with dropdown switcher |
| Live DB Queries | DBMS | Agent can query real Postgres schema and data via `query_postgres` |
| Human-in-the-Loop | DBMS | Mutating SQL requires user approval before execution |
| Modal Sandbox | Both | Pure-compute tools run in isolated ephemeral containers (opt-in via `USE_MODAL=true`) |
| React Frontend | Both | Full React+TypeScript UI served from Vite, backed by FastAPI |

---

## Agent Tools

### Shared Tools (`apps/shared/study_tools.py`)

#### `generate_quiz(topic)`
Generates a 3-question MCQ on any topic. Questions are progressively harder with answers and explanations. Decorated with `@sandboxed`.

#### `generate_flashcards(topic)`
Generates 5 flashcard pairs (term → definition + example). Returns a JSON string `{topic, cards:[{term,definition,example}]}`. Includes a plain-text fallback parser for when the LLM ignores JSON instructions. Decorated with `@sandboxed`.

---

### DBMS Tools (`apps/dbms_assistant/tools.py`)

#### `search_dbms_knowledge(query)`
Retrieves relevant chunks from the DBMS Chroma vector store using the hybrid RAG pipeline: BM25+dense retrieval → reciprocal rank fusion → cross-encoder reranking → sentence window replacement.

#### `explain_sql(sql_query)`
Breaks down a SQL query clause by clause. Decorated with `@sandboxed`.

#### `compare_sql_approaches(sql_query)`
Shows 1-2 alternative approaches (subquery vs JOIN vs CTE) with trade-offs. Decorated with `@sandboxed`.

#### `diagnose_sql_error(sql_query, error_message)`
Translates a raw Postgres error into a beginner-friendly explanation with a directional fix. Decorated with `@sandboxed`.

#### `generate_schema_diagram(schema_sql)`
Produces a text-based ERD from CREATE TABLE SQL. Decorated with `@sandboxed`.

#### `create_workbook(topic)`
Generates a multi-step SQL workbook. Stores full workbook (including `expected_sql` and `hints`) in `st.session_state` — only problem statements returned to the agent. Runs in-process.

#### `query_postgres(sql)`
Runs a read-only SELECT or introspection query against the connected PostgreSQL database. Runs in-process.

#### `execute_postgres(sql)`
Requests human approval to run a mutating SQL statement. Returns a sentinel string — never executes immediately. Runs in-process.

---

### Networking Tools (`apps/networking_assistant/tools.py`)

#### `search_networking_knowledge(query)`
Retrieves relevant chunks from the networking Chroma vector store using the hybrid RAG pipeline.

#### `simulate_subnet_calculation(cidr)`
Pure Python CIDR calculation using the `ipaddress` module. Handles subnet splitting. Decorated with `@sandboxed`.

#### `create_networking_workbook(topic)`
Generates a multi-step networking workbook. Stores full workbook in `net_*` session state keys. Runs in-process.

---

## Workbook System

### DBMS Workbook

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
advance to Step 2 → Step 3 (DML)
        │
        ▼
  track_learning_progress()
```

### Networking Workbook

```
create_networking_workbook("topic")
        │
        ▼
  Step 1 presented (analysis/calculation/design)
        │
   student submits free-text answer
        │
        ▼
  evaluate_networking_answer()   ← LLM-as-judge, score 0-100
        │
   ┌────┴────┐
 ≥80?      <80?
   │           │
advance    encourage +
           hint available
        │
        ▼
  track_learning_progress()
```

---

## SQL Evaluation Engine

All queries run inside a single transaction that is **always rolled back** — no data ever persists.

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

## RAG Pipeline

Three improvements over the baseline LangChain+Chroma+MMR stack:

1. **Hybrid retrieval** — BM25 (keyword) + dense (embedding) results merged via reciprocal rank fusion
2. **Cross-encoder reranker** — `cross-encoder/ms-marco-MiniLM-L-2-v2` rescores top-10 candidates, returns top-4
3. **Sentence window chunking** — `SentenceWindowNodeParser(window_size=3)` in the pipeline; at query time, bare sentence chunks are replaced with their surrounding 3-sentence window for richer context

---

## Modal Sandbox

`apps/shared/sandbox.py` provides a `@sandboxed` decorator that runs eligible tools in isolated Modal containers.

**Default behaviour (`USE_MODAL=false`)**: the decorator is a passthrough — zero overhead, zero Modal dependency.

**When enabled (`USE_MODAL=true`)**: each decorated tool call spins up an ephemeral Modal container, executes, and is destroyed.

### Tools decorated with `@sandboxed`

| Tool | Why sandboxed |
|---|---|
| `explain_sql`, `compare_sql_approaches`, `diagnose_sql_error`, `generate_schema_diagram` | Pure LLM calls, no session state |
| `simulate_subnet_calculation` | Pure compute, no session state |
| `generate_quiz`, `generate_flashcards` | Pure LLM calls, shared across agents |

### Tools intentionally NOT sandboxed

| Tool | Why excluded |
|---|---|
| `create_workbook`, `create_networking_workbook` | Write to `st.session_state` — must run in-process |
| `query_postgres`, `execute_postgres` | Need `PG_CONFIG` + session state — must run in-process |

### Enabling Modal

```bash
modal token new
modal secret create openai-secret OPENAI_API_KEY=sk-...
modal secret create aws-bedrock-secret AWS_ACCESS_KEY_ID=... AWS_SECRET_ACCESS_KEY=...
# .env
USE_MODAL=true
```

---

## Setup

**Prerequisites:**
- Python 3.11+
- Node.js 18+ (for React frontend)
- [Postgres.app](https://postgresapp.com/) (macOS) or any PostgreSQL 14+ instance
- AWS account with Bedrock model access enabled (Claude 3.5 Haiku) — or OpenAI API key

**1. Clone and set up Python environment**
```bash
git clone git@github.com:sudhir512kj/learn-ai-udemy.git
cd learn-ai-udemy
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**2. Set environment variables**
```bash
cp .env.example .env
```

Edit `.env`:
```bash
LLM_PROVIDER=bedrock
AWS_DEFAULT_REGION=us-east-1
USE_MODAL=false

# Optional: enable LangSmith tracing
# LANGCHAIN_TRACING_V2=true
# LANGCHAIN_API_KEY=ls__...
# LANGCHAIN_PROJECT=learn-ai-udemy
```

**3. Configure PostgreSQL** (DBMS agent only)

Update `PG_CONFIG` in `apps/dbms_assistant/config.py`.

**4. Build the vector stores**
```bash
python pipeline/process_document.py data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf data/dbms
python pipeline/process_document.py data/intro-to-ai/Intro_to_AI_transcript.pdf data/intro-to-ai
bash pipeline/build_vector_stores.sh --subject networking
```

**5. Set up the React frontend**
```bash
cd frontend
npm install
```

---

## Running the Apps

**FastAPI backend:**
```bash
uvicorn apps.api.main:app --reload --port 8000
```

**React frontend:**
```bash
cd frontend && npm run dev   # http://localhost:5173
```

**Legacy Streamlit multi-page app:**
```bash
streamlit run apps/home.py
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

- 141 tests across 3 test files, 90% coverage
- Zero API cost — all Bedrock, OpenAI, Chroma, PostgreSQL, and Modal calls are mocked

| File | Tests | Coverage |
|---|---|---|
| `tests/test_dbms_agent.py` | 61 | DBMS tools, evaluator, routing, agent |
| `tests/test_networking_agent.py` | 43 | Networking tools, evaluator, routing |
| `tests/test_mcp_server.py` | 37 | MCP server validator, sanitizer, auth, tools |

---

## Building the Vector Stores

```bash
# DBMS (from PDF)
python pipeline/process_document.py data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf data/dbms

# Networking (from GitHub repo)
bash pipeline/build_vector_stores.sh --subject networking
# or directly:
python pipeline/process_github_repo.py https://github.com/SystemsApproach/book data/networking --keep-clone

# All subjects
bash pipeline/build_vector_stores.sh
```

---

## Session State Reference

### DBMS Agent Keys

| Key | Type | Description |
|---|---|---|
| `sessions` | `dict` | All named sessions: `{name: {messages, thread_id, ...}}` |
| `active_session` | `str` | Name of the currently active session |
| `messages` | `list` | Chat history for UI rendering |
| `thread_id` | `str` | LangGraph MemorySaver thread identifier |
| `active_workbook` | `dict` | Full workbook including `expected_sql` and `hints` |
| `current_step` | `int` | 0-based index of the current workbook step |
| `hint_level` | `int` | Number of hints revealed for the current step |
| `attempts` | `int` | Number of SQL submissions for the current step |
| `step_results` | `list[dict]` | Per-step result: `{correct, attempts, hints_used}` |
| `pending_input` | `str` | Starter prompt clicked — consumed on next rerun |
| `pending_sql_approval` | `str` | Mutating SQL awaiting human approval |

### Networking Agent Keys (prefixed `net_`)

| Key | Type | Description |
|---|---|---|
| `net_active_workbook` | `dict` | Full workbook including `expected_answer`, `key_points`, `hints` |
| `net_current_step` | `int` | 0-based index of the current workbook step |
| `net_hint_level` | `int` | Number of hints revealed for the current step |
| `net_attempts` | `int` | Number of answer submissions for the current step |
| `net_step_results` | `list[dict]` | Per-step result: `{correct, score, attempts, hints_used}` |

### FastAPI Session Store (`apps/api/session_store.py`)

Thread-safe in-memory dict keyed by `thread_id`. The `_SessionProxy` class in `evaluators.py` patches `st.session_state` per-thread before calling existing evaluator/agent functions, then restores it — zero code duplication from the Streamlit layer.

---

## Extending the Platform

### Add a new subject agent

1. Create `apps/<subject>_assistant/config.py` — `VECTOR_STORE_DIR`, `SYSTEM_PROMPT`
2. Create `apps/<subject>_assistant/tools.py` — subject-specific `@tool` functions
3. Create `apps/<subject>_assistant/agent.py` — thin wrapper around `build_agent`
4. Add a new route in `apps/api/main.py`
5. Build the vector store: `python pipeline/process_document.py data/<subject>/book.pdf data/<subject>`

### Add a new agent tool

1. Define a function with `@tool` in the subject's `tools.py`
2. Add `@sandboxed` if the tool is a pure LLM call or pure compute (no `st.session_state` access)
3. Add it to the `tools` tuple in the subject's `agent.py`
4. Add a bullet describing it in `SYSTEM_PROMPT` in `config.py`
5. Restart the app to clear `@st.cache_resource`

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM | AWS Bedrock — Claude 3.5 Haiku (default) / GPT-4o-mini (OpenAI fallback) |
| Agent Framework | LangGraph ReAct |
| Agent Memory | LangGraph MemorySaver |
| RAG / Vector Store | Chroma + `text-embedding-3-small` (OpenAI embeddings) |
| RAG Retrieval | Hybrid BM25+dense (LlamaIndex) + cross-encoder reranker + sentence window |
| PDF Processing | PyMuPDF + Tesseract OCR + SentenceWindowNodeParser |
| Database | PostgreSQL (psycopg2) |
| Backend API | FastAPI + uvicorn |
| Frontend | React 18 + TypeScript + Vite + Framer Motion |
| UI (legacy) | Streamlit multi-page |
| Sandbox | Modal (opt-in, `USE_MODAL=true`) |
| Testing | pytest + unittest.mock |
| Linting | flake8 (max-line-length=120) |
| Branch Protection | GitHub Ruleset — PR required, 1 approval, stale review dismissal |
