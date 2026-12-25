"""
Real-world engineering analogy mapper.
Maps dense academic concepts to industry practices students recognise.
Curated map covers ~30 DBMS + networking concepts.
Falls back to LLM generation for unmapped concepts.
"""

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
import apps.shared.llm as _llm
from apps.shared.sandbox import sandboxed

# ── Curated analogy map ───────────────────────────────────────────────────────

_ANALOGIES: dict[str, dict] = {
    # DBMS concepts
    "acid": {
        "industry": "Payment gateways (Stripe, PayPal)",
        "analogy": (
            "When Stripe processes a payment:\n"
            "- **Atomicity**: the charge + ledger entry happen together or not at all — "
            "you never get charged without a receipt\n"
            "- **Consistency**: your balance never goes negative mid-transaction\n"
            "- **Isolation**: two simultaneous payments don't see each other's partial state\n"
            "- **Durability**: once 'Payment confirmed' appears, it survives a server crash"
        ),
        "companies": ["Stripe", "PayPal", "Square"],
    },
    "normalization": {
        "industry": "E-commerce product catalogs (Amazon, Shopify)",
        "analogy": (
            "Amazon stores product info once in a `products` table, not duplicated in every order row. "
            "If a product name changes, they update one row — not millions of order records. "
            "That's 3NF: no redundancy, no update anomalies. "
            "Denormalization is used in their analytics warehouse where read speed beats write consistency."
        ),
        "companies": ["Amazon", "Shopify"],
    },
    "indexing": {
        "industry": "Search engines (Google, Elasticsearch)",
        "analogy": (
            "Google's inverted index maps every word on the web to the pages containing it — "
            "exactly like a B-tree index maps column values to row locations. "
            "Without it, every search would be a full table scan of the entire internet."
        ),
        "companies": ["Google", "Elasticsearch"],
    },
    "transactions": {
        "industry": "Banking core systems (JPMorgan, Revolut)",
        "analogy": (
            "When you transfer £100 from savings to current at Revolut:\n"
            "1. BEGIN TRANSACTION\n"
            "2. Debit savings by £100\n"
            "3. Credit current by £100\n"
            "4. COMMIT\n"
            "If step 3 fails, step 2 is rolled back. "
            "Without transactions, you'd lose £100 into thin air."
        ),
        "companies": ["Revolut", "JPMorgan", "Monzo"],
    },
    "concurrency": {
        "industry": "Ticket booking systems (Ticketmaster, Ryanair)",
        "analogy": (
            "When 10,000 people try to book the last seat on a flight simultaneously, "
            "Ryanair uses row-level locking (SELECT FOR UPDATE) to ensure only one booking succeeds. "
            "Without isolation, two people could both see 'seat available' and both get charged — "
            "a classic lost update problem."
        ),
        "companies": ["Ticketmaster", "Ryanair", "Booking.com"],
    },
    "replication": {
        "industry": "Social media (Instagram, Twitter/X)",
        "analogy": (
            "Instagram replicates your post to data centers in the US, EU, and Asia. "
            "Your follower in Tokyo reads from the nearest replica — not the primary in California. "
            "This is read replica scaling: one primary handles writes, many replicas handle reads."
        ),
        "companies": ["Instagram", "Twitter/X", "Facebook"],
    },
    "sharding": {
        "industry": "WhatsApp message storage",
        "analogy": (
            "WhatsApp shards messages by user_id hash — your messages live on shard 3, "
            "your friend's on shard 7. No single server holds all 100 billion daily messages. "
            "The trade-off: cross-shard JOINs become expensive distributed queries."
        ),
        "companies": ["WhatsApp", "Discord", "Slack"],
    },
    "query_optimization": {
        "industry": "Ride-sharing (Uber, Lyft)",
        "analogy": (
            "Uber's dispatch system runs thousands of 'find nearest driver' queries per second. "
            "Without a spatial index (PostGIS), each query would scan all active drivers globally. "
            "The query planner chooses between index scan vs sequential scan based on selectivity — "
            "same decision your Postgres EXPLAIN ANALYZE shows."
        ),
        "companies": ["Uber", "Lyft"],
    },
    "views": {
        "industry": "Financial reporting (Bloomberg, Salesforce)",
        "analogy": (
            "Bloomberg creates views over raw market data tables — analysts query the view "
            "without knowing the underlying 40-table join. "
            "Materialized views pre-compute the result (like a cached dashboard) "
            "while regular views recompute on every query."
        ),
        "companies": ["Bloomberg", "Salesforce"],
    },
    "stored_procedures": {
        "industry": "Healthcare systems (Epic, NHS)",
        "analogy": (
            "NHS patient record systems use stored procedures for prescription workflows — "
            "the business logic (check drug interactions, update inventory, log audit trail) "
            "runs atomically inside the DB, not scattered across application servers. "
            "This prevents partial updates when an app server crashes mid-workflow."
        ),
        "companies": ["Epic Systems", "NHS Digital"],
    },
    # Networking concepts
    "osi_model": {
        "industry": "Web browsers making HTTPS requests",
        "analogy": (
            "When Chrome loads google.com:\n"
            "- Layer 7 (Application): HTTP/HTTPS request\n"
            "- Layer 6 (Presentation): TLS encryption\n"
            "- Layer 4 (Transport): TCP connection, port 443\n"
            "- Layer 3 (Network): IP routing across the internet\n"
            "- Layer 2 (Data Link): Ethernet frames on your local network\n"
            "- Layer 1 (Physical): electrical signals on your WiFi\n"
            "Each layer only talks to the layer above/below it — clean separation of concerns."
        ),
        "companies": ["Google Chrome", "Cloudflare"],
    },
    "tcp_ip": {
        "industry": "Video streaming (Netflix, YouTube)",
        "analogy": (
            "Netflix uses TCP for metadata (account info, search) where reliability matters, "
            "and QUIC (UDP-based) for video streaming where speed beats perfect delivery. "
            "A dropped video packet is better re-requested than waited for — "
            "TCP's retransmission would cause buffering."
        ),
        "companies": ["Netflix", "YouTube"],
    },
    "dns": {
        "industry": "CDN routing (Cloudflare, Akamai)",
        "analogy": (
            "When you visit cloudflare.com, DNS doesn't just return one IP — "
            "it returns the IP of the nearest Cloudflare edge server (anycast routing). "
            "Cloudflare's DNS resolver (1.1.1.1) handles 1 trillion queries/day "
            "using the same hierarchical resolution your textbook describes."
        ),
        "companies": ["Cloudflare", "Akamai"],
    },
    "load_balancing": {
        "industry": "API gateways (AWS ALB, Nginx)",
        "analogy": (
            "AWS Application Load Balancer distributes requests across EC2 instances "
            "using round-robin or least-connections algorithms. "
            "Health checks remove unhealthy instances automatically — "
            "the same concept as your textbook's server farm load distribution."
        ),
        "companies": ["AWS", "Nginx", "HAProxy"],
    },
    "subnetting": {
        "industry": "Cloud VPC design (AWS, GCP)",
        "analogy": (
            "AWS VPCs use subnetting exactly as your textbook describes: "
            "a /16 VPC (65,536 IPs) split into /24 subnets (256 IPs each) per availability zone. "
            "Public subnets (with internet gateway) vs private subnets (NAT gateway only) "
            "is the same public/private network segmentation concept."
        ),
        "companies": ["AWS", "GCP", "Azure"],
    },
    "eventual_consistency": {
        "industry": "Social media feeds (Twitter/X, Instagram)",
        "analogy": (
            "When you post a tweet, not all data centers see it instantly. "
            "Your follower in Tokyo might see it 200ms after your follower in New York. "
            "The system 'eventually' converges — acceptable because seeing a tweet 200ms late is fine. "
            "Losing a bank transaction is not. That's why payments use strong consistency."
        ),
        "companies": ["Twitter/X", "Instagram", "DynamoDB"],
    },
    "cap_theorem": {
        "industry": "Distributed databases (Cassandra vs PostgreSQL)",
        "analogy": (
            "During a network partition:\n"
            "- Cassandra (AP): stays available, accepts writes, may return stale reads\n"
            "- PostgreSQL with synchronous replication (CP): refuses writes until partition heals\n"
            "Amazon chose AP for DynamoDB (shopping carts must work even during outages). "
            "Banks choose CP (you cannot accept a payment if you can't confirm the balance)."
        ),
        "companies": ["Amazon DynamoDB", "Cassandra", "PostgreSQL"],
    },
    "tls": {
        "industry": "Online banking (HTTPS everywhere)",
        "analogy": (
            "When you log into your bank:\n"
            "1. TLS handshake: browser verifies bank's certificate (signed by a CA you trust)\n"
            "2. Key exchange: asymmetric crypto establishes a shared symmetric key\n"
            "3. All subsequent data encrypted with that symmetric key (fast AES)\n"
            "The certificate chain is why your browser shows a padlock — "
            "it traced the signature back to a root CA it trusts."
        ),
        "companies": ["Every bank", "Let's Encrypt", "DigiCert"],
    },
    "routing_protocols": {
        "industry": "Internet backbone (BGP between ISPs)",
        "analogy": (
            "BGP (Border Gateway Protocol) is how AT&T tells Comcast 'I can reach these IP ranges'. "
            "The 2010 Pakistan Telecom BGP hijack accidentally announced YouTube's IP ranges, "
            "routing global YouTube traffic through Pakistan — a real-world routing protocol failure "
            "that took YouTube offline for 2 hours."
        ),
        "companies": ["AT&T", "Comcast", "Cloudflare"],
    },
}

# Keyword aliases for fuzzy matching
_ALIASES = {
    "acid properties": "acid",
    "atomicity": "acid",
    "isolation levels": "concurrency",
    "transaction isolation": "concurrency",
    "database normalization": "normalization",
    "1nf 2nf 3nf": "normalization",
    "b-tree index": "indexing",
    "database index": "indexing",
    "read replica": "replication",
    "master slave": "replication",
    "horizontal scaling": "sharding",
    "query plan": "query_optimization",
    "explain analyze": "query_optimization",
    "materialized view": "views",
    "osi": "osi_model",
    "seven layers": "osi_model",
    "tcp": "tcp_ip",
    "udp": "tcp_ip",
    "domain name": "dns",
    "name resolution": "dns",
    "subnet": "subnetting",
    "cidr": "subnetting",
    "consistency availability partition": "cap_theorem",
    "https": "tls",
    "ssl": "tls",
    "certificate": "tls",
    "bgp": "routing_protocols",
    "ospf": "routing_protocols",
}


def _lookup(concept: str) -> dict | None:
    key = concept.lower().strip()
    if key in _ANALOGIES:
        return _ANALOGIES[key]
    # Try alias map
    for alias, canonical in _ALIASES.items():
        if alias in key or key in alias:
            return _ANALOGIES.get(canonical)
    # Partial match on canonical keys
    for canonical in _ANALOGIES:
        if canonical in key or key in canonical:
            return _ANALOGIES[canonical]
    return None


@tool
@sandboxed
def map_to_real_world(concept: str) -> str:
    """
    Map a technical concept to a real-world industry example to make it concrete.
    Use this when explaining abstract concepts like ACID, normalization, TCP/IP,
    subnetting, CAP theorem, TLS, etc.
    Input: the concept name (e.g. 'ACID properties', 'subnetting', 'CAP theorem').
    """
    entry = _lookup(concept)
    if entry:
        companies = ", ".join(entry["companies"])
        return (
            f"**Real-world example: {entry['industry']}**\n\n"
            f"{entry['analogy']}\n\n"
            f"*Used by: {companies}*"
        )

    # LLM fallback for unmapped concepts
    llm = _llm.get_llm(temperature=0.3)
    prompt = (
        f"Explain the technical concept '{concept}' using a concrete real-world industry example.\n\n"
        "Format your response as:\n"
        "**Real-world example: [Company/Industry]**\n\n"
        "[2-3 paragraph analogy connecting the textbook concept to how a real company uses it]\n\n"
        "*Used by: [Company1, Company2, Company3]*\n\n"
        "Be specific — name actual companies, products, or incidents. "
        "Bridge the gap between academic theory and engineering practice."
    )
    return llm.invoke([HumanMessage(content=prompt)]).content
