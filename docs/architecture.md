# Architecture

## System Overview

The DBMS Learning Assistant is a single-process Streamlit application. All components — the LangGraph agent, Chroma vector store, and PostgreSQL evaluation engine — run in the same Python process. There is no microservices boundary, no message queue, and no async layer. This is intentional: Streamlit's execution model reruns the entire script on every user interaction, so simplicity and fast startup matter more than horizontal scalability.

```
Browser
  │  HTTP (Streamlit WebSocket)
  ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Streamlit Process                        │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │                        ui.py                             │  │
│  │                                                          │  │
│  │   Sidebar                    Chat Panel                  │  │
│  │   ├── Progress bar           ├── Message history         │  │
│  │   ├── Step status            ├── Chat input              │  │
│  │   ├── Current problem        └── Starter prompts         │  │
│  │   ├── Schema expander                                     │  │
│  │   ├── Hint button                                         │  │
│  │   └── Learning insights                                   │  │
│  └──────────────────┬───────────────────────────────────────┘  │
│                     │                                           │
│          ┌──────────▼──────────┐                               │
│          │   routing.py        │                               │
│          │  is_sql_submission? │                               │
│          │  is_hint_request?   │                               │
│          └──┬──────┬──────┬───┘                               │
│             │      │      │                                     │
│    SQL      │  Hint│  General                                  │
│    submit   │      │  query                                    │
│             │      │      │                                     │
│    ┌────────▼──┐   │  ┌───▼────────────────────────────────┐  │
│    │evaluator  │   │  │           agent.py                  │  │
│    │.py        │   │  │  LangGraph ReAct (gpt-4o-mini)      │  │
│    │           │   │  │  MemorySaver (per thread_id)        │  │
│    │evaluate_  │   │  │                                     │  │
│    │student_   │   │  │  Tools:                             │  │
│    │sql()      │   │  │  ├── search_dbms_knowledge ──► Chroma│  │
│    │           │   │  │  ├── explain_sql           ──► LLM  │  │
│    │analyze_   │   │  │  ├── generate_quiz         ──► LLM  │  │
│    │query_     │   │  │  ├── create_workbook       ──► LLM  │  │
│    │plan()     │   │  │  ├── compare_sql_approaches──► LLM  │  │
│    │           │   │  │  ├── diagnose_sql_error    ──► LLM  │  │
│    │track_     │   │  │  ├── generate_schema_diagram──► LLM │  │
│    │learning_  │   │  │  └── generate_flashcards  ──► LLM  │  │
│    │progress() │   │  └────────────────────────────────────┘  │
│    └─────┬─────┘   │                                           │
│          │         └── serve hint from st.session_state        │
│          ▼                                                      │
│    PostgreSQL (psycopg2)                                        │
│    Chroma (local disk)                                          │
│    OpenAI API (HTTP)                                            │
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
├── messages          — chat history (HumanMessage | AIMessage list)
├── thread_id         — LangGraph MemorySaver key ("dbms-session-1")
├── active_workbook   — full workbook dict (schema, seed, steps with expected_sql + hints)
├── current_step      — 0-based index into workbook["steps"]
├── hint_level        — hints revealed for current step (0–3)
├── attempts          — SQL submissions for current step
├── step_results      — [{correct, attempts, hints_used}, ...] per completed step
└── pending_input     — starter prompt clicked, consumed on next rerun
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
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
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

`invoke_agent()` extracts the last `AIMessage` with no `tool_calls` from the result:

```python
return next(
    msg.content for msg in reversed(result["messages"])
    if isinstance(msg, AIMessage) and not msg.tool_calls
)
```

This skips intermediate tool-call messages and returns only the final human-readable response.

---

## RAG Pipeline

```
PDF file
    │
    ▼
process_document.py
    │
    ├── is_scanned_pdf()?
    │     ├── yes → OCR each page with Tesseract
    │     └── no  → extract text with PyMuPDF
    │
    ├── extract embedded images → GPT-4o-mini vision → description text
    │
    ├── split text into theory / code chunks (regex CODE_PATTERN)
    │
    ├── TokenTextSplitter on theory chunks (200 tokens, 40 overlap)
    │   (code and image chunks kept intact)
    │
    └── Chroma.from_documents() → persist to data/dbms/
                │
                ▼
        chroma.sqlite3 + embedding vectors on disk

At query time:
    search_dbms_knowledge(query)
        │
        ▼
    load_retriever() [@st.cache_resource — loaded once per process]
        │
        ▼
    Chroma MMR retrieval (k=4, lambda_mult=0.7)
        │
        ▼
    4 chunks returned with page number and type metadata
```

MMR (Maximal Marginal Relevance) is used instead of standard cosine similarity to reduce redundancy. With `lambda_mult=0.7`, results are weighted 70% toward relevance and 30% toward diversity — preventing the agent from receiving 4 near-identical chunks from repeated definitions across chapters.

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
