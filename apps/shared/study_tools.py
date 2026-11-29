"""
Subject-agnostic study tools — usable by any agent.
Each tool accepts a plain topic string and has no dependency on any subject module.
"""

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from apps.shared.sandbox import sandboxed
import apps.shared.llm as _llm


@tool
@sandboxed
def generate_quiz(topic: str) -> str:
    """
    Generate a short 3-question multiple choice quiz on any topic.
    Input should be a topic like 'normalization', 'TCP/IP', 'process scheduling', etc.
    """
    llm = _llm.get_llm(temperature=0.7)
    prompt = (
        f"Create a 3-question multiple choice quiz for a technical student on the topic: \"{topic}\".\n\n"
        "Format each question as:\n"
        "Q<n>. <question>\n"
        "A) ...\nB) ...\nC) ...\nD) ...\n"
        "Answer: <correct option>\n"
        "Explanation: <brief explanation>\n\n"
        "Make the questions progressively harder."
    )
    return llm.invoke([HumanMessage(content=prompt)]).content


@tool
@sandboxed
def generate_flashcards(topic: str) -> str:
    """
    Generate 5 flashcard pairs (term -> definition + example) for any topic.
    Input should be a topic like 'normalization', 'OSI model', 'binary trees', etc.
    """
    llm = _llm.get_llm(temperature=0.5)
    prompt = (
        f"Create 5 flashcards for a student on the topic: \"{topic}\".\n\n"
        "Format each flashcard as:\n"
        "Card <n>\n"
        "Term: <term or concept>\n"
        "Definition: <clear, concise definition - 1-2 sentences>\n"
        "Example: <short example or real-world analogy>\n\n"
        "Cover key vocabulary, patterns, and important distinctions.\n"
        "Make them progressively more nuanced."
    )
    return llm.invoke([HumanMessage(content=prompt)]).content
