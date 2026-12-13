---
name: learn-ai-development
description: "**[REQUIRED]** Use for ALL development tasks in this project: adding agent tools, new subject agents, evaluators, routing logic, FastAPI endpoints, React frontend changes, RAG pipeline changes, tests, CI/CD, or any architecture decision. Triggers: tool, agent, evaluator, routing, workbook, RAG, Chroma, LangGraph, Bedrock, FastAPI, React, frontend, ChatPage, FlashcardCarousel, session state, thread_id, sandboxed, Modal, PostgreSQL, evaluate_student_sql, create_workbook, pytest, flake8, coverage, ci.yml, requirements.txt."
---

# Learn AI — Development Skill

## Project Stack

| Layer | Technology |
|---|---|
| LLM | AWS Bedrock Claude 3.5 Haiku (`LLM_PROVIDER=bedrock`) or GPT-4o-mini (`LLM_PROVIDER=openai`) |
| Agent framework | LangGraph `create_react_agent` + `MemorySaver` per `thread_id` |
| RAG | Chroma + OpenAI `text-embedding-3-small` + hybrid BM25+dense + cross-encoder rerank + sentence window |
| Backend API | FastAPI (`apps/api/main.py`) on port 8000 |
| Frontend | React 18 + TypeScript + Vite on port 5173 |
| Legacy UI | Streamlit multi-page (`apps/home.py`) |
| Database | PostgreSQL via psycopg2 |
| Sandbox | Modal (`USE_MODAL=false` default — `@sandboxed` is a passthrough) |
| Tests | pytest, all external calls mocked, 141 tests, ≥ 90% coverage |
| Linting | flake8, `max-line-length = 120` (`.flake8` at project root) |

## Workflow

```
Step 1: Identify what layer is being changed
    ↓
Step 2: Load the architecture constraints for that layer
    ↓
Step 3: Make the change following the conventions below
    ↓
Step 4: Run lint + tests, confirm green
    ↓
Step 5: Update docs in the same commit
```

---

## Step 1: Identify the Layer

| What the user wants | Layer |
|---|---|
| New agent tool, evaluator, routing logic, workbook | Backend — `apps/<subject>_assistant/` |
| New subject agent (OS, DSA, etc.) | Backend — new `apps/<subject>_assistant/` module |
| FastAPI endpoint | Backend — `apps/api/main.py` |
| React component, page, session state | Frontend — `frontend/src/` |
| RAG pipeline, vector store, chunking | Pipeline — `pipeline/` + `apps/shared/rag_tools.py` |
| Shared LLM, agent builder, study tools | `apps/shared/` |
| Tests | `tests/` |
| CI/CD, GitHub Actions | `.github/workflows/` |
| Dependencies | `requirements.txt` or `requirements-dev.txt` |

---

## Step 2: Architecture Constraints (read before touching any layer)

### ToolMessage mismatch rule — CRITICAL
Functions that write to `st.session_state` or connect to PostgreSQL must **never** be `@tool` functions. They are plain Python functions called directly from `ui.py` or `evaluator.py`. Violating this causes:
```
ValueError: Found AIMessages with tool_calls that do not have a corresponding ToolMessage
```
on Streamlit rerun because LangGraph's `MemorySaver` replays the stored message graph.

**Exception**: `create_workbook` and `create_networking_workbook` write to session state inside `@tool` — this works because the tool call completes before the rerun that reads the state.

### Sandboxing rule
`@sandboxed` is only for tools with no side effects (pure LLM calls, pure compute). Tools that need `st.session_state` or `PG_CONFIG` must run in-process. `USE_MODAL=false` by default — the decorator is a passthrough.

| Sandboxed | Not sandboxed |
|---|---|
| `explain_sql`, `compare_sql_approaches`, `diagnose_sql_error`, `generate_schema_diagram` | `create_workbook`, `create_networking_workbook` |
| `simulate_subnet_calculation` | `query_postgres`, `execute_postgres` |
| `generate_quiz`, `generate_flashcards` | |

### SQL evaluation rule
All student SQL runs inside a transaction that is **always rolled back** in a `finally` block. DML evaluation requires two full setup cycles (schema + seed) to capture expected and student states independently.

### Workbook security rule
`expected_sql` and `hints` are stored in `st.session_state.active_workbook` and never included in the ToolMessage returned to the agent. Only reveal `expected_sql` in the evaluation result when `status == "correct"`.

### Human-in-the-loop rule
`execute_postgres` returns a sentinel string `PENDING_APPROVAL:<sql>`. `invoke_agent()` detects it in **new messages only** (snapshot `before_count` before invocation). `notify_agent_approval()` uses `agent.update_state()` not `agent.invoke()` to avoid triggering a new ReAct loop.

### React StrictMode double-invoke rule
Never call `setActiveSession` inside a `setSessions` functional updater — StrictMode double-invokes it, creating duplicate sessions. Compute the name outside the updater, call `setActiveSession` separately.

---

## Step 3: Conventions by Layer

### Adding a new agent tool

1. Define `@tool` in `apps/<subject>_assistant/tools.py`
2. Add `@sandboxed` if pure LLM call or pure compute (no session state, no DB)
3. Add to `tools` tuple in `apps/<subject>_assistant/agent.py`
4. Add a bullet describing it in `SYSTEM_PROMPT` in `config.py`
5. Write tests — mock the LLM/DB call, assert return shape
6. Update `docs/api_reference.md` and README agent tools section

### Adding a new subject agent

1. `apps/<subject>_assistant/config.py` — `VECTOR_STORE_DIR`, `SYSTEM_PROMPT`
2. `apps/<subject>_assistant/tools.py` — `@tool` functions
3. `apps/<subject>_assistant/evaluator.py` — evaluation logic
4. `apps/<subject>_assistant/routing.py` — `is_<type>_answer()`, `is_hint_request()`
5. `apps/<subject>_assistant/agent.py` — thin wrapper around `build_agent`
6. `apps/api/main.py` — new FastAPI route
7. `frontend/src/pages/ChatPage.tsx` — subject selector entry
8. `pipeline/` — build vector store from PDF or GitHub repo
9. `tests/test_<subject>_agent.py`

### Adding a FastAPI endpoint

- Routes live in `apps/api/main.py`
- Agent invocation goes through `apps/api/agent_runner.py`
- Evaluator wrappers go in `apps/api/evaluators.py` — use `_SessionProxy` to patch `st.session_state` per-thread
- Session store is `apps/api/session_store.py` — thread-safe in-memory dict keyed by `thread_id`

### Frontend conventions

- Typed fetch wrappers in `frontend/src/api/client.ts`
- Shared TypeScript interfaces in `frontend/src/types/index.ts`
- Multi-session state: `sessions: Record<string, SessionData>`, `activeSession: string`
- `createSession()` pattern: compute name before `setSessions`, call `setActiveSession` separately
- Navigation: use `useNavigate` from `react-router-dom`
- Flashcard rendering: `ChatMessage` extracts JSON via `extractFlashcards()` (strips markdown fences, matches `"cards":` array). Agent messages containing flashcard JSON render `FlashcardCarousel` inline below the intro text; the raw JSON blob is stripped from the displayed markdown. `maxWidth` is `100%` for flashcard messages so the 2-column grid has full width.
- `FlashcardCarousel` uses CSS grid stacking (`grid-area: 1/1` on both faces) for dynamic height — no fixed height, no scrollbars. Both faces occupy the same grid cell; the taller one sets the row height. Hidden face uses `visibility: hidden` (not `display: none`) to preserve height contribution.

### Dependency management

- Runtime deps → `requirements.txt` (pinned versions)
- Dev/test deps → `requirements-dev.txt`
- Transitive deps are not always pulled in — if a package needs a sub-dependency, pin it explicitly (e.g. `rank-bm25` after `llama-index-retrievers-bm25`)
- After adding: run `pip-audit -r requirements.txt` to check for CVEs

### Environment variables

Always add new env vars to both `.env` (with real or placeholder value) and `.env.example` (with comment). Never commit `.env`.

| Variable | Notes |
|---|---|
| `LLM_PROVIDER` | `bedrock` or `openai` |
| `OPENAI_API_KEY` | Also used for embeddings regardless of LLM provider |
| `AWS_DEFAULT_REGION` | Required if `LLM_PROVIDER=bedrock` |
| `USE_MODAL` | `false` default — `@sandboxed` is a passthrough |
| `LANGCHAIN_TRACING_V2` | `true` to enable LangSmith — zero code changes needed |
| `LANGCHAIN_API_KEY` | LangSmith API key |
| `LANGCHAIN_PROJECT` | LangSmith project name |

---

## Step 4: Lint + Tests

```bash
# Lint
flake8 apps/ pipeline/ tests/ --max-line-length=120 --extend-ignore=E203,W503

# Tests
pytest tests/ -v --cov=apps --cov-report=term-missing
```

Common flake8 failures to fix (not silence with `# noqa`):
- `F401` unused import — remove it
- `E741` ambiguous variable name — rename `l` → `line`, `O` → `count`
- `E501` line too long — break at logical boundary

Coverage exclusions (already in `pytest.ini` `omit`):
- `apps/api/*`, `apps/shared/flashcard_ui.py`, `apps/mcp_server/*`, `apps/shared/sandbox.py`

---

## Step 5: Docs to Update

| Changed | Update these docs |
|---|---|
| Any user-visible feature | `README.md` features table |
| Agent tool added/changed | `docs/api_reference.md`, `docs/dbms_agent.md` or subject doc |
| Architecture / flow changed | `docs/architecture.md` |
| New env var | `README.md` setup section, `docs/deployment.md` env vars table |
| Test count / coverage changed | `docs/testing.md` |
| Security boundary changed | `docs/security.md` |
| Monitoring / logging changed | `docs/observability.md` |

Docs travel with code — update in the **same commit** as the feature.

---

## Commit Convention

```
<type>: <short description>

Types: feat | fix | docs | refactor | test | ci | chore
```

One concern per commit. Examples:
- `feat: add OS agent with RAG and workbook tools`
- `fix: resolve ToolMessage mismatch in create_workbook`
- `docs: update README and api_reference for new tool`
- `ci: add rag-eval job triggered on pipeline changes`

---

## CI Pipeline (`.github/workflows/ci.yml`)

| Job | Tool | Gate |
|---|---|---|
| `lint` | flake8 + flake8-bugbear | Must pass |
| `security` | bandit | Report uploaded, non-blocking |
| `dependency-audit` | pip-audit | Must pass |
| `test` | pytest + coverage, Python 3.11 + 3.12 matrix | Must pass |

CI is a required gate before CD (`cd-dev.yml` on `develop`, `cd-prod.yml` on `main`).

## Branch Protection

`main` is protected by two GitHub Rulesets — PR + 1 approval required. Admin bypass uses `RepositoryRole` actor type (ID `5`), not `User` actor type (which only bypasses web UI merges, not `git push`).
