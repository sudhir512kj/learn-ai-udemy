"""
RAG tool factory — creates a subject-specific search tool from any Chroma vector store.
Each subject calls make_search_tool() with its own name, description, and vector store path.
"""

import streamlit as st
from langchain_openai import OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma
from langchain_core.tools import tool


@st.cache_resource
def _load_retriever(vector_store_dir: str):
    """Load and cache a Chroma MMR retriever for the given vector store directory."""
    embedding = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma(persist_directory=vector_store_dir, embedding_function=embedding)
    return vectorstore.as_retriever(search_type="mmr", search_kwargs={"k": 4, "lambda_mult": 0.7})


def make_search_tool(name: str, description: str, vector_store_dir: str):
    """
    Return a LangChain @tool that searches the given Chroma vector store.

    Args:
        name:             Tool name the agent sees (e.g. "search_dbms_knowledge").
        description:      One-line docstring the agent uses to decide when to call it.
        vector_store_dir: Path to the persisted Chroma directory for this subject.
    """

    @tool(name, description=description)
    def search_knowledge(query: str) -> str:
        retriever = _load_retriever(vector_store_dir)
        docs = retriever.invoke(query)
        if not docs:
            return "No relevant content found in the course material."
        results = []
        for doc in docs:
            meta = doc.metadata
            source_info = f"[Page {meta.get('page', '?')} | Type: {meta.get('type', 'unknown')}]"
            results.append(f"{source_info}\n{doc.page_content}")
        return "\n\n---\n\n".join(results)

    return search_knowledge
