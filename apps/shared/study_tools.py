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
    import json as _json
    import re as _re

    llm = _llm.get_llm(temperature=0.5)
    prompt = (
        f"Create 5 flashcards for a student on the topic: \"{topic}\".\n\n"
        "You MUST respond with ONLY a raw JSON object — no prose, no markdown, no explanation.\n"
        "Exact format required:\n"
        '{"topic": "<topic>", "cards": [{"term": "...", "definition": "...", "example": "..."}]}\n\n'
        "Cover key vocabulary, patterns, and important distinctions.\n"
        "Make them progressively more nuanced. Include exactly 5 cards."
    )
    raw = llm.invoke([HumanMessage(content=prompt)]).content.strip()

    # Strip markdown fences if present
    raw = _re.sub(r"^```(?:json)?\s*|\s*```$", "", raw).strip()

    # Try to extract JSON object if LLM added surrounding prose
    match = _re.search(r"\{[\s\S]*\}", raw)
    if match:
        candidate = match.group(0)
        try:
            _json.loads(candidate)
            return candidate
        except Exception:
            pass

    # LLM returned plain text — parse it into flashcard JSON
    cards = _parse_plain_text_flashcards(raw, topic)
    return _json.dumps({"topic": topic, "cards": cards})


def _parse_plain_text_flashcards(text: str, topic: str) -> list:
    """
    Parse plain-text flashcard output into structured card dicts.
    Handles two layouts the LLM commonly produces:
      Layout A — term and labels in same block:
        Primary Index
        Definition: ...
        Example: ...

      Layout B — term alone, then definition block:
        Primary Index

        Definition: ...
        Example: ...
    """
    import re as _re

    cards = []
    blocks = [b.strip() for b in _re.split(r"\n{2,}", text.strip()) if b.strip()]
    # Skip pure intro/outro lines
    blocks = [b for b in blocks if not _re.match(
        r"^(here are|feel free|let me know|these flashcards|below are)", b.lower()
    )]

    i = 0
    while i < len(blocks) and len(cards) < 5:
        block = blocks[i]
        lines = [line.strip() for line in block.splitlines() if line.strip()]

        term = ""
        definition = ""
        example = ""

        for line in lines:
            low = line.lower()
            if low.startswith("definition:"):
                definition = line[len("definition:"):].strip()
            elif low.startswith("example:"):
                example = line[len("example:"):].strip()
            elif low.startswith("term:"):
                term = line[len("term:"):].strip()
            elif not term and not _re.match(r"^card \d+", low):
                term = _re.sub(r"^[*_#\d.]+\s*|[*_#]+$", "", line).strip()

        # Layout B: term block has no definition — peek at next block
        if term and not definition and i + 1 < len(blocks):
            next_lines = [line.strip() for line in blocks[i + 1].splitlines() if line.strip()]
            for line in next_lines:
                low = line.lower()
                if low.startswith("definition:"):
                    definition = line[len("definition:"):].strip()
                elif low.startswith("example:"):
                    example = line[len("example:"):].strip()
            if definition:
                i += 1  # consumed next block

        if term and definition:
            cards.append({"term": term, "definition": definition, "example": example})
        i += 1

    return cards
