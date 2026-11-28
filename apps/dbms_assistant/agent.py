import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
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


def invoke_agent(user_message: str, thread_id: str) -> str:
    agent = build_agent()
    config = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
    return next(
        msg.content for msg in reversed(result["messages"])
        if isinstance(msg, AIMessage) and not msg.tool_calls
    )
