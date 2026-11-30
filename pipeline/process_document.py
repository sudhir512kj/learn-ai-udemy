"""
Document Processor for AI Agent Workbook
-----------------------------------------
Extracts theory text, code examples, and image/diagram descriptions from a PDF.
Supports both normal (text-based) and scanned (image-based) PDFs via OCR.

Chunking strategy:
  - Theory text  → SentenceWindowNodeParser (window_size=3) — each sentence stored
                   with 3-sentence context window in metadata for retrieval
  - Code blocks  → kept intact (no splitting)
  - Image captions → kept intact

Usage:
    python process_document.py <path_to_pdf> <output_vector_store_dir>

Example:
    python process_document.py data/lesson.pdf data/lesson-store
"""

import sys
import base64
import re
from pathlib import Path

import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
from dotenv import load_dotenv
from openai import OpenAI
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma

from llama_index.core import Document as LlamaDocument
from llama_index.core.node_parser import SentenceWindowNodeParser

load_dotenv()

openai_client = OpenAI()

CODE_PATTERN = re.compile(r"((?:(?:def |class |import |from |#|>>>|\.\.\.|\\w+ ?=).*\n?){3,})", re.MULTILINE)


def is_scanned_pdf(doc: fitz.Document, sample_pages: int = 3) -> bool:
    pages_to_check = min(sample_pages, len(doc))
    for i in range(pages_to_check):
        if doc[i].get_text("text").strip():
            return False
    return True


def ocr_page(page: fitz.Page) -> str:
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img)


def describe_image(image_bytes: bytes) -> str:
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": (
                    "Describe this image or diagram in detail for a student learning this topic. "
                    "Include any labels, flow steps, or key concepts shown."
                )},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
            ]
        }],
        max_tokens=500
    )
    return response.choices[0].message.content


def extract_chunks_from_pdf(pdf_path: str) -> list[Document]:
    doc = fitz.open(pdf_path)
    documents = []

    scanned = is_scanned_pdf(doc)
    if scanned:
        print("  Detected scanned PDF — using OCR for text extraction")

    for page_num, page in enumerate(doc, start=1):
        text = ocr_page(page) if scanned else page.get_text("text")
        text = text.strip()

        # --- Extract embedded images (only for non-scanned PDFs) ---
        for img_index, img in enumerate(page.get_images(full=True) if not scanned else []):
            xref = img[0]
            base_image = doc.extract_image(xref)
            image_bytes = base_image["image"]
            description = describe_image(image_bytes)
            documents.append(Document(
                page_content=description,
                metadata={"type": "image", "page": page_num, "image_index": img_index, "source": pdf_path}
            ))

        if not text:
            continue

        # --- Separate code blocks from theory ---
        last_end = 0
        for match in CODE_PATTERN.finditer(text):
            theory_text = text[last_end:match.start()].strip()
            if theory_text:
                documents.append(Document(
                    page_content=theory_text,
                    metadata={"type": "theory", "page": page_num, "source": pdf_path}
                ))

            code_text = match.group(0).strip()
            if code_text:
                documents.append(Document(
                    page_content=code_text,
                    metadata={"type": "code", "page": page_num, "source": pdf_path}
                ))

            last_end = match.end()

        remaining = text[last_end:].strip()
        if remaining:
            documents.append(Document(
                page_content=remaining,
                metadata={"type": "theory", "page": page_num, "source": pdf_path}
            ))

    doc.close()
    return documents


def _apply_sentence_window(theory_chunks: list[Document]) -> list[Document]:
    """
    Apply SentenceWindowNodeParser to theory chunks.
    Each sentence becomes its own chunk; the surrounding window (3 sentences)
    is stored in metadata['window'] for context-enriched retrieval.
    Returns LangChain Documents with window metadata preserved.
    """
    parser = SentenceWindowNodeParser.from_defaults(
        window_size=3,
        window_metadata_key="window",
        original_text_metadata_key="original_sentence",
    )

    llama_docs = [
        LlamaDocument(
            text=chunk.page_content,
            metadata={k: v for k, v in chunk.metadata.items()}
        )
        for chunk in theory_chunks
    ]

    nodes = parser.get_nodes_from_documents(llama_docs)

    result = []
    for node in nodes:
        result.append(Document(
            page_content=node.get_content(),
            metadata={
                **node.metadata,
                "window": node.metadata.get("window", node.get_content()),
            }
        ))
    return result


def process_document(pdf_path: str, output_dir: str):
    print(f"Processing: {pdf_path}")

    raw_chunks = extract_chunks_from_pdf(pdf_path)
    print(f"  Extracted {len(raw_chunks)} raw chunks (theory/code/image)")

    theory_chunks = [c for c in raw_chunks if c.metadata["type"] == "theory"]
    non_theory_chunks = [c for c in raw_chunks if c.metadata["type"] != "theory"]

    windowed_chunks = _apply_sentence_window(theory_chunks)
    print(f"  Sentence window expanded theory: {len(theory_chunks)} → {len(windowed_chunks)} chunks")

    final_chunks = windowed_chunks + non_theory_chunks
    print(f"  Total chunks: {len(final_chunks)}")

    type_counts = {}
    for c in final_chunks:
        t = c.metadata.get("type", "theory")
        type_counts[t] = type_counts.get(t, 0) + 1
    for t, count in type_counts.items():
        print(f"    {t}: {count} chunks")

    embedding = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma.from_documents(final_chunks, embedding, persist_directory=output_dir)

    print(f"  Vector store saved to: {output_dir}")
    print("Done.")
    return vectorstore


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python process_document.py <path_to_pdf> <output_vector_store_dir>")
        sys.exit(1)

    pdf_path = sys.argv[1]
    output_dir = sys.argv[2]

    if not Path(pdf_path).exists():
        print(f"Error: File not found: {pdf_path}")
        sys.exit(1)

    process_document(pdf_path, output_dir)
