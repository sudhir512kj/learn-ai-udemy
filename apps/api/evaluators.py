"""
API-compatible evaluator wrappers.
Patches st.session_state with a thread-scoped proxy before calling the
existing evaluator functions, then restores it — zero duplication.
"""

import streamlit as st
from apps.api import session_store
from apps.dbms_assistant.evaluator import (
    evaluate_student_sql as _eval_sql,
    analyze_query_plan as _analyze_plan,
    track_learning_progress as _track_dbms,
)
from apps.networking_assistant.evaluator import (
    evaluate_networking_answer as _eval_net,
    track_learning_progress as _track_net,
)


class _SessionProxy:
    """Thin proxy that reads/writes to session_store for a given thread_id."""

    def __init__(self, thread_id: str):
        self._tid = thread_id

    def get(self, key, default=None):
        return session_store.get(self._tid, key, default)

    def __getitem__(self, key):
        val = session_store.get(self._tid, key)
        if val is None:
            raise KeyError(key)
        return val

    def __setitem__(self, key, value):
        session_store.set(self._tid, key, value)

    def __contains__(self, key):
        return session_store.get(self._tid, key) is not None

    def __getattr__(self, key):
        if key.startswith("_"):
            raise AttributeError(key)
        return session_store.get(self._tid, key)

    def __setattr__(self, key, value):
        if key.startswith("_"):
            object.__setattr__(self, key, value)
        else:
            session_store.set(self._tid, key, value)

    def __delitem__(self, key):
        session_store.delete(self._tid, key)

    def pop(self, key, *args):
        val = session_store.get(self._tid, key)
        session_store.delete(self._tid, key)
        if val is None and args:
            return args[0]
        return val


def _with_session(thread_id: str, fn, *args, **kwargs):
    original = st.session_state
    st.session_state = _SessionProxy(thread_id)
    try:
        return fn(*args, **kwargs)
    finally:
        st.session_state = original


def evaluate_student_sql(thread_id: str, student_sql: str) -> dict:
    return _with_session(thread_id, _eval_sql, student_sql)


def analyze_query_plan(thread_id: str, student_sql: str) -> dict:
    return _with_session(thread_id, _analyze_plan, student_sql)


def track_dbms_progress(thread_id: str) -> dict:
    return _with_session(thread_id, _track_dbms)


def evaluate_networking_answer(thread_id: str, student_answer: str) -> dict:
    return _with_session(thread_id, _eval_net, student_answer)


def track_networking_progress(thread_id: str) -> dict:
    return _with_session(thread_id, _track_net)
