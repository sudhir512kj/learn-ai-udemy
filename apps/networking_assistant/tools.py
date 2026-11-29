"""
Networking-specific agent tools.
Subject-agnostic tools (quiz, flashcards) live in apps/shared/study_tools.py.
"""

import json
import ipaddress
import re
import streamlit as st
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage

from apps.networking_assistant.config import VECTOR_STORE_DIR
from apps.shared.rag_tools import make_search_tool
from apps.shared.sandbox import sandboxed
import apps.shared.llm as _llm

search_networking_knowledge = make_search_tool(
    name="search_networking_knowledge",
    description="Search the networking course material to find relevant information about a concept or topic.",
    vector_store_dir=VECTOR_STORE_DIR,
)


@tool
@sandboxed
def simulate_subnet_calculation(cidr: str) -> str:
    """
    Calculate and display all subnet details for a given CIDR notation address.
    Input must be a valid CIDR string like '192.168.1.0/24' or '10.0.0.0/8'.
    Returns network address, broadcast, usable host range, number of hosts,
    subnet mask, wildcard mask, and binary representation of the mask.
    Also handles subnet splitting: if given a prefix like '192.168.1.0/24 split into /26',
    it will show all resulting subnets.
    """
    cidr = cidr.strip()

    # Check for split request: "10.0.0.0/16 split into /20"
    split_match = re.search(r"split\s+into\s+/(\d+)", cidr, re.IGNORECASE)
    base_cidr = re.split(r"\s+split", cidr, flags=re.IGNORECASE)[0].strip()

    try:
        network = ipaddress.IPv4Network(base_cidr, strict=False)
    except ValueError as e:
        return f"Invalid CIDR notation: {e}. Example: '192.168.1.0/24'"

    mask = network.prefixlen
    num_hosts = network.num_addresses - 2 if mask < 31 else network.num_addresses
    subnet_mask = str(network.netmask)
    wildcard = str(network.hostmask)
    binary_mask = ".".join(f"{int(o):08b}" for o in subnet_mask.split("."))

    lines = [
        f"**Subnet Details for {network}**",
        "",
        f"Network Address  : {network.network_address}",
        f"Broadcast Address: {network.broadcast_address}",
        f"Subnet Mask      : {subnet_mask}",
        f"Wildcard Mask    : {wildcard}",
        f"Prefix Length    : /{mask}",
        f"Binary Mask      : {binary_mask}",
        f"Total Addresses  : {network.num_addresses}",
        f"Usable Hosts     : {num_hosts}",
    ]

    if mask < 31:
        first = network.network_address + 1
        last = network.broadcast_address - 1
        lines.append(f"Usable Range     : {first} — {last}")

    if split_match:
        new_prefix = int(split_match.group(1))
        if new_prefix <= mask:
            lines.append(f"\nCannot split /{mask} into /{new_prefix} — new prefix must be larger.")
        else:
            subnets = list(network.subnets(new_prefix=new_prefix))
            lines.append(f"\n**Split into /{new_prefix} — {len(subnets)} subnets:**")
            for i, sn in enumerate(subnets[:16]):  # cap display at 16
                h = sn.num_addresses - 2 if new_prefix < 31 else sn.num_addresses
                lines.append(
                    f"  Subnet {i+1}: {sn}  "
                    f"(hosts: {sn.network_address+1} — {sn.broadcast_address-1}, {h} usable)"
                )
            if len(subnets) > 16:
                lines.append(f"  ... and {len(subnets) - 16} more subnets")

    return "\n".join(lines)


@tool
def create_networking_workbook(topic: str) -> str:
    """
    Create a multi-step networking workbook for a student on a given topic.
    Returns the topic and a list of steps with problems only — expected answers and hints
    are stored in session state and never exposed to the agent.
    Input should be a topic like 'subnetting', 'OSI model', 'TCP handshake',
    'routing protocols', 'DNS resolution', etc.
    """
    llm = _llm.get_llm(temperature=0.3)
    prompt = f"""Create a multi-step networking workbook for a student learning: "{topic}".

Respond ONLY with a valid JSON object with this exact structure:
{{
  "topic": "{topic}",
  "steps": [
    {{
      "step": 1,
      "type": "analysis",
      "problem": "<clear problem statement — describe a scenario, packet trace, or concept to analyze>",
      "expected_answer": "<correct detailed answer>",
      "key_points": ["<key point 1>", "<key point 2>", "<key point 3>"],
      "hints": [
        "<vague directional hint>",
        "<more specific hint pointing to the right concept>",
        "<near-answer hint with the key term or approach>",
      ]
    }},
    {{
      "step": 2,
      "type": "calculation",
      "problem": "<subnetting, addressing, or metric calculation problem>",
      "expected_answer": "<correct answer with working>",
      "key_points": ["<key point 1>", "<key point 2>", "<key point 3>"],
      "hints": ["...", "...", "..."]
    }},
    {{
      "step": 3,
      "type": "design",
      "problem": "<network design or troubleshooting scenario>",
      "expected_answer": "<correct design or diagnosis with reasoning>",
      "key_points": ["<key point 1>", "<key point 2>", "<key point 3>"],
      "hints": ["...", "...", "..."]
    }}
  ]
}}

Rules:
- Steps must be progressively harder
- type must be one of: "analysis", "calculation", "design", "troubleshooting"
- Each step must have exactly 3 hints going from vague to near-answer
- Each step must have exactly 3 key_points the evaluator will check for
- Problems must be concrete and specific, not vague
- expected_answer must be thorough enough to evaluate a student's free-text response against"""

    response = llm.invoke([HumanMessage(content=prompt)])
    raw = response.content.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\n?", "", raw)
        raw = re.sub(r"\n?```$", "", raw.strip())

    try:
        workbook = json.loads(raw)
    except json.JSONDecodeError as e:
        return f"Failed to generate workbook: {e}"

    # Store full workbook in session state — hints and expected_answer never go to the agent
    st.session_state.net_active_workbook = workbook
    st.session_state.net_current_step = 0
    st.session_state.net_hint_level = 0
    st.session_state.net_attempts = 0
    st.session_state.net_step_results = []

    visible_steps = [
        {"step": s["step"], "type": s["type"], "problem": s["problem"]}
        for s in workbook["steps"]
    ]
    return json.dumps({
        "topic": workbook.get("topic", topic),
        "total_steps": len(workbook["steps"]),
        "steps": visible_steps,
    })
