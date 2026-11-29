# Monitoring and Observability Guide

> Covers: execution traces, task accuracy, cost and latency, reliability/loop detection, security boundaries, inter-agent handoffs, and hallucination detection for the multi-agent Learn AI platform.

---

## Table of Contents

1. [Observability Stack](#observability-stack)
2. [LangSmith — Traces, Cost, Latency](#langsmith)
3. [Structured Logging](#structured-logging)
4. [Task Accuracy Metrics](#task-accuracy-metrics)
5. [Loop and Reliability Detection](#loop-and-reliability-detection)
6. [Security Boundary Monitoring](#security-boundary-monitoring)
7. [Inter-Agent Handoff Tracing](#inter-agent-handoff-tracing)
8. [Hallucination Detection](#hallucination-detection)
9. [Dashboards and Alerting](#dashboards-and-alerting)
10. [CI Integration](#ci-integration)
11. [Implementation Checklist](#implementation-checklist)

---

## Observability Stack

Each concern maps to a specific tool. Do not use one tool for everything.

| Concern | Tool | Why |
|---|---|---|
| LLM traces, token cost, latency per tool call | LangSmith | Native LangGraph integration — zero instrumentation code |
| Structured application logs | Python `logging` + JSON formatter | Works in any deployment, queryable in CloudWatch/GCP Logging |
| Business metrics (accuracy, hints, attempts) | Prometheus + Grafana | Pull-based, works with Streamlit, free |
| Uptime and error rate | Sentry | One-line SDK, captures exceptions with full stack trace |
| Security audit log | PostgreSQL table | Durable, queryable, co-located with existing DB |
| Hallucination / RAG faithfulness | RAGAS (offline) | Evaluates retrieval quality without a running server |

These are additive — start with LangSmith and structured logging (zero infrastructure), add Prometheus/Grafana when you have multiple agents running.

---

## LangSmith

LangSmith is the highest-value addition for zero effort. It traces every LangGraph invocation automatically — tool calls, LLM inputs/outputs, token counts, latency, and errors — with no changes to agent code.

### Setup

```bash
pip install langsmith
```

Add to `.env`:
```env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=<your-langsmith-api-key>
LANGCHAIN_PROJECT=learn-ai-dbms        # one project per subject agent
```

That is the entire setup. LangGraph reads these env vars automatically. Every `agent.invoke()` call creates a trace in LangSmith.

### What you get immediately

- Full ReAct loop trace: each LLM call, each tool call, inputs and outputs at every step
- Token usage per trace: prompt tokens, completion tokens, total
- Latency breakdown: time in LLM vs time in tools vs total wall time
- Cost estimate: LangSmith calculates cost from token counts and model pricing
- Error traces: failed tool calls with full exception and the message state at failure

### Per-subject projects

When you add networking, OS, DSA agents, give each its own LangSmith project:

```python
# apps/networking_assistant/agent.py
import os
os.environ["LANGCHAIN_PROJECT"] = "learn-ai-networking"
```

Or set `LANGCHAIN_PROJECT` per deployment environment variable. This keeps traces separated by subject so you can compare accuracy and cost across agents.

### Tagging traces with session and user context

Add metadata to every trace so you can filter by session or user in the LangSmith UI:

```python
# apps/shared/agent_builder.py — update invoke_agent()
from langsmith import traceable

def invoke_agent(user_message, thread_id, system_prompt, tools,
                 pending_approval_prefix="", metadata=None):
    agent = build_agent(system_prompt, tools)
    config = {
        "configurable": {"thread_id": thread_id},
        "metadata": metadata or {},   # appears in LangSmith trace
    }
    ...
```

Call it from `ui.py`:
```python
response, pending = invoke_agent(
    user_message, st.session_state.thread_id,
    SYSTEM_PROMPT, _TOOLS,
    pending_approval_prefix=PENDING_APPROVAL_PREFIX,
    metadata={
        "session": st.session_state.active_session,
        "subject": "dbms",
        "step": st.session_state.get("current_step"),
    }
)
```

### Cost tracking per subject

LangSmith's Projects view shows aggregate token usage and estimated cost per project. For a tighter breakdown, use the LangSmith SDK to pull cost data programmatically:

```python
from langsmith import Client

client = Client()
runs = client.list_runs(project_name="learn-ai-dbms", run_type="chain")
total_tokens = sum(r.total_tokens for r in runs if r.total_tokens)
total_cost = sum(r.total_cost for r in runs if r.total_cost)
```

Run this as a weekly cron job and write results to a `cost_summary` table in PostgreSQL.

---

## Structured Logging

Every significant event in the application should emit a structured JSON log line. This gives you a queryable audit trail that works with CloudWatch, GCP Cloud Logging, Datadog, or plain `grep`.

### Logger setup

Create `apps/shared/logger.py`:

```python
import logging
import json
import time
from typing import Any


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if hasattr(record, "extra"):
            log.update(record.extra)
        if record.exc_info:
            log["exc"] = self.formatException(record.exc_info)
        return json.dumps(log)


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
```

### What to log and where

**In `apps/shared/agent_builder.py` — `invoke_agent()`:**
```python
from apps.shared.logger import get_logger
import time

log = get_logger("agent")

def invoke_agent(user_message, thread_id, system_prompt, tools,
                 pending_approval_prefix="", metadata=None):
    t0 = time.monotonic()
    agent = build_agent(system_prompt, tools)
    config = {"configurable": {"thread_id": thread_id}, "metadata": metadata or {}}

    before = agent.get_state(config)
    before_count = len(before.values.get("messages", [])) if before.values else 0

    try:
        result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
    except Exception as e:
        log.error("agent_invoke_failed", extra={
            "thread_id": thread_id, "error": str(e), **(metadata or {})
        })
        raise

    latency_ms = round((time.monotonic() - t0) * 1000)
    new_messages = result["messages"][before_count:]
    tool_calls = [m.tool_calls[0]["name"] for m in new_messages
                  if hasattr(m, "tool_calls") and m.tool_calls]

    log.info("agent_invoked", extra={
        "thread_id": thread_id,
        "latency_ms": latency_ms,
        "tools_called": tool_calls,
        "new_message_count": len(new_messages),
        **(metadata or {}),
    })
    ...
```

**In `apps/dbms_assistant/evaluator.py` — `evaluate_student_sql()`:**
```python
from apps.shared.logger import get_logger
log = get_logger("evaluator")

def evaluate_student_sql(student_sql):
    ...
    log.info("sql_evaluated", extra={
        "step": step_index + 1,
        "query_type": query_type,
        "status": result["status"],          # correct / incorrect / error
        "attempts": st.session_state.get("attempts", 1),
        "hints_used": st.session_state.get("hint_level", 0),
        "topic": workbook.get("topic"),
    })
    return result
```

**In `ui.py` — approval events:**
```python
from apps.shared.logger import get_logger
log = get_logger("ui")

def _approve_sql():
    log.info("sql_approved", extra={
        "sql": st.session_state.pending_sql_approval[:200],  # truncate
        "thread_id": st.session_state.thread_id,
    })
    ...

def _reject_sql():
    log.info("sql_rejected", extra={
        "thread_id": st.session_state.thread_id,
    })
    ...
```

### Log events reference

| Event | Logger | Key fields |
|---|---|---|
| `agent_invoked` | `agent` | `thread_id`, `latency_ms`, `tools_called`, `subject` |
| `agent_invoke_failed` | `agent` | `thread_id`, `error`, `subject` |
| `sql_evaluated` | `evaluator` | `step`, `query_type`, `status`, `attempts`, `hints_used`, `topic` |
| `sql_approved` | `ui` | `sql` (truncated), `thread_id` |
| `sql_rejected` | `ui` | `thread_id` |
| `workbook_completed` | `evaluator` | `topic`, `passed`, `total`, `total_attempts`, `total_hints` |
| `rag_retrieved` | `rag_tools` | `query`, `doc_count`, `subject` |
| `tool_error` | `tools` | `tool_name`, `error`, `thread_id` |


---

## Task Accuracy Metrics

Accuracy is the most important business metric for a learning assistant. Track it at two levels: per-step (did the student get it right?) and per-workbook (how many steps passed?).

### What to measure

| Metric | Definition | Where it comes from |
|---|---|---|
| Step pass rate | `correct / total_submissions` per step | `step_results` in session state |
| First-attempt pass rate | Steps solved without hints or retries | `attempts == 1 and hints_used == 0` |
| Hint dependency rate | Steps where hints were used | `hints_used > 0` |
| Average attempts per step | `total_attempts / total_steps` | `step_results` |
| Workbook completion rate | Sessions that reached the final step | `current_step >= total_steps` |
| RAG answer relevance | Did the agent use retrieved content? | LangSmith trace — check if `search_dbms_knowledge` was called |
| SQL diagnosis accuracy | Did `diagnose_sql_error` lead to a correct retry? | Next `sql_evaluated` event after a `diagnose` tool call |

### Accuracy tracking table

Add to your PostgreSQL schema:

```sql
CREATE TABLE workbook_results (
    id              SERIAL PRIMARY KEY,
    session_id      TEXT NOT NULL,
    subject         TEXT NOT NULL,
    topic           TEXT NOT NULL,
    total_steps     INT NOT NULL,
    passed_steps    INT NOT NULL,
    total_attempts  INT NOT NULL,
    total_hints     INT NOT NULL,
    completed       BOOLEAN NOT NULL,
    created_at      TIMESTAMP DEFAULT NOW()
);

CREATE TABLE step_results (
    id              SERIAL PRIMARY KEY,
    session_id      TEXT NOT NULL,
    subject         TEXT NOT NULL,
    topic           TEXT NOT NULL,
    step_number     INT NOT NULL,
    query_type      TEXT NOT NULL,   -- SELECT or DML
    correct         BOOLEAN NOT NULL,
    attempts        INT NOT NULL,
    hints_used      INT NOT NULL,
    created_at      TIMESTAMP DEFAULT NOW()
);
```

Write to these tables from `track_learning_progress()` in `evaluator.py` after workbook completion. This gives you a permanent accuracy record across all sessions, queryable by subject, topic, and time.

### Prometheus metrics (real-time)

Install:
```bash
pip install prometheus-client
```

Add `apps/shared/metrics.py`:

```python
from prometheus_client import Counter, Histogram, Gauge, start_http_server

# Start metrics server on port 9090 (call once at app startup)
def start_metrics_server(port: int = 9090):
    start_http_server(port)

sql_evaluations = Counter(
    "sql_evaluations_total",
    "Total SQL submissions evaluated",
    ["subject", "query_type", "status"],   # labels: status = correct/incorrect/error
)

agent_latency = Histogram(
    "agent_latency_seconds",
    "Agent invocation latency",
    ["subject"],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

tool_calls = Counter(
    "tool_calls_total",
    "Total tool invocations by the agent",
    ["subject", "tool_name"],
)

workbooks_completed = Counter(
    "workbooks_completed_total",
    "Workbooks completed by students",
    ["subject"],
)

active_sessions = Gauge(
    "active_sessions",
    "Number of active sessions in memory",
    ["subject"],
)
```

Instrument in `invoke_agent()`:
```python
from apps.shared.metrics import agent_latency, tool_calls

with agent_latency.labels(subject=metadata.get("subject", "unknown")).time():
    result = agent.invoke(...)

for tool_name in tool_calls_list:
    tool_calls.labels(
        subject=metadata.get("subject", "unknown"),
        tool_name=tool_name,
    ).inc()
```

Instrument in `evaluate_student_sql()`:
```python
from apps.shared.metrics import sql_evaluations
sql_evaluations.labels(
    subject="dbms", query_type=query_type, status=result["status"]
).inc()
```

---

## Loop and Reliability Detection

The ReAct loop can get stuck — the agent calls the same tool repeatedly, or oscillates between two tools without producing a final answer. This is the most common reliability failure in LangGraph agents.

### What a stuck loop looks like

```
LLM → call search_dbms_knowledge
LLM → call search_dbms_knowledge   ← same tool, same query
LLM → call search_dbms_knowledge   ← again
... (until max_iterations or token limit)
```

Or an oscillation:
```
LLM → call query_postgres
LLM → call execute_postgres
LLM → call query_postgres           ← back to start
LLM → call execute_postgres
...
```

### Detection in `invoke_agent()`

```python
def invoke_agent(user_message, thread_id, system_prompt, tools,
                 pending_approval_prefix="", metadata=None):
    ...
    new_messages = result["messages"][before_count:]

    # Detect repeated tool calls — same tool called 3+ times in one turn
    tool_call_names = [
        m.tool_calls[0]["name"]
        for m in new_messages
        if hasattr(m, "tool_calls") and m.tool_calls
    ]
    from collections import Counter
    tool_freq = Counter(tool_call_names)
    repeated = {t: c for t, c in tool_freq.items() if c >= 3}
    if repeated:
        log.warning("tool_loop_detected", extra={
            "thread_id": thread_id,
            "repeated_tools": repeated,
            "total_tool_calls": len(tool_call_names),
            **(metadata or {}),
        })

    # Detect excessive total tool calls in one turn
    if len(tool_call_names) > 8:
        log.warning("excessive_tool_calls", extra={
            "thread_id": thread_id,
            "tool_call_count": len(tool_call_names),
            "tools": tool_call_names,
            **(metadata or {}),
        })
    ...
```

### LangGraph recursion limit

Set a hard cap on ReAct iterations to prevent runaway loops from consuming tokens:

```python
# apps/shared/agent_builder.py — build_agent()
return create_react_agent(
    model=llm,
    tools=list(tools),
    checkpointer=memory,
    prompt=system_prompt,
)

# In invoke_agent() — pass recursion_limit in config
config = {
    "configurable": {"thread_id": thread_id},
    "recursion_limit": 12,   # max 12 ReAct iterations per turn
    "metadata": metadata or {},
}
```

If the agent hits the limit, LangGraph raises `GraphRecursionError`. Catch it:

```python
from langgraph.errors import GraphRecursionError

try:
    result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
except GraphRecursionError:
    log.error("recursion_limit_hit", extra={
        "thread_id": thread_id, **(metadata or {})
    })
    return "I got stuck trying to answer that. Please try rephrasing your question.", None
```

### Latency SLO alerting

Define latency thresholds per interaction type:

| Interaction | Expected | Warning | Critical |
|---|---|---|---|
| General DBMS question (RAG + LLM) | < 5s | > 8s | > 15s |
| SQL evaluation (Postgres only) | < 2s | > 4s | > 8s |
| Workbook creation (LLM only) | < 10s | > 15s | > 25s |
| Hint serving (session state only) | < 100ms | > 500ms | > 1s |

Log a warning when thresholds are exceeded:
```python
LATENCY_WARN_MS = {"dbms": 8000, "networking": 8000}
LATENCY_CRIT_MS = {"dbms": 15000, "networking": 15000}

subject = (metadata or {}).get("subject", "unknown")
if latency_ms > LATENCY_CRIT_MS.get(subject, 15000):
    log.error("latency_critical", extra={"latency_ms": latency_ms, **metadata})
elif latency_ms > LATENCY_WARN_MS.get(subject, 8000):
    log.warning("latency_warning", extra={"latency_ms": latency_ms, **metadata})
```

---

## Security Boundary Monitoring

The two security boundaries in this project are:
1. **Mutating SQL approval** — no INSERT/UPDATE/DELETE/DROP runs without user confirmation
2. **Expected solution isolation** — `expected_sql` and `hints` never reach the LLM context

### Audit log for SQL approval

Every approval and rejection must be durably logged. Session state is not durable — it's lost on refresh. Write to PostgreSQL:

```sql
CREATE TABLE sql_approval_audit (
    id          SERIAL PRIMARY KEY,
    thread_id   TEXT NOT NULL,
    session_id  TEXT,
    sql_text    TEXT NOT NULL,
    action      TEXT NOT NULL,      -- 'approved' or 'rejected'
    result      TEXT,               -- execution result or error
    rows_affected INT,
    created_at  TIMESTAMP DEFAULT NOW()
);
```

Write from `_approve_sql()` and `_reject_sql()` in `ui.py`:

```python
def _approve_sql():
    pending_sql = st.session_state.pending_sql_approval
    conn = None
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(pending_sql)
        affected = cur.rowcount
        result_msg = f"Executed successfully. Rows affected: {affected}"
        _write_audit_log(pending_sql, "approved", result_msg, affected)
    except Exception as e:
        result_msg = f"Execution failed: {e}"
        _write_audit_log(pending_sql, "approved", result_msg, 0)
    finally:
        if conn:
            conn.close()
    ...

def _write_audit_log(sql, action, result, rows_affected):
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO sql_approval_audit
               (thread_id, session_id, sql_text, action, result, rows_affected)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                st.session_state.get("thread_id"),
                st.session_state.get("active_session"),
                sql[:4000],   # truncate very long SQL
                action,
                result[:1000],
                rows_affected,
            )
        )
        conn.close()
    except Exception as e:
        log.error("audit_log_write_failed", extra={"error": str(e)})
```

### Detecting expected_sql leakage

The `expected_sql` must never appear in any message sent to the LLM. Add an assertion in `invoke_agent()` during development:

```python
import os

def invoke_agent(user_message, thread_id, system_prompt, tools,
                 pending_approval_prefix="", metadata=None):
    # Guard: expected_sql must never be in the user message sent to the agent
    if os.getenv("ENV", "dev") == "dev":
        workbook = __import__("streamlit").session_state.get("active_workbook")
        if workbook:
            for step in workbook.get("steps", []):
                expected = step.get("expected_sql", "")
                if expected and expected.strip() in user_message:
                    log.error("expected_sql_leaked_to_agent", extra={
                        "thread_id": thread_id,
                        "step": step.get("step"),
                    })
    ...
```

### Mutating SQL detection in `query_postgres`

The `_MUTATING` regex in `tools.py` is the first line of defense. Log every redirect:

```python
@tool
def query_postgres(sql: str) -> str:
    if _MUTATING.search(sql.strip()):
        log.warning("mutating_sql_redirected", extra={
            "sql_preview": sql[:100],
            "tool": "query_postgres",
        })
        return "This query mutates data. Use execute_postgres instead."
    ...
```

---

## Inter-Agent Handoff Tracing

When you add multiple subject agents (DBMS, Networking, OS, DSA), you need to trace which agent handled which request and whether handoffs between agents are clean.

### Thread ID namespacing

The current `thread_id` format is `dbms-{session_name}-{uuid}`. Extend it to include the subject:

```python
# apps/dbms_assistant/ui.py
def _default_session(name: str) -> dict:
    return {
        "messages": [],
        "thread_id": f"dbms-{name}-{uuid.uuid4().hex[:8]}",
        "subject": "dbms",
    }
```

This makes every LangSmith trace and log line attributable to a specific subject agent without needing extra metadata.

### Handoff log event

If you build a router that dispatches to different subject agents based on the question, log the routing decision:

```python
# apps/shared/router.py (future)
def route_to_agent(user_message: str, available_subjects: list[str]) -> str:
    """Classify the question and return the subject agent to use."""
    ...
    log.info("agent_routed", extra={
        "message_preview": user_message[:100],
        "selected_subject": subject,
        "available_subjects": available_subjects,
        "confidence": confidence,
    })
    return subject
```

### Cross-agent session continuity

If a student switches from the DBMS agent to the Networking agent mid-session, the LangGraph MemorySaver threads are separate by design (different `thread_id` prefixes). Log the switch so you can reconstruct the full student journey:

```python
# In _switch_session() or a future cross-agent switch handler
log.info("subject_switched", extra={
    "from_subject": old_subject,
    "to_subject": new_subject,
    "session": st.session_state.active_session,
})
```

---

## Hallucination Detection

Hallucinations in this project take two forms:
1. **RAG hallucination** — the agent answers a DBMS question with content not in the retrieved chunks
2. **SQL hallucination** — the agent generates SQL with column names or table names that don't exist

### RAG faithfulness with RAGAS (offline evaluation)

RAGAS measures whether the agent's answer is grounded in the retrieved context. Run it offline against a test set — not in production on every request.

```bash
pip install ragas
```

Create `tests/eval_rag_faithfulness.py`:

```python
from ragas import evaluate
from ragas.metrics import faithfulness, answer_relevancy, context_recall
from datasets import Dataset

# Build a test set of (question, ground_truth_answer, retrieved_contexts, agent_answer)
# Run this manually after adding new course material or changing the retrieval config
test_cases = [
    {
        "question": "What is the difference between 2NF and 3NF?",
        "ground_truth": "2NF removes partial dependencies...",
        "contexts": ["<retrieved chunk 1>", "<retrieved chunk 2>"],
        "answer": "<agent response>",
    },
    ...
]

dataset = Dataset.from_list(test_cases)
results = evaluate(dataset, metrics=[faithfulness, answer_relevancy, context_recall])
print(results)
# faithfulness score < 0.7 means the agent is making things up
```

Run this as a scheduled job (weekly) or as part of a pre-release evaluation gate.

### SQL hallucination detection via schema validation

After the agent generates SQL (in `create_workbook` or via `execute_postgres`), validate column and table names against the actual schema before execution:

```python
# apps/dbms_assistant/evaluator.py — add schema validation helper
import re

def validate_sql_against_schema(sql: str, schema_sql: str) -> list[str]:
    """
    Return a list of column/table names in sql that don't appear in schema_sql.
    Simple heuristic — not a full SQL parser.
    """
    schema_identifiers = set(re.findall(r'\b([a-zA-Z_][a-zA-Z0-9_]*)\b', schema_sql))
    sql_identifiers = set(re.findall(r'\b([a-zA-Z_][a-zA-Z0-9_]*)\b', sql))
    sql_keywords = {"SELECT", "FROM", "WHERE", "INSERT", "INTO", "UPDATE",
                    "SET", "DELETE", "JOIN", "ON", "AND", "OR", "NOT",
                    "NULL", "VALUES", "GROUP", "BY", "ORDER", "HAVING",
                    "LIMIT", "AS", "DISTINCT", "COUNT", "SUM", "AVG",
                    "MAX", "MIN", "CREATE", "TABLE", "PRIMARY", "KEY",
                    "FOREIGN", "REFERENCES", "INT", "TEXT", "SERIAL",
                    "BOOLEAN", "TIMESTAMP", "DEFAULT", "TRUE", "FALSE"}
    suspicious = sql_identifiers - schema_identifiers - sql_keywords
    return list(suspicious)
```

Log suspicious identifiers before evaluation:
```python
suspicious = validate_sql_against_schema(expected_sql, schema_sql)
if suspicious:
    log.warning("sql_schema_mismatch", extra={
        "suspicious_identifiers": suspicious,
        "topic": workbook.get("topic"),
        "step": step_index + 1,
    })
```

This catches the most common hallucination pattern — the LLM inventing column names like `employee_name` when the schema has `name`.

---

## Dashboards and Alerting

### Grafana dashboard panels (with Prometheus)

Once Prometheus metrics are running, create a Grafana dashboard with these panels:

**Row 1 — Health**
- Agent invocation rate (req/min) — `rate(agent_latency_seconds_count[5m])`
- P95 agent latency — `histogram_quantile(0.95, rate(agent_latency_seconds_bucket[5m]))`
- Error rate — `rate(agent_invoke_failed_total[5m])`

**Row 2 — Accuracy**
- SQL correct rate — `sql_evaluations_total{status="correct"} / sql_evaluations_total`
- First-attempt pass rate — from `step_results` PostgreSQL table (Grafana PostgreSQL datasource)
- Hint usage rate — `step_results` table

**Row 3 — Cost**
- Token usage per subject — from LangSmith SDK or `cost_summary` PG table
- Tool call distribution — `tool_calls_total` by `tool_name`
- Workbooks completed per day — `workbooks_completed_total`

**Row 4 — Security**
- SQL approvals vs rejections — `sql_approval_audit` table
- Mutating SQL redirects — `mutating_sql_redirected_total` counter
- Loop detections — `tool_loop_detected_total` counter

### Sentry for exception monitoring

```bash
pip install sentry-sdk
```

Add to `ui.py` before `st.set_page_config`:
```python
import sentry_sdk
sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN"),
    traces_sample_rate=0.1,    # 10% of transactions traced
    environment=os.getenv("ENV", "dev"),
)
```

Sentry captures every unhandled exception with full stack trace, session context, and breadcrumbs. The `except Exception as e: st.exception(e)` block in `ui.py` already surfaces errors to the user — Sentry captures them silently in the background.

### Alert rules

Set these alerts in Grafana or PagerDuty:

| Alert | Condition | Severity |
|---|---|---|
| High agent latency | P95 > 15s for 5 min | Warning |
| Agent error spike | Error rate > 5% for 2 min | Critical |
| Loop detected | `tool_loop_detected_total` increases | Warning |
| Recursion limit hit | `recursion_limit_hit_total` > 0 | Critical |
| SQL leakage detected | `expected_sql_leaked_to_agent` > 0 | Critical |
| Cost spike | Daily token cost > 2x 7-day average | Warning |

---

## CI Integration

Add an offline RAG evaluation job to CI that runs on PRs that touch `pipeline/` or `apps/shared/rag_tools.py`:

```yaml
# .github/workflows/ci.yml — add this job
  rag-eval:
    name: RAG Faithfulness Eval
    runs-on: ubuntu-latest
    if: |
      contains(github.event.head_commit.modified, 'pipeline/') ||
      contains(github.event.head_commit.modified, 'apps/shared/rag_tools.py')
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - run: pip install -r requirements.txt ragas datasets
      - name: Run RAG faithfulness eval
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: python tests/eval_rag_faithfulness.py
```

This only runs when RAG-related code changes, keeping CI fast for unrelated changes.

---

## Implementation Checklist

Work through this in order — each layer builds on the previous one.

### Phase 1 — Zero infrastructure (do this now)
- [ ] Set `LANGCHAIN_TRACING_V2=true` and `LANGCHAIN_API_KEY` in `.env`
- [ ] Set `LANGCHAIN_PROJECT` per subject agent
- [ ] Add `metadata` parameter to `invoke_agent()` and pass `subject`, `session`, `step`
- [ ] Add `recursion_limit: 12` to agent config
- [ ] Catch `GraphRecursionError` in `invoke_agent()` with user-friendly message
- [ ] Create `apps/shared/logger.py` with JSON formatter
- [ ] Add `agent_invoked`, `agent_invoke_failed` log events to `invoke_agent()`
- [ ] Add `sql_evaluated` log event to `evaluate_student_sql()`
- [ ] Add loop detection warning in `invoke_agent()`

### Phase 2 — Durability (when you add PostgreSQL-backed sessions)
- [ ] Create `sql_approval_audit` table
- [ ] Write approval/rejection events from `_approve_sql()` and `_reject_sql()`
- [ ] Create `workbook_results` and `step_results` tables
- [ ] Write to accuracy tables from `track_learning_progress()`
- [ ] Add `validate_sql_against_schema()` and log `sql_schema_mismatch` warnings

### Phase 3 — Real-time metrics (when you have 2+ subject agents)
- [ ] Add `prometheus-client` to `requirements.txt`
- [ ] Create `apps/shared/metrics.py` with counters and histograms
- [ ] Instrument `invoke_agent()`, `evaluate_student_sql()`, `track_learning_progress()`
- [ ] Start metrics server on port 9090 at app startup
- [ ] Set up Grafana with Prometheus datasource
- [ ] Build dashboard with health, accuracy, cost, security rows

### Phase 4 — Alerting and offline eval
- [ ] Add Sentry SDK, set `SENTRY_DSN` in environment
- [ ] Configure Grafana alert rules for latency, errors, loops, cost
- [ ] Build `tests/eval_rag_faithfulness.py` test set (20-30 questions)
- [ ] Add `rag-eval` job to CI triggered on pipeline/RAG changes
- [ ] Set up weekly cost summary cron job writing to `cost_summary` PG table
