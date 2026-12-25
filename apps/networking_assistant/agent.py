"""
Networking agent — thin wrapper over apps.shared.agent_builder.
"""

from apps.networking_assistant.config import SYSTEM_PROMPT
from apps.networking_assistant.tools import (
    search_networking_knowledge,
    simulate_subnet_calculation,
    create_networking_workbook,
)
from apps.shared.study_tools import generate_quiz, generate_flashcards, save_note
from apps.shared.analogy_tool import map_to_real_world
from apps.shared.agent_builder import (
    invoke_agent as _invoke_agent,
)

_TOOLS = (
    search_networking_knowledge,
    simulate_subnet_calculation,
    create_networking_workbook,
    generate_quiz,
    generate_flashcards,
    save_note,
    map_to_real_world,
)


def invoke_agent(user_message: str, thread_id: str) -> tuple[str, None]:
    response, _ = _invoke_agent(
        user_message=user_message,
        thread_id=thread_id,
        system_prompt=SYSTEM_PROMPT,
        tools=_TOOLS,
    )
    return response
