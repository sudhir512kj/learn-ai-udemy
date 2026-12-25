"""
DBMS agent — thin wrapper over apps.shared.agent_builder.
Wires the DBMS system prompt and tool set into the generic builder.
"""

from apps.dbms_assistant.config import SYSTEM_PROMPT
from apps.dbms_assistant.tools import (
    search_dbms_knowledge,
    explain_sql,
    create_workbook,
    compare_sql_approaches,
    diagnose_sql_error,
    generate_schema_diagram,
    query_postgres,
    execute_postgres,
    PENDING_APPROVAL_PREFIX,
)
from apps.shared.study_tools import generate_quiz, generate_flashcards, save_note
from apps.shared.analogy_tool import map_to_real_world
from apps.shared.agent_builder import (
    invoke_agent as _invoke_agent,
    notify_agent_approval as _notify_agent_approval,
)

# Tuple so build_agent's @st.cache_resource can hash it
_TOOLS = (
    search_dbms_knowledge,
    explain_sql,
    generate_quiz,
    create_workbook,
    compare_sql_approaches,
    diagnose_sql_error,
    generate_schema_diagram,
    generate_flashcards,
    query_postgres,
    execute_postgres,
    save_note,
    map_to_real_world,
)


def invoke_agent(user_message: str, thread_id: str) -> tuple[str, str | None]:
    return _invoke_agent(
        user_message=user_message,
        thread_id=thread_id,
        system_prompt=SYSTEM_PROMPT,
        tools=_TOOLS,
        pending_approval_prefix=PENDING_APPROVAL_PREFIX,
    )


def notify_agent_approval(result_message: str, thread_id: str) -> None:
    _notify_agent_approval(
        result_message=result_message,
        thread_id=thread_id,
        system_prompt=SYSTEM_PROMPT,
        tools=_TOOLS,
    )
