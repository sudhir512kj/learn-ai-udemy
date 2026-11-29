"""
Networking-specific agent tools.
Subject-agnostic tools (quiz, flashcards) live in apps/shared/study_tools.py.
"""

from apps.networking_assistant.config import VECTOR_STORE_DIR
from apps.shared.rag_tools import make_search_tool

search_networking_knowledge = make_search_tool(
    name="search_networking_knowledge",
    description="Search the networking course material to find relevant information about a concept or topic.",
    vector_store_dir=VECTOR_STORE_DIR,
)
