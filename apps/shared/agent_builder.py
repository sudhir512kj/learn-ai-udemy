"""
Generic LangGraph ReAct agent builder — shared by all subject agents.
Each subject passes its own system_prompt and tools list.
"""

import streamlit as st
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver


@st.cache_resource
def build_agent(system_prompt: str, tools: tuple, model: str = "gpt-4o-mini"):
    """
    Build and cache a LangGraph ReAct agent.

    Args:
        system_prompt: Subject-specific instructions for the agent.
        tools:         Tuple of LangChain tool objects (tuple so it's hashable for cache).
        model:         OpenAI model name.

    Returns:
        A compiled LangGraph agent with MemorySaver checkpointing.
    """
    llm = ChatOpenAI(model=model, temperature=0.2)
    memory = MemorySaver()
    return create_react_agent(model=llm, tools=list(tools), checkpointer=memory, prompt=system_prompt)


def invoke_agent(
    user_message: str,
    thread_id: str,
    system_prompt: str,
    tools: tuple,
    pending_approval_prefix: str = "",
) -> tuple[str, str | None]:
    """
    Invoke the agent and return (response_text, pending_sql_or_None).

    Snapshots message count before invocation so only new ToolMessages are
    scanned for the pending-approval sentinel — prevents stale re-detection.

    Args:
        user_message:            The user's input.
        thread_id:               LangGraph MemorySaver thread identifier.
        system_prompt:           Passed through to build_agent (cache key).
        tools:                   Passed through to build_agent (cache key).
        pending_approval_prefix: Sentinel prefix to detect human-approval requests.
                                 Pass "" if the agent has no approval flow.
    """
    agent = build_agent(system_prompt, tools)
    config = {"configurable": {"thread_id": thread_id}}

    before = agent.get_state(config)
    before_count = len(before.values.get("messages", [])) if before.values else 0

    result = agent.invoke({"messages": [HumanMessage(content=user_message)]}, config=config)
    new_messages = result["messages"][before_count:]

    pending = None
    if pending_approval_prefix:
        for msg in new_messages:
            if isinstance(msg, ToolMessage) and msg.content.startswith(pending_approval_prefix):
                pending = msg.content[len(pending_approval_prefix):].split("\n")[0].strip()
                break

    response = next(
        msg.content for msg in reversed(result["messages"])
        if isinstance(msg, AIMessage) and not msg.tool_calls
    )
    return response, pending


def notify_agent_approval(result_message: str, thread_id: str, system_prompt: str, tools: tuple) -> None:
    """
    Inject an approval/rejection outcome into the agent's memory without triggering a new LLM call.

    Args:
        result_message: Human-readable outcome to inject (e.g. "User approved. Rows affected: 1").
        thread_id:      LangGraph MemorySaver thread identifier.
        system_prompt:  Passed through to build_agent (cache key).
        tools:          Passed through to build_agent (cache key).
    """
    agent = build_agent(system_prompt, tools)
    config = {"configurable": {"thread_id": thread_id}}
    agent.update_state(config, {"messages": [HumanMessage(content=result_message)]})
