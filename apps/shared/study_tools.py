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
    Returns a JSON string with a 'topic' key and a 'cards' list.
    """
    llm = _llm.get_llm(temperature=0.5)
    prompt = (
        f"Create 5 flashcards for a student on the topic: \"{topic}\".\n\n"
        "Return ONLY a valid JSON object, no markdown fences, no extra text:\n"
        '{"topic": "<topic>", "cards": [{"term": "...", "definition": "...", "example": "..."}]}\n\n'
        "Cover key vocabulary, patterns, and important distinctions.\n"
        "Make them progressively more nuanced. Include exactly 5 cards."
    )
    import json as _json
    import re as _re
    raw = llm.invoke([HumanMessage(content=prompt)]).content.strip()
    raw = _re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()
    # extract first JSON object if LLM added surrounding text
    match = _re.search(r"\{.*\}", raw, _re.DOTALL)
    if match:
        raw = match.group(0)
    try:
        _json.loads(raw)
        return raw
    except Exception:
        return raw
