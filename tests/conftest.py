"""
conftest.py — stubs streamlit at sys.modules level so dbms_agent can be
imported without a running Streamlit server. Runs once for the whole session.
"""

import sys
from unittest.mock import MagicMock

import pytest


class _SessionState(dict):
    """Dict that also supports attribute-style access (mirrors Streamlit SessionState)."""
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(key)

    def __setattr__(self, key, value):
        self[key] = value

    def __delattr__(self, key):
        try:
            del self[key]
        except KeyError:
            raise AttributeError(key)


_st_stub = MagicMock()
_st_stub.session_state = _SessionState()
_st_stub.cache_resource = lambda fn: fn   # @st.cache_resource becomes a no-op decorator

sys.modules.setdefault("streamlit", _st_stub)


@pytest.fixture(autouse=True)
def reset_session_state():
    """Reset session_state and module-level workbook store before every test."""
    import streamlit as st
    st.session_state = _SessionState()
    yield
    st.session_state = _SessionState()
