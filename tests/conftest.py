"""
conftest.py — stubs streamlit at sys.modules level so all agents can be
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

# Stub heavy optional dependencies so imports never fail in CI
for _mod in (
    "langchain_aws", "boto3", "botocore", "paramiko", "modal",
    "langchain_community", "langchain_community.retrievers",
    "llama_index", "llama_index.core", "llama_index.core.node_parser",
    "llama_index.core.postprocessor", "llama_index.core.schema",
    "llama_index.postprocessor",
    "llama_index.postprocessor.flag_embedding_reranker",
    "llama_index.retrievers", "llama_index.retrievers.bm25",
    "sentence_transformers", "flagembedding",
):
    sys.modules.setdefault(_mod, MagicMock())


@pytest.fixture(autouse=True)
def reset_session_state():
    """Reset session_state before every test."""
    import streamlit as st
    st.session_state = _SessionState()
    yield
    st.session_state = _SessionState()
