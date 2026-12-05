# Architecture

## System Overview

The platform is a multi-agent Streamlit application. Each subject (DBMS, Networking) has its own agent, tools, evaluator, and routing module. All agents share infrastructure in `apps/shared/`: the LLM factory, RAG tool factory, study tools, agent builder, and Modal sandbox wrapper. There is no microservices boundary — all components run in the same Python process. This is intentional: Streamlit's execution model reruns the entire script on every user interaction, so simplicity and fast startup matter more than horizontal scalability.

### LLM Provider

All LLM calls go through `apps/shared/llm.py`. The provider is controlled by the `LLM_PROVIDER` env var:
- `bedrock` (default) — AWS Bedrock Claude 3.5 Haiku via `ChatBedrockConverse`. Credentials from `~/.aws/credentials` or instance role.
- `openai` — GPT-4o-mini via `ChatOpenAI`. Requires `OPENAI_API_KEY`.

RAG embeddings still use OpenAI `text-embedding-3-small` — the vector stores were built with OpenAI embeddings and cannot be swapped without rebuilding.

### Modal Sandbox

Pure-compute tools (LLM calls with no session state access) are decorated with `@sandboxed` from `apps/shared/sandbox.py`. When `USE_MODAL=false` (default), the decorator is a passthrough — zero overhead. When `USE_MODAL=true`, each tool call runs in an isolated ephemeral Modal container that is destroyed after the call returns. See [Modal Sandbox](#modal-sandbox-1) section below.

```
Browser
  │  HTTP (Streamlit WebSocket)
  ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Streamlit Process                           │
│                                                                 │
│  apps/home.py  ──► subject selector                            │
│  apps/pages/1_DBMS_Assistant.py                                 │
│  apps/pages/2_Networking_Assistant.py                           │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  routing.py (per agent)                                  │  │
│  │  DBMS:       is_sql_submission? / is_hint_request?       │  │
│  │  Networking: is_workbook_answer? / is_hint_request?      │  │
│  └──┬──────┬──────┬───────────────────────────────────────┘  │
│     │      │      │                                            │
│  eval   hint   agent                                           │
│     │      │      │                                            │
│  ┌──▼──┐   │  ┌───▼──────────────────────────────────────┐   │
│  │eval │   │  │  LangGraph ReAct Agent                   │   │
│  │uato │   │  │  Bedrock Claude 3.5 Haiku                │   │
│  │r.py │   │  │  MemorySaver (per thread_id)             │   │
│  └──┬──┘   │  │                                          │   │
│     │      │  │  Tools → apps/shared/sandbox.py          │   │
│     │      │  │  [sandboxed] = Modal container (opt-in)  │   │
│     ▼      │  └──────────────────────────────────────────┘   │
│  PostgreSQL│                                                   │
│  Chroma    └── serve hint from st.session_state               │
│  Bedrock / OpenAI API                                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## Execution Flow

Every user message follows this path:

```
user types message
        │
        ▼
st.session_state updated (message appended)
        │
        ▼
Streamlit reruns ui.py from top
        │
        ▼
routing.py checks message
        │
   ┌────┴──────────────────────────────┐
   │                                   │
is_sql_submission()?           is_hint_request()?
   │                                   │
   ▼                                   ▼
evaluate_student_sql()         serve hint from
   │                           session_state
   ├── correct                 (no agent call)
   │     ├── analyze_query_plan()
   │     ├── advance current_step
   │     └── if workbook done → track_learning_progress()
   │
   ├── incorrect
   │     └── invoke_agent() with eval result
   │
   └── error
         └── invoke_agent() → diagnose_sql_error tool
                                   │
                                   ▼
                             else: invoke_agent()
                             (general DBMS question)
```

---

## State Management

Streamlit reruns the entire script on every interaction. State is preserved across reruns via `st.session_state`, which acts as the single source of truth for all runtime data.

```
st.session_state
├── sessions             — dict of {name: session_data} for all named sessions
├── active_session       — name of the currently active session
├── messages             — chat history for the active session (HumanMessage | AIMessage list)
├── thread_id            — LangGraph MemorySaver key for the active session
├── active_workbook      — full workbook dict (schema, seed, steps with expected_sql + hints)
├── current_step         — 0-based index into workbook["steps"]
├── hint_level           — hints revealed for current step (0–3)
├── attempts             — SQL submissions for current step
├── step_results         — [{correct, attempts, hints_used}, ...] per completed step
├── pending_input        — starter prompt clicked, consumed on next rerun
└── pending_sql_approval — mutating SQL awaiting human approval

Each entry in `sessions` stores the same keys for that session. `_save_session()` persists
top-level keys back into `sessions[name]`; `_load_session()` restores them when switching.
```

The LangGraph `MemorySaver` maintains a separate message history keyed by `thread_id`. This is the agent's conversation memory — it includes all `HumanMessage`, `AIMessage`, and `ToolMessage` objects from the LangGraph perspective. The `st.session_state.messages` list is a parallel structure used only for UI rendering.

---

## The ToolMessage Mismatch Problem

This is the most important architectural constraint in the codebase.

LangGraph's `MemorySaver` persists the full message graph per `thread_id`. When Streamlit reruns the script (which happens after every interaction), `MemorySaver` replays the stored message history. If a `@tool` function writes to `st.session_state` during a tool call, the following sequence breaks:

```
Run 1:
  Agent calls create_workbook tool
  Tool writes to st.session_state.active_workbook  ← side effect
  MemorySaver stores: [HumanMsg, AIMsg(tool_call), ToolMsg(result)]

Run 2 (Streamlit rerun):
  MemorySaver replays stored messages
  Finds AIMsg with tool_calls but no matching ToolMsg in new thread
  Raises: ValueError: Found AIMessages with tool_calls that do not
          have a corresponding ToolMessage
```

**Solution**: All functions that touch `st.session_state` or PostgreSQL are plain Python functions in `evaluator.py`, called directly from `ui.py`. They are never registered as `@tool` functions. The agent only calls tools that are stateless (LLM calls, Chroma retrieval).

The one exception is `create_workbook` — it writes to `st.session_state` inside a `@tool` function. This works because `create_workbook` is called once per workbook creation and the Streamlit rerun that follows reads the session state that was just written. The MemorySaver replay issue doesn't trigger because the tool call completes before the rerun.

---

## LangGraph ReAct Agent

The agent uses LangGraph's `create_react_agent` with the following configuration:

```python
llm = get_llm(temperature=0.2)   # Bedrock Claude 3.5 Haiku or OpenAI GPT-4o-mini
memory = MemorySaver()
agent = create_react_agent(model=llm, tools=tools, checkpointer=memory, prompt=SYSTEM_PROMPT)
```

The ReAct loop:
```
User message
    │
    ▼
LLM decides: answer directly OR call a tool
    │
    ├── call tool → ToolMessage added to history → LLM sees result → decides again
    │   (can chain multiple tool calls)
    │
    └── answer directly → AIMessage (no tool_calls) → returned to UI
```

`invoke_agent()` returns a `tuple[str, str | None]` — the final response and any pending SQL:

```python
# Snapshot message count before invocation
before_count = len(agent.get_state(config).values.get("messages", []))
result = agent.invoke(...)
new_messages = result["messages"][before_count:]

# Scan only NEW ToolMessages for PENDING_APPROVAL sentinel
pending_sql = next(
    (msg.content[len(PENDING_APPROVAL_PREFIX):].split("\n")[0].strip()
     for msg in new_messages
     if isinstance(msg, ToolMessage) and msg.content.startswith(PENDING_APPROVAL_PREFIX)),
    None
)
```

Scanning only `new_messages` (not the full thread history) prevents old `PENDING_APPROVAL`
ToolMessages from re-triggering the approval banner on subsequent prompts.

---

## Human-in-the-Loop SQL Approval

Mutating SQL (INSERT, UPDATE, DELETE, DROP, CREATE, ALTER, TRUNCATE) requires explicit user
approval before execution. The `execute_postgres` tool returns a sentinel string instead of
writing to `st.session_state` directly (tools run in a background thread with no Streamlit
`ScriptRunContext` — writes are silently dropped).

```
Agent calls execute_postgres
        │
        ▼
tool returns: "PENDING_APPROVAL:<sql>\n..."
        │
        ▼
invoke_agent() detects sentinel in new ToolMessages only
        │
        ▼
ui.py sets st.session_state.pending_sql_approval (main thread)
        │
        ▼
st.rerun() → approval banner renders above chat input
  ⚠️ warning + SQL code block + [✅ Approve & Run] [❌ Reject]
        │
   ┌────┴────┐
approve    reject
   │           │
psycopg2   clear state
execute
   │
notify_agent_approval()
  → agent.update_state() only (no LLM call)
```

`notify_agent_approval()` uses `agent.update_state()` not `agent.invoke()` — writing directly
to MemorySaver without triggering a new ReAct loop prevents the agent from calling
`execute_postgres` again as a follow-up action.

Approval buttons use `on_click` callbacks per Streamlit button docs — callbacks run before
the script reruns, ensuring session state is correct when the banner check at the top executes.

---

## Multi-Session Support

The app supports multiple independent named sessions per browser tab. Each session has its own
`thread_id` (isolated LangGraph MemorySaver thread), `messages`, workbook state, and
`pending_sql_approval`. The sidebar shows a dropdown and a ➕ New Session button.

Session management functions in `ui.py`:

| Function | Purpose |
|---|---|
| `_default_session(name)` | Creates a fresh session dict with a new uuid-based `thread_id` |
| `_load_session(name)` | Copies `sessions[name]` keys into `st.session_state` top-level |
| `_save_session(name)` | Copies top-level keys back into `sessions[name]` |
| `_switch_session(name)` | Save current + load new |
| `_new_session()` | Create Session N, switch to it |

Sessions are in-memory only — lost on page refresh or server restart. For persistent
multi-user sessions, see the deployment guide.

---


## Human-in-the-Loop SQL Approval

Mutating SQL requires explicit user approval before execution. The `execute_postgres` tool
returns a sentinel string instead of writing to `st.session_state` directly — tools run in a
background thread with no Streamlit `ScriptRunContext`, so writes are silently dropped.

```
Agent calls execute_postgres
        │
        ▼
tool returns: "PENDING_APPROVAL:<sql>\n..."
        │
        ▼
invoke_agent() detects sentinel in NEW ToolMessages only (before_count snapshot)
        │
        ▼
ui.py sets st.session_state.pending_sql_approval on main thread
        │
        ▼
st.rerun() → approval banner renders above chat input
        │
   ┌────┴────┐
approve    reject
   │           │
psycopg2   clear state
execute
   │
notify_agent_approval() → agent.update_state() only, no LLM call
```

`notify_agent_approval()` uses `agent.update_state()` not `agent.invoke()` to avoid triggering
a new ReAct loop that would call `execute_postgres` again as a follow-up.

Approval buttons use `on_click` callbacks per Streamlit button docs — callbacks run before the
script reruns, ensuring session state is correct when the banner check at the top executes.

---

## Multi-Session Support

The app supports multiple independent named sessions per browser tab. Each session has its own
`thread_id` (isolated LangGraph MemorySaver thread), `messages`, workbook state, and
`pending_sql_approval`. The sidebar shows a dropdown and a New Session button.

| Function | Purpose |
|---|---|
| `_default_session(name)` | Creates a fresh session dict with a new uuid-based `thread_id` |
| `_load_session(name)` | Copies `sessions[name]` keys into `st.session_state` top-level |
| `_save_session(name)` | Copies top-level keys back into `sessions[name]` |
| `_switch_session(name)` | Save current + load new |
| `_new_session()` | Create Session N, switch to it |

Sessions are in-memory only — lost on page refresh or server restart.

---


## RAG Pipeline

Three improvements over the baseline LangChain+Chroma+MMR stack:

```
PDF / GitHub repo
    │
    ▼
process_document.py / process_github_repo.py
    │
    ├── is_scanned_pdf()?
    │     ├── yes → OCR each page with Tesseract
    │     └── no  → extract text with PyMuPDF
    │
    ├── extract embedded images → LLM vision → description text
    │
    ├── split text into theory / code chunks (regex CODE_PATTERN)
    │
    ├── SentenceWindowNodeParser(window_size=3) on theory chunks  ← NEW
    │   stores surrounding 3-sentence window in chunk metadata
    │   (code and image chunks kept intact)
    │
    └── Chroma.from_documents() → persist to data/<subject>/
                │
                ▼
        chroma.sqlite3 + embedding vectors on disk

At query time:
    search_dbms_knowledge(query)
        │
        ▼
    _hybrid_retrieve()  ← NEW
        ├── dense: Chroma similarity_search (k=10)
        └── BM25: BM25Retriever (k=10)
              │
              ▼
        reciprocal rank fusion → merged candidate list
              │
              ▼
        _rerank()  ← NEW
        cross-encoder/ms-marco-MiniLM-L-2-v2 → top-4
              │
              ▼
        _replace_with_window()  ← NEW
        swap bare sentence with 3-sentence window if available
              │
              ▼
        4 enriched chunks returned with page + type metadata
```

**Why hybrid over MMR**: BM25 catches exact keyword matches that dense retrieval misses (e.g. SQL function names, error codes). RRF merges both ranked lists without requiring score normalization. The cross-encoder reranker then rescores the merged candidates with full query-document attention — significantly better than cosine similarity for technical content.

---

## PostgreSQL Evaluation Engine

All SQL execution happens inside a single transaction that is always rolled back. No schema or data ever persists.

```
psycopg2.connect(**PG_CONFIG)
conn.autocommit = False          ← explicit transaction control
    │
    ├── cur.execute(schema_sql)  ← CREATE TABLE statements
    ├── cur.execute(seed_sql)    ← INSERT seed data
    │
    ├── [SELECT path]
    │     ├── execute expected_sql → capture rows + cols
    │     ├── execute student_sql  → capture rows + cols
    │     └── compare sorted(rows) + col names
    │
    ├── [DML path]
    │     ├── capture before_state (SELECT * FROM each table)
    │     ├── execute expected_sql → capture expected_after
    │     ├── conn.rollback()
    │     ├── re-execute schema_sql + seed_sql
    │     ├── execute student_sql  → capture student_after
    │     └── compare student_after == expected_after
    │
    └── conn.rollback()          ← always, in finally block
        conn.close()
```

The DML path requires two full setup cycles (schema + seed) because the expected and student states must be captured independently from the same starting point.

---

## Caching Strategy

Two `@st.cache_resource` decorators prevent expensive re-initialization on every Streamlit rerun:

| Cached resource | Function | Cost without cache |
|---|---|---|
| Chroma retriever | `load_retriever()` in `tools.py` | Disk read + embedding model init on every message |
| LangGraph agent | `build_agent()` in `agent.py` | MemorySaver reset (loses conversation history) on every message |

`@st.cache_resource` persists the cached object for the lifetime of the Streamlit server process, shared across all sessions. This means all users share the same Chroma retriever and agent instance — which is fine for a single-user local deployment but would require per-session agent instances for multi-user production.

---

## Data Flow: Workbook Security

The workbook contains sensitive data (`expected_sql`, `hints`) that must never reach the LLM context:

```
create_workbook tool called by agent
        │
        ▼
LLM generates full workbook JSON (with expected_sql + hints)
        │
        ├── Full workbook → st.session_state.active_workbook  (never leaves process memory)
        │
        └── Stripped workbook → returned to agent as ToolMessage
              {topic, schema_sql, total_steps, steps: [{step, query_type, problem}]}
              (no expected_sql, no hints)

When student submits SQL:
        │
        ▼
evaluate_student_sql() reads expected_sql from st.session_state
        │
        ▼
Comparison result sent to agent as a message
        │
        ▼
Agent sees: {status: correct/incorrect, student_rows, ...}
Agent does NOT see: expected_sql (unless status == correct, then it's included for display)
```

`expected_sql` is only included in the evaluation result when `status == "correct"` — at that point the student has already solved the problem, so revealing it is safe and useful for learning.

---

## Modal Sandbox

`apps/shared/sandbox.py` provides a `@sandboxed` decorator for tool execution isolation.

### Decision: which tools are sandboxed

```
Tool call decided by LLM
        │
        ▼
Is the tool decorated with @sandboxed?
        │
   ┌────┴────┐
  yes        no
   │          │
USE_MODAL?   run in-process (always)
   │          (create_workbook, query_postgres,
  true  false  execute_postgres, create_networking_workbook)
   │      │
Modal   passthrough
container (fn returned unchanged,
spins up  zero overhead)
executes
destroyed
```

### Why some tools cannot be sandboxed

Tools that write to `st.session_state` or need `PG_CONFIG` must run in the same process as Streamlit. Modal containers are separate processes with no access to the parent's memory.

| Tool | Reason excluded |
|---|---|
| `create_workbook` | Writes `active_workbook`, `current_step`, `hint_level`, `attempts`, `step_results` to session state |
| `create_networking_workbook` | Writes `net_*` session state keys |
| `query_postgres` | Needs `PG_CONFIG` from config; returns data to agent in-process |
| `execute_postgres` | Returns sentinel string read by `invoke_agent()` on main thread |

### Sandbox isolation benefits

When `USE_MODAL=true`:
- A compromised tool execution cannot read agent memory (separate process)
- No persistent filesystem between runs — no data lingers after the call
- Each sandbox has its own network namespace — outbound calls are controllable
- `timeout=60` kills runaway LLM calls that hang
- `retries=1` handles transient Modal cold-start failures transparently

### Cold start behaviour

Modal containers have a ~300ms warm start and up to 2-3s cold start. Given the ReAct loop already takes 2-6s per step (LLM reasoning), warm starts are imperceptible. Cold starts add one noticeable delay on the first tool call per session.
