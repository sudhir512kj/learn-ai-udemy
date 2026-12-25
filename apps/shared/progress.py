"""
Student progress engine — XP, badges, and mastery tracking.
All data persisted to Postgres `student_progress` table.
Designed to be called from evaluate endpoints after every step result.
"""

import json
import psycopg2
from datetime import datetime


def _get_pg():
    from apps.dbms_assistant.config import PG_CONFIG
    return psycopg2.connect(**PG_CONFIG)


# ── Table bootstrap ───────────────────────────────────────────────────────────

def ensure_progress_table() -> None:
    """Create student_progress table if it doesn't exist (idempotent)."""
    conn = _get_pg()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS student_progress (
            thread_id       TEXT PRIMARY KEY,
            subject         TEXT NOT NULL DEFAULT 'general',
            xp              INTEGER NOT NULL DEFAULT 0,
            level           INTEGER NOT NULL DEFAULT 1,
            badges          JSONB NOT NULL DEFAULT '[]',
            topic_scores    JSONB NOT NULL DEFAULT '{}',
            workbooks_done  INTEGER NOT NULL DEFAULT 0,
            steps_correct   INTEGER NOT NULL DEFAULT 0,
            steps_total     INTEGER NOT NULL DEFAULT 0,
            updated_at      TIMESTAMP DEFAULT NOW()
        )
    """)
    cur.execute(
        "CREATE INDEX IF NOT EXISTS sp_subject_idx ON student_progress (subject)"
    )
    conn.close()


# ── XP rules ──────────────────────────────────────────────────────────────────

XP_EVENTS = {
    "step_correct":          10,
    "step_incorrect":         2,   # participation XP
    "step_no_hints":         15,   # bonus: solved without hints
    "workbook_complete":     50,
    "workbook_perfect":      30,   # bonus: all steps correct
    "quiz_attempted":         5,
    "debate_completed":      20,
    "roleplay_completed":    25,
}

LEVEL_THRESHOLDS = [0, 50, 150, 300, 500, 750, 1050, 1400, 1800, 2250, 2750]


def _xp_to_level(xp: int) -> int:
    for lvl, threshold in enumerate(reversed(LEVEL_THRESHOLDS)):
        if xp >= threshold:
            return len(LEVEL_THRESHOLDS) - lvl
    return 1


# ── Badge rules ───────────────────────────────────────────────────────────────

BADGE_RULES = [
    {
        "id": "first_step",
        "name": "First Step",
        "icon": "🎯",
        "description": "Complete your first workbook step",
        "condition": lambda s: s["steps_total"] >= 1,
    },
    {
        "id": "workbook_finisher",
        "name": "Workbook Finisher",
        "icon": "📚",
        "description": "Complete your first workbook",
        "condition": lambda s: s["workbooks_done"] >= 1,
    },
    {
        "id": "perfect_run",
        "name": "Perfect Run",
        "icon": "⭐",
        "description": "Complete a workbook with all steps correct",
        "condition": lambda s: s.get("had_perfect_workbook", False),
    },
    {
        "id": "hint_free",
        "name": "Hint-Free Hero",
        "icon": "🧠",
        "description": "Solve 5 steps without using any hints",
        "condition": lambda s: s.get("hint_free_steps", 0) >= 5,
    },
    {
        "id": "sql_apprentice",
        "name": "SQL Apprentice",
        "icon": "🗄️",
        "description": "Complete 3 DBMS workbooks",
        "condition": lambda s: s["subject"] == "dbms" and s["workbooks_done"] >= 3,
    },
    {
        "id": "subnet_architect",
        "name": "Subnet Architect",
        "icon": "🌐",
        "description": "Complete 3 networking workbooks",
        "condition": lambda s: s["subject"] == "networking" and s["workbooks_done"] >= 3,
    },
    {
        "id": "concurrency_master",
        "name": "Concurrency Control Master",
        "icon": "🔒",
        "description": "Score ≥80 on a transactions/concurrency workbook",
        "condition": lambda s: s.get("topic_scores", {}).get("transactions", 0) >= 80,
    },
    {
        "id": "debate_champion",
        "name": "Debate Champion",
        "icon": "⚔️",
        "description": "Complete 3 debate sessions",
        "condition": lambda s: s.get("debates_completed", 0) >= 3,
    },
    {
        "id": "architect",
        "name": "System Architect",
        "icon": "🏗️",
        "description": "Complete 2 roleplay design challenges",
        "condition": lambda s: s.get("roleplays_completed", 0) >= 2,
    },
    {
        "id": "level_5",
        "name": "Level 5 Scholar",
        "icon": "🎓",
        "description": "Reach Level 5",
        "condition": lambda s: _xp_to_level(s["xp"]) >= 5,
    },
]


def _check_new_badges(stats: dict, existing_badge_ids: list[str]) -> list[dict]:
    """Return badges newly earned that aren't already in existing_badge_ids."""
    new = []
    for rule in BADGE_RULES:
        if rule["id"] not in existing_badge_ids:
            try:
                if rule["condition"](stats):
                    new.append({
                        "id": rule["id"],
                        "name": rule["name"],
                        "icon": rule["icon"],
                        "description": rule["description"],
                        "earned_at": datetime.utcnow().isoformat(),
                    })
            except Exception:
                pass
    return new


# ── Public API ────────────────────────────────────────────────────────────────

def get_progress(thread_id: str) -> dict:
    """Fetch current progress for a thread_id. Returns defaults if not found."""
    try:
        ensure_progress_table()
        conn = _get_pg()
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute(
            "SELECT xp, level, badges, topic_scores, workbooks_done, "
            "steps_correct, steps_total, subject FROM student_progress WHERE thread_id = %s",
            (thread_id,),
        )
        row = cur.fetchone()
        conn.close()
        if not row:
            return {
                "xp": 0, "level": 1, "badges": [],
                "topic_scores": {}, "workbooks_done": 0,
                "steps_correct": 0, "steps_total": 0, "subject": "general",
            }
        return {
            "xp": row[0], "level": row[1], "badges": row[2],
            "topic_scores": row[3], "workbooks_done": row[4],
            "steps_correct": row[5], "steps_total": row[6], "subject": row[7],
        }
    except Exception:
        return {
            "xp": 0, "level": 1, "badges": [],
            "topic_scores": {}, "workbooks_done": 0,
            "steps_correct": 0, "steps_total": 0, "subject": "general",
        }


def award_xp(
    thread_id: str,
    subject: str,
    event: str,
    metadata: dict | None = None,
) -> dict:
    """
    Award XP for an event, check for new badges, persist to DB.
    Returns {xp_gained, total_xp, level, new_level, new_badges}.
    """
    metadata = metadata or {}
    try:
        ensure_progress_table()
        conn = _get_pg()
        conn.autocommit = True
        cur = conn.cursor()

        # Upsert row
        cur.execute("""
            INSERT INTO student_progress (thread_id, subject)
            VALUES (%s, %s)
            ON CONFLICT (thread_id) DO NOTHING
        """, (thread_id, subject))

        # Fetch current state
        cur.execute(
            "SELECT xp, level, badges, topic_scores, workbooks_done, "
            "steps_correct, steps_total FROM student_progress WHERE thread_id = %s",
            (thread_id,),
        )
        row = cur.fetchone()
        xp, level, badges, topic_scores, workbooks_done, steps_correct, steps_total = row

        # Calculate XP gain
        xp_gain = XP_EVENTS.get(event, 0)
        if event == "step_correct" and metadata.get("hints_used", 0) == 0:
            xp_gain += XP_EVENTS["step_no_hints"]

        new_xp = xp + xp_gain
        new_level = _xp_to_level(new_xp)

        # Update counters
        if event == "step_correct":
            steps_correct += 1
            steps_total += 1
        elif event == "step_incorrect":
            steps_total += 1
        elif event == "workbook_complete":
            workbooks_done += 1

        # Update topic score
        topic = metadata.get("topic", "").lower()
        if topic and event == "workbook_complete":
            avg = metadata.get("avg_score", 0)
            best = max(topic_scores.get(topic, 0), avg)
            topic_scores[topic] = best

        # Build stats dict for badge evaluation
        stats = {
            "xp": new_xp,
            "subject": subject,
            "workbooks_done": workbooks_done,
            "steps_correct": steps_correct,
            "steps_total": steps_total,
            "topic_scores": topic_scores,
            "had_perfect_workbook": metadata.get("all_correct", False),
            "hint_free_steps": metadata.get("hint_free_steps", 0),
            "debates_completed": metadata.get("debates_completed", 0),
            "roleplays_completed": metadata.get("roleplays_completed", 0),
        }

        existing_ids = [b["id"] for b in badges]
        new_badges = _check_new_badges(stats, existing_ids)
        all_badges = badges + new_badges

        # Persist
        cur.execute("""
            UPDATE student_progress SET
                xp = %s, level = %s, badges = %s, topic_scores = %s,
                workbooks_done = %s, steps_correct = %s, steps_total = %s,
                updated_at = NOW()
            WHERE thread_id = %s
        """, (
            new_xp, new_level, json.dumps(all_badges), json.dumps(topic_scores),
            workbooks_done, steps_correct, steps_total, thread_id,
        ))
        conn.close()

        return {
            "xp_gained": xp_gain,
            "total_xp": new_xp,
            "level": new_level,
            "leveled_up": new_level > level,
            "new_badges": new_badges,
        }
    except Exception as e:
        return {"xp_gained": 0, "total_xp": 0, "level": 1, "leveled_up": False,
                "new_badges": [], "error": str(e)}
