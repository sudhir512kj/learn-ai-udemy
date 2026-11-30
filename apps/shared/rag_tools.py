"""
RAG tool factory — creates a subject-specific search tool from any Chroma vector store.

Retrieval pipeline (3 improvements over baseline MMR):
  1. Hybrid search  — BM25 (keyword) + dense (embedding) results merged via reciprocal rank fusion
  2. Cross-encoder reranker — FlagEmbedding reranker rescores top-10 candidates, returns top-4
  3. Window replacement — if a chunk has a 'window' metadata key (from SentenceWindowNodeParser),
     the surrounding sentence window is returned instead of the bare sentence for richer context
"""

import streamlit as st
from langchain_openai import OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma
from langchain_core.tools import tool
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from llama_index.core import VectorStoreIndex, Document as LlamaDocument
from llama_index.core.postprocessor import SentenceTransformerRerank


_RERANKER = None


def _get_reranker() -> SentenceTransformerRerank:
    """Lazy-load the cross-encoder reranker (downloads model on first call)."""
    global _RERANKER
    if _RERANKER is None:
        _RERANKER = SentenceTransformerRerank(
            model="cross-encoder/ms-marco-MiniLM-L-2-v2",
            top_n=4,
        )
    return _RERANKER


@st.cache_resource
def _load_vectorstore(vector_store_dir: str) -> Chroma:
    embedding = OpenAIEmbeddings(model="text-embedding-3-small")
    return Chroma(persist_directory=vector_store_dir, embedding_function=embedding)


def _reciprocal_rank_fusion(
    dense_docs: list[Document],
    bm25_docs: list[Document],
    k: int = 60,
) -> list[Document]:
    """Merge two ranked lists using reciprocal rank fusion scores."""
    scores: dict[str, float] = {}
    doc_map: dict[str, Document] = {}

    for rank, doc in enumerate(dense_docs):
        key = doc.page_content
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
        doc_map[key] = doc

    for rank, doc in enumerate(bm25_docs):
        key = doc.page_content
        scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank + 1)
        doc_map[key] = doc

    ranked = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [doc_map[key] for key in ranked]


def _replace_with_window(docs: list[Document]) -> list[Document]:
    """Replace bare sentence content with its surrounding window if available."""
    result = []
    for doc in docs:
        window = doc.metadata.get("window")
        if window:
            enriched = Document(page_content=window, metadata=doc.metadata)
            result.append(enriched)
        else:
            result.append(doc)
    return result


def _rerank(query: str, docs: list[Document], top_n: int = 4) -> list[Document]:
    """Cross-encoder rerank: convert to LlamaIndex nodes, rerank, convert back."""
    if not docs:
        return docs

    reranker = _get_reranker()

    from llama_index.core.schema import NodeWithScore, TextNode, QueryBundle
    nodes_with_scores = [
        NodeWithScore(node=TextNode(text=doc.page_content, metadata=doc.metadata), score=1.0)
        for doc in docs
    ]
    query_bundle = QueryBundle(query_str=query)
    reranked = reranker.postprocess_nodes(nodes_with_scores, query_bundle=query_bundle)

    return [
        Document(page_content=n.node.get_content(), metadata=n.node.metadata)
        for n in reranked[:top_n]
    ]


@st.cache_resource
def _load_all_docs(vector_store_dir: str) -> list[Document]:
    """Load all documents from Chroma for BM25 index construction."""
    vs = _load_vectorstore(vector_store_dir)
    raw = vs.get(include=["documents", "metadatas"])
    return [
        Document(page_content=text, metadata=meta)
        for text, meta in zip(raw["documents"], raw["metadatas"])
    ]


def _hybrid_retrieve(query: str, vector_store_dir: str, candidate_k: int = 10) -> list[Document]:
    """Fetch candidates from dense + BM25 retrievers and merge via RRF."""
    vs = _load_vectorstore(vector_store_dir)
    dense_docs = vs.similarity_search(query, k=candidate_k)

    all_docs = _load_all_docs(vector_store_dir)
    bm25 = BM25Retriever.from_documents(all_docs, k=candidate_k)
    bm25_docs = bm25.invoke(query)

    return _reciprocal_rank_fusion(dense_docs, bm25_docs)


def make_search_tool(name: str, description: str, vector_store_dir: str):
    """
    Return a LangChain @tool that searches the given Chroma vector store.

    Pipeline: hybrid BM25+dense → reciprocal rank fusion → cross-encoder rerank → window replacement

    Args:
        name:             Tool name the agent sees (e.g. "search_dbms_knowledge").
        description:      One-line docstring the agent uses to decide when to call it.
        vector_store_dir: Path to the persisted Chroma directory for this subject.
    """

    @tool(name, description=description)
    def search_knowledge(query: str) -> str:
        candidates = _hybrid_retrieve(query, vector_store_dir)
        if not candidates:
            return "No relevant content found in the course material."

        reranked = _rerank(query, candidates, top_n=4)
        enriched = _replace_with_window(reranked)

        results = []
        for doc in enriched:
            meta = doc.metadata
            source_info = f"[Page {meta.get('page', '?')} | Type: {meta.get('type', 'unknown')}]"
            results.append(f"{source_info}\n{doc.page_content}")
        return "\n\n---\n\n".join(results)

    return search_knowledge
