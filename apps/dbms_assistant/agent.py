import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from apps.dbms_assistant.config import SYSTEM_PROMPT
from apps.dbms_assistant.tools import (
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
    PENDING_APPROVAL_PREFIX,
)


@st.cache_resource
def build_agent():
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
    tools = [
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
    ]
    memory = MemorySaver()
    return create_react_agent(model=llm, tools=tools, checkpointer=memory, prompt=SYSTEM_PROMPT)


def invoke_agent(user_message: str, thread_id: str) -> tuple[str, str | None]:
    agent = build_agent()
    config = {"configurable": {"thread_id": thread_id}}

    # Snapshot message count before invocation to detect only new messages
    before = agent.get_state(config)
    before_count = len(before.values.get("messages", [])) if before.values else 0

    result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
    new_messages = result["messages"][before_count:]

    pending_sql = None
    for msg in new_messages:
        if isinstance(msg, ToolMessage) and msg.content.startswith(PENDING_APPROVAL_PREFIX):
            pending_sql = msg.content[len(PENDING_APPROVAL_PREFIX):].split("\n")[0].strip()
            break

    response = next(
        msg.content for msg in reversed(result["messages"])
        if isinstance(msg, AIMessage) and not msg.tool_calls
    )
    return response, pending_sql


def notify_agent_approval(result_message: str, thread_id: str) -> None:
    """Inject the approval/rejection outcome into the agent's memory without triggering a new LLM call."""
    agent = build_agent()
    config = {"configurable": {"thread_id": thread_id}}
    agent.update_state(config, {"messages": [HumanMessage(content=result_message)]})
