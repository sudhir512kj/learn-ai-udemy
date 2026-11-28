import re
import json
import psycopg2
import streamlit as st
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage

from apps.dbms_assistant.config import VECTOR_STORE_DIR, PG_CONFIG

# SQL keywords that mutate state — require human approval via execute_postgres
_MUTATING = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|GRANT|REVOKE|VACUUM|COPY)\b",
    re.IGNORECASE,
)


@st.cache_resource
def load_retriever():
    embedding = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma(persist_directory=VECTOR_STORE_DIR, embedding_function=embedding)
    return vectorstore.as_retriever(search_type="mmr", search_kwargs={"k": 4, "lambda_mult": 0.7})


@tool
def search_dbms_knowledge(query: str) -> str:
    """Search the DBMS course material to find relevant information about a concept, topic, or question."""
    retriever = load_retriever()
    docs = retriever.invoke(query)
    if not docs:
        return "No relevant content found in the course material."
    results = []
    for doc in docs:
        meta = doc.metadata
        source_info = f"[Page {meta.get('page', '?')} | Type: {meta.get('type', 'unknown')}]"
        results.append(f"{source_info}\n{doc.page_content}")
    return "\n\n---\n\n".join(results)


@tool
def explain_sql(sql_query: str) -> str:
    """
    Explain a SQL query step-by-step. Breaks down each clause and describes what it does.
    Input should be a valid or example SQL query string.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
    prompt = (
        f"You are a SQL expert and teacher.\n"
        f"Break down the following SQL query clause by clause and explain what each part does in simple terms.\n"
        f"Also mention the expected output or behavior.\n\nSQL Query:\n{sql_query}\n\nProvide a structured explanation."
    )
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def generate_quiz(topic: str) -> str:
    """
    Generate a short 3-question multiple choice quiz on a given DBMS topic.
    Input should be a DBMS topic like 'normalization', 'indexing', 'transactions', 'SQL joins', etc.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
    prompt = f"""Create a 3-question multiple choice quiz for a technical student learning DBMS on the topic: "{topic}".

Format each question as:
Q<n>. <question>
A) ...
B) ...
C) ...
D) ...
Answer: <correct option>
Explanation: <brief explanation>

Make the questions progressively harder."""
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def compare_sql_approaches(sql_query: str) -> str:
    """
    Given a correct SQL query, generate 1-2 alternative ways to write the same query.
    Compares approaches like subquery vs JOIN vs CTE on readability and performance.
    Use this after a student solves a workbook step correctly to broaden their SQL fluency.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    prompt = f"""A student wrote this correct SQL query:

{sql_query}

Generate 1-2 alternative ways to achieve the same result (e.g., subquery vs JOIN vs CTE).
For each alternative:
1. Show the alternative SQL
2. Explain how it differs structurally
3. Note readability and performance trade-offs

Keep explanations concise and beginner-friendly."""
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def diagnose_sql_error(sql_query: str, error_message: str) -> str:
    """
    Explain a PostgreSQL error message in plain English given the student's SQL and the error.
    Describes what went wrong, why it happened, and gives a directional fix without revealing the solution.
    Input: the student's SQL query and the raw error message from PostgreSQL.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
    prompt = f"""A student wrote this SQL query:

{sql_query}

PostgreSQL returned this error:
{error_message}

Explain in plain English:
1. What the error means
2. Why it occurred in this query
3. A directional fix (do NOT write the correct SQL — guide them conceptually)

Keep it beginner-friendly."""
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def generate_schema_diagram(schema_sql: str) -> str:
    """
    Given CREATE TABLE SQL, produce a structured text-based ERD showing tables, columns,
    primary keys, foreign keys, and relationships between tables.
    Use this when a student asks to visualize or understand the workbook schema.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
    prompt = f"""Given this SQL schema:

{schema_sql}

Produce a clear text-based ERD showing:
- Each table with its columns and data types
- Primary keys (mark with PK)
- Foreign keys (mark with FK) and which table/column they reference
- Relationships between tables (one-to-many, many-to-many, etc.)

Use a clean ASCII format. Then write 2-3 sentences summarizing the relationships."""
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def generate_flashcards(topic: str) -> str:
    """
    Generate 5 flashcard pairs (term -> definition) for a DBMS topic.
    Covers key vocabulary, SQL syntax patterns, and concept distinctions.
    Input should be a DBMS topic like 'normalization', 'indexing', 'transactions', 'joins', etc.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.5)
    prompt = f"""Create 5 flashcards for a student learning DBMS on the topic: "{topic}".

Format each flashcard as:
Card <n>
Term: <term or concept>
Definition: <clear, concise definition - 1-2 sentences>
Example: <short SQL snippet or real-world analogy>

Cover key vocabulary, syntax patterns, and important distinctions (e.g., WHERE vs HAVING).
Make them progressively more nuanced."""
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
def query_postgres(sql: str) -> str:
    """
    Run a read-only SELECT or introspection query against the connected PostgreSQL database.
    Use this to:
    - List all databases: SELECT datname FROM pg_database;
    - List tables in current database: SELECT tablename FROM pg_tables WHERE schemaname = 'public';
    - Show columns of a table:
      SELECT column_name, data_type FROM information_schema.columns WHERE table_name = '<table>';
    - Show table sizes, row counts, indexes, constraints, or any other introspection query.
    - Run any SELECT query the user asks for against their real database.
    For INSERT, UPDATE, DELETE, DROP, CREATE or any mutating SQL use execute_postgres instead.
    """
    if _MUTATING.search(sql.strip()):
        return (
            "This query mutates data. Use the execute_postgres tool instead "
            "so the user can approve it first."
        )
    conn = None
    try:
        conn = psycopg2.connect(**PG_CONFIG)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(sql)
        if cur.description is None:
            return "Query executed successfully (no rows returned)."
        cols = [desc[0] for desc in cur.description]
        rows = cur.fetchall()
        if not rows:
            return "Query returned no rows."
        col_widths = [max(len(c), max((len(str(r[i])) for r in rows), default=0))
                      for i, c in enumerate(cols)]
        sep = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"
        header = "|" + "|".join(f" {c:<{col_widths[i]}} " for i, c in enumerate(cols)) + "|"
        lines = [sep, header, sep]
        for row in rows:
            lines.append(
                "|" + "|".join(f" {str(v):<{col_widths[i]}} " for i, v in enumerate(row)) + "|"
            )
        lines.append(sep)
        suffix = "s" if len(rows) != 1 else ""
        lines.append(f"({len(rows)} row{suffix})")
        return "\n".join(lines)
    except psycopg2.OperationalError as e:
        return f"Connection error: {e}"
    except Exception as e:
        return f"Query error: {e}"
    finally:
        if conn:
            conn.close()


@tool
def execute_postgres(sql: str) -> str:
    """
    Request human approval to run a mutating SQL statement (INSERT, UPDATE, DELETE,
    DROP, CREATE, ALTER, TRUNCATE, etc.) against the connected PostgreSQL database.
    The query will NOT run immediately — it is held for the user to approve or reject
    in the UI. Always use this tool for any SQL that modifies data or schema.
    """
    st.session_state.pending_sql_approval = sql
    preview = sql.strip()[:200] + ("..." if len(sql.strip()) > 200 else "")
    return (
        f"PENDING_APPROVAL: The following SQL requires your approval before it runs:\n"
        f"```sql\n{preview}\n```\n"
        f"Please approve or reject it in the chat."
    )


@tool
def create_workbook(topic: str) -> str:
    """
    Create a multi-step SQL workbook for a student on a given topic.
    Returns the shared schema and a list of steps with problems only — expected solutions and hints are hidden.
    Input should be a topic like 'SQL joins', 'aggregations', 'subqueries', 'window functions', etc.
    """
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
    prompt = f"""Create a multi-step SQL workbook for a student learning: "{topic}".

Respond ONLY with a valid JSON object with this exact structure:
{{
  "topic": "{topic}",
  "schema_sql": "<one or more CREATE TABLE statements>",
  "seed_sql": "<INSERT INTO statements with 6-8 rows of realistic data>",
  "steps": [
    {{
      "step": 1,
      "query_type": "SELECT",
      "problem": "<clear problem statement>",
      "expected_sql": "<correct SQL solution>",
      "hints": [
        "<vague structural hint>",
        "<clause-level hint>",
        "<near-solution hint>"
      ]
    }},
    {{
      "step": 2,
      "query_type": "SELECT",
      "problem": "<builds on step 1>",
      "expected_sql": "<correct SQL solution>",
      "hints": ["...", "...", "..."]
    }},
    {{
      "step": 3,
      "query_type": "DML",
      "problem": "<INSERT, UPDATE, or DELETE problem on the same schema>",
      "expected_sql": "<correct DML SQL>",
      "hints": ["...", "...", "..."]
    }}
  ]
}}

Rules:
- All steps share the same schema and seed data
- Steps must be progressively harder
- query_type must be either "SELECT" or "DML"
- DML steps use INSERT, UPDATE, or DELETE
- Each step must have exactly 3 hints going from vague to near-solution"""

    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw.strip())

    try:
        workbook = json.loads(raw)
    except json.JSONDecodeError as e:
        return f"Failed to generate workbook: {e}"

    # Store full workbook in session state — hints and expected_sql never go to the agent
    st.session_state.active_workbook = workbook
    st.session_state.current_step = 0
    st.session_state.hint_level = 0
    st.session_state.attempts = 0
    st.session_state.step_results = []

    # Return only schema + step problems (no hints, no expected_sql)
    visible_steps = [
        {"step": s["step"], "query_type": s["query_type"], "problem": s["problem"]}
        for s in workbook["steps"]
    ]
    return json.dumps({
        "topic": workbook.get("topic", topic),
        "schema_sql": workbook.get("schema_sql", ""),
        "total_steps": len(workbook["steps"]),
        "steps": visible_steps
    })
