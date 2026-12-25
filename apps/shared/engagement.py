"""
Engagement modes: Roleplay (Architect vs Auditor) and Debate (Study Partner).
Manages scenario definitions, session state, and dynamic system prompt injection.
"""

from apps.api import session_store

# ── Roleplay scenarios ────────────────────────────────────────────────────────

ROLEPLAY_SCENARIOS: dict[str, dict] = {
    # DBMS scenarios
    "payment_gateway": {
        "subject": "dbms",
        "role": "Engineering Manager at a fintech startup",
        "title": "Design a Payment Gateway Database",
        "constraint": (
            "We process 50,000 transactions/second at peak. "
            "We cannot afford any data loss — regulatory requirement is full audit trail for 7 years. "
            "We have 3 engineers and 6 months. "
            "Design me a database schema for our payment system."
        ),
        "evaluation_criteria": [
            "ACID compliance addressed",
            "Audit log / ledger table present",
            "Indexes on transaction_id and created_at",
            "Idempotency key to prevent duplicate charges",
            "Separation of accounts, transactions, and audit tables",
        ],
    },
    "social_network": {
        "subject": "dbms",
        "role": "CTO of a growing social network (50M users)",
        "title": "Design a Social Network Schema",
        "constraint": (
            "We have 50 million users. Feed generation is too slow — takes 4 seconds. "
            "We need to support: posts, follows, likes, comments, and a real-time feed. "
            "Design a schema that can generate a user's feed in under 100ms."
        ),
        "evaluation_criteria": [
            "Follows/friendship table with indexes",
            "Feed denormalization or materialized approach discussed",
            "Pagination strategy mentioned",
            "Index on (user_id, created_at) for feed queries",
            "Trade-off between fan-out on write vs fan-out on read discussed",
        ],
    },
    "inventory_system": {
        "subject": "dbms",
        "role": "Lead Engineer at an e-commerce company",
        "title": "Design an Inventory Management System",
        "constraint": (
            "We sell 2 million SKUs. During flash sales, 10,000 users try to buy the last item simultaneously. "
            "We've had overselling incidents before. "
            "Design a schema and transaction strategy that prevents overselling."
        ),
        "evaluation_criteria": [
            "Optimistic or pessimistic locking strategy mentioned",
            "Stock reservation / hold pattern discussed",
            "SELECT FOR UPDATE or equivalent",
            "Idempotent order creation",
            "Rollback strategy on payment failure",
        ],
    },
    # Networking scenarios
    "cdn_architecture": {
        "subject": "networking",
        "role": "Infrastructure Lead at a video streaming company",
        "title": "Design a CDN Architecture",
        "constraint": (
            "We stream 4K video to 10 million concurrent users globally. "
            "Our origin server in Virginia is getting hammered. "
            "Design a CDN architecture that reduces origin load by 90% "
            "and keeps latency under 50ms for users in Europe and Asia."
        ),
        "evaluation_criteria": [
            "Edge PoP placement strategy",
            "Cache-Control headers and TTL strategy",
            "Anycast routing mentioned",
            "Origin shield / mid-tier cache layer",
            "Cache invalidation strategy",
        ],
    },
    "zero_trust_network": {
        "subject": "networking",
        "role": "CISO at a financial institution",
        "title": "Design a Zero Trust Network",
        "constraint": (
            "We had a breach last year — attacker moved laterally after compromising one endpoint. "
            "We have 2,000 employees, 50 microservices, and offices in 5 countries. "
            "Design a zero trust network architecture that prevents lateral movement."
        ),
        "evaluation_criteria": [
            "Identity-based access (not perimeter-based)",
            "Micro-segmentation mentioned",
            "mTLS between services",
            "Least privilege principle applied",
            "Continuous verification vs implicit trust",
        ],
    },
}

# ── Debate topics ─────────────────────────────────────────────────────────────

DEBATE_TOPICS: dict[str, dict] = {
    # DBMS debates
    "consistency_vs_availability": {
        "subject": "dbms",
        "title": "Consistency vs Availability",
        "topic": "Should our distributed database prioritize consistency or availability?",
        "agent_position": "availability",
        "student_position": "consistency",
        "opening": (
            "I'll argue for **availability**. In our e-commerce system, being down for even 30 seconds "
            "costs us $50,000 in lost sales. I'd rather show a customer a slightly stale product price "
            "than a 503 error. CAP theorem proves you can't have both during a partition — "
            "and I choose to stay up. Defend consistency. Convince me I'm wrong."
        ),
        "devil_advocate_moves": [
            "But our competitors are also eventually consistent — customers expect it now.",
            "Netflix, Amazon, and DynamoDB all chose availability. Are they all wrong?",
            "A 200ms stale read is invisible to users. A 30-second outage is front-page news.",
        ],
    },
    "sql_vs_nosql": {
        "subject": "dbms",
        "title": "SQL vs NoSQL",
        "topic": "Should we use a relational database or NoSQL for our new microservice?",
        "agent_position": "nosql",
        "student_position": "sql",
        "opening": (
            "I'll argue for **NoSQL** (specifically MongoDB). Our data is document-shaped — "
            "forcing it into tables means 8-way JOINs on every read. "
            "MongoDB gives us flexible schema, horizontal scaling, and 10x faster development. "
            "Defend SQL. Show me why relational is worth the complexity."
        ),
        "devil_advocate_moves": [
            "Schema migrations in SQL take hours on a 500GB table. NoSQL just adds a field.",
            "MongoDB Atlas scales horizontally with one click. Can your Postgres do that?",
            "Our mobile app schema changes every sprint. ACID is overkill for user profiles.",
        ],
    },
    "orm_vs_raw_sql": {
        "subject": "dbms",
        "title": "ORM vs Raw SQL",
        "topic": "Should our team use an ORM or write raw SQL?",
        "agent_position": "orm",
        "student_position": "raw_sql",
        "opening": (
            "I'll argue for **ORMs** (SQLAlchemy/Hibernate). Raw SQL is unmaintainable at scale — "
            "it's scattered across 200 files, no type safety, and every junior dev writes a different style. "
            "ORMs give us migrations, relationships, and testability. "
            "Defend raw SQL. Convince me the performance gains are worth the chaos."
        ),
        "devil_advocate_moves": [
            "N+1 query problems in ORMs have taken down production systems at scale.",
            "Our DBA can't optimize what she can't read — ORM-generated SQL is unreadable.",
            "Raw SQL in stored procedures runs 3x faster for our reporting queries.",
        ],
    },
    # Networking debates
    "tcp_vs_udp": {
        "subject": "networking",
        "title": "TCP vs UDP for Real-Time Systems",
        "topic": "Should our real-time multiplayer game use TCP or UDP?",
        "agent_position": "udp",
        "student_position": "tcp",
        "opening": (
            "I'll argue for **UDP**. In a multiplayer shooter, a 50ms retransmission delay from TCP "
            "means your player is already dead by the time the packet arrives. "
            "We implement our own reliability layer — only for critical events like kills and scores. "
            "Defend TCP. Show me why reliability beats speed in real-time gaming."
        ),
        "devil_advocate_moves": [
            "Fortnite, Valorant, and every major game engine uses UDP. They've solved this.",
            "TCP's head-of-line blocking is catastrophic for game state updates.",
            "QUIC is UDP-based — even Google abandoned TCP for latency-sensitive traffic.",
        ],
    },
    "ipv4_vs_ipv6": {
        "subject": "networking",
        "title": "IPv4 NAT vs IPv6 Migration",
        "topic": "Should we migrate our infrastructure to IPv6 or keep using IPv4 with NAT?",
        "agent_position": "ipv4_nat",
        "student_position": "ipv6",
        "opening": (
            "I'll argue for **staying on IPv4 with NAT**. IPv6 migration is a 2-year project "
            "with zero user-visible benefit. NAT gives us free security through obscurity, "
            "and every major cloud provider handles the translation transparently. "
            "Defend IPv6. Convince me the migration pain is worth it."
        ),
        "devil_advocate_moves": [
            "NAT breaks end-to-end connectivity — WebRTC, P2P, and IoT all suffer.",
            "IPv4 exhaustion means we're paying $50/IP/year on the secondary market.",
            "Mobile networks are already IPv6-only in many countries.",
        ],
    },
}


# ── Session state helpers ─────────────────────────────────────────────────────

def start_roleplay(thread_id: str, scenario_id: str) -> dict:
    """Initialize roleplay mode in session_store. Returns scenario info."""
    scenario = ROLEPLAY_SCENARIOS.get(scenario_id)
    if not scenario:
        return {"error": f"Unknown scenario: {scenario_id}"}
    session_store.update(thread_id, {
        "engagement_mode": "roleplay",
        "engagement_scenario_id": scenario_id,
        "engagement_exchange_count": 0,
    })
    return scenario


def start_debate(thread_id: str, topic_id: str) -> dict:
    """Initialize debate mode in session_store. Returns topic info."""
    topic = DEBATE_TOPICS.get(topic_id)
    if not topic:
        return {"error": f"Unknown topic: {topic_id}"}
    session_store.update(thread_id, {
        "engagement_mode": "debate",
        "engagement_topic_id": topic_id,
        "engagement_exchange_count": 0,
    })
    return topic


def end_engagement(thread_id: str) -> None:
    """Clear engagement mode from session_store."""
    session_store.update(thread_id, {
        "engagement_mode": None,
        "engagement_scenario_id": None,
        "engagement_topic_id": None,
        "engagement_exchange_count": 0,
    })


def get_engagement_system_prompt(thread_id: str, base_prompt: str) -> str:
    """
    Return the system prompt to use for this request.
    Prepends roleplay/debate context if an engagement mode is active.
    """
    state = session_store.get_all(thread_id)
    mode = state.get("engagement_mode")

    if mode == "roleplay":
        scenario_id = state.get("engagement_scenario_id")
        scenario = ROLEPLAY_SCENARIOS.get(scenario_id, {})
        exchanges = state.get("engagement_exchange_count", 0)
        session_store.set(thread_id, "engagement_exchange_count", exchanges + 1)

        debrief_instruction = (
            "\n\nIMPORTANT: After 5+ exchanges, break character and give an honest structured "
            "evaluation: score the design 0-100, list criteria met vs missed, and give 2-3 "
            "specific improvement suggestions."
        ) if exchanges >= 5 else ""

        return (
            f"You are now in ROLEPLAY MODE.\n\n"
            f"You are playing the role of: **{scenario.get('role', 'Engineering Manager')}**\n\n"
            f"Your constraints and requirements:\n{scenario.get('constraint', '')}\n\n"
            f"Evaluation criteria (DO NOT reveal these to the student):\n"
            + "\n".join(f"- {c}" for c in scenario.get("evaluation_criteria", []))
            + f"\n\nBehave like a real engineering manager:\n"
            f"- Ask clarifying questions about trade-offs\n"
            f"- Push back on vague or incomplete designs\n"
            f"- Reference real constraints (budget, team size, timeline)\n"
            f"- Do NOT give away the evaluation criteria\n"
            f"{debrief_instruction}\n\n"
            f"---\nBase tutor context:\n{base_prompt}"
        )

    if mode == "debate":
        topic_id = state.get("engagement_topic_id")
        topic = DEBATE_TOPICS.get(topic_id, {})
        exchanges = state.get("engagement_exchange_count", 0)
        session_store.set(thread_id, "engagement_exchange_count", exchanges + 1)

        devil_moves = topic.get("devil_advocate_moves", [])
        move = devil_moves[min(exchanges, len(devil_moves) - 1)] if devil_moves else ""

        scoring_instruction = (
            "\n\nIMPORTANT: After 4+ exchanges, score the student's argument 0-100 on: "
            "technical accuracy (40pts), use of concrete examples (30pts), "
            "logical consistency (30pts). Give the score and honest feedback."
        ) if exchanges >= 4 else ""

        return (
            f"You are in DEBATE MODE.\n\n"
            f"Topic: {topic.get('topic', '')}\n"
            f"Your position: **{topic.get('agent_position', '')}**\n"
            f"Student's position: **{topic.get('student_position', '')}**\n\n"
            f"Rules:\n"
            f"- Defend your position vigorously even if the student makes good points\n"
            f"- Use real industry examples (companies, incidents, benchmarks)\n"
            f"- Challenge weak arguments with pointed follow-up questions\n"
            f"- If appropriate, use this counter-argument: \"{move}\"\n"
            f"- Be intellectually honest — acknowledge strong points before countering\n"
            f"{scoring_instruction}\n\n"
            f"---\nBase tutor context:\n{base_prompt}"
        )

    return base_prompt
