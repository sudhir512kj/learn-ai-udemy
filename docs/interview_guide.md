# Interview Guide — DBMS Learning Assistant

> How to explain this project confidently in 10 minutes, and how to handle every follow-up question an interviewer is likely to ask.

---

## The 10-Minute Walkthrough

Structure your explanation in 4 blocks. Keep each block tight — the interviewer will interrupt with questions, and that's fine.

---

### Block 1 — What it is and why (1 min)

> "I built an AI-powered learning assistant for Database Management Systems. Students can ask conceptual questions, get SQL explained, take quizzes, and work through multi-step SQL exercises — all from a chat interface. The interesting part is that it runs student SQL against a real PostgreSQL database and gives them instant, accurate feedback on whether their answer is correct."

**Why this framing works:** You lead with the user problem, not the tech stack. Interviewers want to know you built something with a purpose.

---

### Block 2 — Architecture overview (3 min)

> "The core is a LangGraph ReAct agent backed by GPT-4o-mini. The agent has 10 tools — some do RAG retrieval over a Chroma vector store built from the course PDF, some call the LLM directly for things like quiz generation or SQL explanation, and two interact with PostgreSQL.
>
> The UI is Streamlit. Every user message goes through a routing layer first — if it looks like a SQL submission and there's an active workbook, it bypasses the agent entirely and goes straight to the SQL evaluation engine. If it's a hint request, it serves the hint from session state. Everything else goes to the agent.
>
> The RAG pipeline uses PyMuPDF to extract text from the PDF, splits it into theory and code chunks, embeds with text-embedding-3-small, and stores in Chroma. At query time I use MMR retrieval instead of plain cosine similarity to avoid returning near-duplicate chunks from repeated definitions across chapters."

Draw this on a whiteboard if you can:

```
User message → routing.py → SQL? → evaluate_student_sql() → PostgreSQL
                          → Hint? → session_state
                          → else → LangGraph ReAct agent → tools
```

---

### Block 3 — The hard problems you solved (4 min)

This is where you differentiate yourself. Pick 3 specific technical problems.

**Problem 1 — The ToolMessage mismatch**

> "LangGraph's MemorySaver persists the full message history per thread. Streamlit reruns the entire script on every interaction. If a tool writes to session state, the next rerun replays the stored tool call but finds no matching ToolMessage in the new thread — it throws a ValueError. My fix was to keep all functions that touch session state or PostgreSQL as plain Python functions called directly from the UI layer, never registered as agent tools."

**Problem 2 — The approval banner sentinel**

> "For mutating SQL — INSERT, UPDATE, DELETE — I wanted a human-in-the-loop approval step. The obvious approach is to write to session state from inside the tool, but LangGraph runs tools in a background thread with no Streamlit ScriptRunContext, so those writes are silently dropped. My fix was to return a sentinel string — PENDING_APPROVAL: followed by the SQL — from the tool. The main thread detects it, sets session state safely, and renders the approval banner."

**Problem 3 — Stale sentinel re-detection**

> "After fixing the approval flow, I hit a second bug: on the next user message, the agent was re-detecting the old PENDING_APPROVAL ToolMessage from the previous turn and showing the banner again. The fix was to snapshot the message count before invoking the agent and scan only the new messages — messages[before_count:] — not the full thread history."

---

### Block 4 — Architecture decisions and scale (2 min)

> "I also built it to scale to multiple subjects — networking, OS, DSA, etc. The shared layer has a generic agent builder, a RAG tool factory that takes a vector store path and returns a configured search tool, and subject-agnostic study tools like quiz and flashcard generation. Adding a new subject is just a config file and a UI file — no shared code changes.
>
> The test suite has 61 tests, zero API cost — all OpenAI, Chroma, and PostgreSQL calls are mocked. Coverage is at 80%. CI runs flake8, pytest, bandit for security scanning, and pip-audit for dependency vulnerabilities on every push."

---

## Follow-up Questions and How to Answer Them

---

### On LangGraph and the Agent

**"Why LangGraph over plain LangChain or a custom loop?"**

LangGraph gives you built-in MemorySaver checkpointing, a clean ReAct loop with tool call handling, and `update_state()` for injecting messages without triggering the LLM. Building that from scratch would mean managing message history, tool dispatch, and state persistence manually. The main tradeoff is that LangGraph's message replay behavior creates the ToolMessage mismatch problem — but that's solvable and the benefits outweigh it.

**"What is the ReAct pattern?"**

Reasoning + Acting. The LLM sees the conversation history and decides: either answer directly, or call a tool. If it calls a tool, the result is added to the history as a ToolMessage, and the LLM decides again. This loops until the LLM produces a final answer with no tool calls. LangGraph implements this as a graph with two nodes — the LLM node and the tool execution node — with edges that route based on whether the LLM output contains tool calls.

**"How does MemorySaver work?"**

It's an in-memory checkpointer keyed by `thread_id`. Every time you call `agent.invoke()`, it loads the stored message history for that thread, appends the new messages, and saves the updated state back. This gives the agent conversation memory across multiple turns without any external database. The downside is it's lost on process restart.

**"Why `update_state` instead of `invoke` for approval notification?"**

`agent.invoke()` triggers a full ReAct loop — the LLM sees the approval result and decides what to do next, which means it might call `execute_postgres` again. `agent.update_state()` writes directly to the MemorySaver checkpoint without invoking the LLM at all. It's the right tool when you want to inject a message into memory without asking the agent to act on it.

---

### On RAG

**"Why Chroma over Pinecone or pgvector?"**

For a local development setup, Chroma is the right call — it persists to disk, requires no external service, and has a clean LangChain integration. For production with multiple users, pgvector would make more sense because it co-locates with the existing PostgreSQL instance and removes a dependency. Pinecone would be the choice if you needed managed vector search at scale with low-latency reads.

**"What is MMR and why use it over cosine similarity?"**

Maximal Marginal Relevance balances relevance with diversity. With `lambda_mult=0.7`, each result is scored as 70% similarity to the query and 30% dissimilarity to already-selected results. DBMS course material has many near-duplicate chunks — the same concept defined multiple times across chapters. Plain cosine similarity would return 4 nearly identical chunks. MMR returns 4 chunks that are all relevant but cover different aspects.

**"How did you handle scanned PDFs?"**

`process_document.py` checks the first few pages for extractable text. If none is found, it treats the PDF as scanned and runs Tesseract OCR on each page rendered at 300 DPI. For embedded images in non-scanned PDFs, it sends the image bytes to GPT-4o-mini's vision endpoint and stores the description as an `image`-type chunk in the vector store.

**"What's the chunk size and why?"**

200 tokens with 40-token overlap, using `cl100k_base` encoding (the same tokenizer as GPT-4). 200 tokens is roughly 2-3 paragraphs — enough context for a concept to be self-contained, small enough that retrieval stays precise. Code and image chunks are kept intact regardless of size because splitting them would break their meaning.

---

### On the SQL Evaluation Engine

**"How do you prevent students from corrupting the database?"**

Every query runs inside a transaction with `autocommit = False`. The `finally` block always calls `conn.rollback()` — even if the query raises an exception. No schema or data ever persists. The workbook schema and seed data are re-created fresh for every evaluation call.

**"How do you evaluate DML queries?"**

You can't compare result sets for INSERT/UPDATE/DELETE because they don't return rows. Instead, I capture the full table state before and after running the expected SQL, then do the same for the student's SQL from the same starting point. If `student_after == expected_after` for all tables, the answer is correct. This requires two full setup cycles — schema + seed — because the expected and student states must be captured independently.

**"What if the student's SELECT returns the right data but in a different order?"**

I compare `sorted(student_rows) == sorted(expected_rows)`. Order doesn't matter unless the problem explicitly requires ORDER BY, in which case the expected SQL would include it and the comparison would naturally enforce it.

**"What about SQL injection in the student's input?"**

The evaluation engine runs in a rolled-back transaction, so even a DROP TABLE or DELETE FROM would be rolled back. The `query_postgres` tool also has a regex guard that redirects any mutating SQL to `execute_postgres` for approval. For the workbook evaluator, the student is the only user and the transaction rollback is the safety net.

---

### On the Architecture and Design

**"Why is the routing layer in the UI instead of inside the agent?"**

Two reasons. First, `evaluate_student_sql` needs to read `expected_sql` from session state — if it were an agent tool, the expected solution would end up in the LangGraph message history and the LLM could see it. Second, the ToolMessage mismatch problem: any function that writes to session state or PostgreSQL can't be a tool without causing replay errors on the next Streamlit rerun.

**"Why does `create_workbook` write to session state inside a tool if that causes problems?"**

It's the one exception, and it works because of timing. The tool call completes and the ToolMessage is stored in MemorySaver before Streamlit reruns. On the next rerun, the session state write has already happened and the workbook is available. The mismatch problem only occurs when a tool call is replayed without a corresponding ToolMessage — which doesn't happen here because the workbook creation is a one-shot call, not a repeated action.

**"How does multi-session work?"**

Each session has its own `thread_id` (a UUID-based string), its own `messages` list for UI rendering, and its own workbook state. Everything is stored in `st.session_state.sessions` as a dict keyed by session name. Switching sessions calls `_save_session()` to persist the current state back into the dict, then `_load_session()` to restore the new session's state into the top-level keys. It's in-memory only — lost on page refresh.

**"How would you make sessions persistent across refreshes?"**

Store sessions in PostgreSQL. On login, load the user's sessions from a `sessions` table. Use `thread_id = f"{user_id}:{session_id}"` to namespace LangGraph memory per user. For auth, Streamlit's built-in OAuth support (Google/GitHub) gives you a stable user identity without building a login system. The LangGraph MemorySaver would need to be replaced with a PostgreSQL-backed checkpointer.

**"How would you scale this to multiple concurrent users?"**

The current `@st.cache_resource` on `build_agent()` shares one agent instance across all sessions. That works for a single user but breaks for multiple because MemorySaver is not thread-safe across different `thread_id`s in the same instance. The fix is to either remove the cache and create a new agent per session, or use a PostgreSQL-backed checkpointer which is inherently multi-user safe. The Chroma retriever cache is fine to share — it's read-only.

---

### On Testing

**"How do you test without hitting the OpenAI API?"**

Every LLM call goes through `ChatOpenAI`, which is patched with `unittest.mock.patch` in tests. The mock returns a `MagicMock` with a `.content` attribute set to whatever the test needs. Same for Chroma — `load_retriever` is patched to return a mock retriever. PostgreSQL is patched at the `psycopg2.connect` level with a fake connection whose cursor returns controlled rows.

**"How do you test Streamlit without a running server?"**

`tests/conftest.py` stubs the entire `streamlit` module at `sys.modules` level before any test imports run. The stub replaces `st.session_state` with a plain dict subclass that supports attribute-style access, and replaces `@st.cache_resource` with a no-op decorator. No Streamlit server is needed.

**"Why 80% coverage and not 100%?"**

The uncovered lines are in `evaluator.py` (the `analyze_query_plan` and `track_learning_progress` functions) and the Chroma/LangGraph initialization paths that only run when a real server is present. Testing those would require either integration tests with a live database and OpenAI key, or significantly more complex mocking that adds maintenance cost without catching real bugs. 80% covers all the logic that can actually fail in production.

---

### On the Shared Architecture

**"How would you add a new subject like Computer Networking?"**

Three files: a `config.py` with `VECTOR_STORE_DIR` pointing to the networking vector store and a subject-specific `SYSTEM_PROMPT`, an `agent.py` that imports the shared `invoke_agent` and passes the networking tools tuple, and a `ui.py` for the Streamlit interface. Run `pipeline/process_document.py` on the networking PDF to build the vector store. No shared code changes, no DBMS code changes.

**"Why a tuple for the tools parameter in `build_agent`?"**

`@st.cache_resource` hashes its arguments to determine cache hits. Lists are not hashable in Python, tuples are. If you pass a list, Streamlit raises a `TypeError: unhashable type: 'list'`. The tuple is the cache key — same system prompt + same tools tuple = same cached agent instance.

**"What's the difference between `shared/study_tools.py` and `dbms_assistant/tools.py`?"**

`study_tools.py` contains tools with zero subject coupling — `generate_quiz` and `generate_flashcards` take a plain topic string and work for any subject. `dbms_assistant/tools.py` contains SQL-specific tools that only make sense for DBMS — `explain_sql`, `create_workbook`, `query_postgres`, `execute_postgres`. The split means a networking agent can use quiz and flashcard generation without pulling in any SQL dependencies.

---

## One-Line Answers for Rapid-Fire Questions

| Question | Answer |
|---|---|
| What LLM? | GPT-4o-mini via OpenAI API |
| Why GPT-4o-mini not GPT-4o? | Cost — it's a learning tool, not a production service. 4o-mini is fast and cheap enough for all the use cases here |
| Vector store? | Chroma, persisted to local disk |
| Embedding model? | text-embedding-3-small |
| Agent framework? | LangGraph ReAct with MemorySaver |
| Database? | PostgreSQL via psycopg2 |
| UI framework? | Streamlit |
| Test framework? | pytest with unittest.mock |
| CI/CD? | GitHub Actions — lint, security scan, dependency audit, tests on Python 3.11 and 3.12 |
| Lines of production code? | ~700 across 8 files (excluding UI and pipeline) |
| Test count? | 61 tests, zero API cost |
| Coverage? | 80% |
| How long to build? | Iteratively — core agent in a few days, evaluation engine and edge cases over several more sessions |
