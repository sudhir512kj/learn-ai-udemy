"""
GitHub Repo Document Processor
--------------------------------
Clones a GitHub repository containing a book or course material written in
reStructuredText (.rst) or Markdown (.md), extracts theory/code/figure chunks,
and builds a Chroma vector store — same output format as process_document.py.

Supports:
  - reStructuredText (.rst) — used by Systems Approach, Sphinx-based books
  - Markdown (.md) — used by most modern open textbooks

Usage:
    python pipeline/process_github_repo.py <github_url> <output_vector_store_dir> [--branch BRANCH]

Examples:
    # Systems Approach: Computer Networks
    python pipeline/process_github_repo.py \\
        https://github.com/SystemsApproach/book \\
        data/networking

    # Systems Approach: Operating Systems
    python pipeline/process_github_repo.py \\
        https://github.com/SystemsApproach/ops-class.org \\
        data/os

    # Any Markdown-based book
    python pipeline/process_github_repo.py \\
        https://github.com/some-org/some-book \\
        data/some-subject \\
        --branch main
"""

import re
import shutil
import subprocess
import argparse
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_text_splitters import TokenTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_chroma.vectorstores import Chroma

load_dotenv()

# ---------------------------------------------------------------------------
# RST patterns
# ---------------------------------------------------------------------------

# RST code blocks: indented block after ``::`` or ``.. code-block:: lang``
_RST_CODE_BLOCK = re.compile(
    r"(?:^\.\.\s+code(?:-block)?(?:::\s*\w*)?\s*\n(?:\s+:\w+:.*\n)*\n|^::\s*\n\n)"
    r"((?:(?:[ \t]+.+|[ \t]*)\n)+)",
    re.MULTILINE,
)

# RST figure directives: .. figure:: path/to/image.png
_RST_FIGURE = re.compile(
    r"^\.\.\s+figure::\s+(.+?)\s*\n((?:[ \t]+.+\n)*)",
    re.MULTILINE,
)

# RST section titles: underlined with = - ~ ^ " '
_RST_SECTION = re.compile(
    r"^([^\n]+)\n([=\-~^\"'`#*+<>])\2{2,}\s*$",
    re.MULTILINE,
)

# RST directives to strip (toctree, note boxes, etc.) — keep their text content
_RST_DIRECTIVE_STRIP = re.compile(
    r"^\.\.\s+(?:toctree|contents|index|only|raw|include|"
    r"literalinclude|image|sidebar|topic|rubric|"
    r"attention|caution|danger|error|hint|important|"
    r"note|tip|warning|admonition)::[^\n]*\n(?:[ \t]+[^\n]*\n)*",
    re.MULTILINE,
)

# RST inline markup: ``code``, *em*, **bold**, `ref`_, :role:`text`
_RST_INLINE = re.compile(r"``[^`]+``|`[^`]+`_?|:[a-z]+:`[^`]*`|\*{1,2}[^*]+\*{1,2}")

# ---------------------------------------------------------------------------
# Markdown patterns
# ---------------------------------------------------------------------------

# Fenced code blocks: ```lang ... ```
_MD_CODE_BLOCK = re.compile(
    r"^```(\w*)\n(.*?)^```",
    re.MULTILINE | re.DOTALL,
)

# Markdown images: ![alt](path)
_MD_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")

# Markdown headings: # ## ###
_MD_HEADING = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)

# Markdown inline: `code`, **bold**, *em*, [link](url)
_MD_INLINE = re.compile(r"`[^`]+`|\*{1,2}[^*]+\*{1,2}|\[[^\]]+\]\([^)]+\)")


# ---------------------------------------------------------------------------
# Clone helpers
# ---------------------------------------------------------------------------

def clone_repo(github_url: str, branch: str, target_dir: Path) -> None:
    """Shallow-clone the repo into target_dir. Re-uses existing clone."""
    if target_dir.exists():
        print(f"  Using existing clone at {target_dir}")
        return
    print(f"  Cloning {github_url} (branch: {branch}) ...")
    subprocess.run(
        ["git", "clone", "--depth", "1", "--branch", branch, github_url, str(target_dir)],
        check=True,
        capture_output=True,
    )
    print(f"  Cloned to {target_dir}")


def detect_default_branch(github_url: str) -> str:
    """Try to detect the default branch name without cloning."""
    result = subprocess.run(
        ["git", "ls-remote", "--symref", github_url, "HEAD"],
        capture_output=True, text=True,
    )
    match = re.search(r"ref: refs/heads/(\S+)\s+HEAD", result.stdout)
    return match.group(1) if match else "main"


# ---------------------------------------------------------------------------
# RST extraction
# ---------------------------------------------------------------------------

def _rst_clean_text(text: str) -> str:
    """Remove RST markup, leaving readable plain text."""
    text = _RST_DIRECTIVE_STRIP.sub("", text)
    text = _RST_INLINE.sub(lambda m: m.group(0).strip("`*: "), text)
    # Remove hyperlink targets: .. _name: url
    text = re.sub(r"^\.\.\s+_[^:]+:.*$", "", text, flags=re.MULTILINE)
    # Remove standalone .. comments
    text = re.sub(r"^\.\.\s*$", "", text, flags=re.MULTILINE)
    # Collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_chunks_from_rst(file_path: Path, repo_root: Path) -> list[Document]:
    text = file_path.read_text(encoding="utf-8", errors="replace")
    rel_path = str(file_path.relative_to(repo_root))

    # Derive chapter name from first section title or filename
    section_match = _RST_SECTION.search(text)
    chapter = section_match.group(1).strip() if section_match else file_path.stem

    documents = []
    consumed_spans: list[tuple[int, int]] = []

    # --- Extract code blocks ---
    for match in _RST_CODE_BLOCK.finditer(text):
        code = match.group(1)
        # De-indent: remove common leading whitespace
        lines = code.splitlines()
        indent = min((len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()), default=0)
        code = "\n".join(ln[indent:] for ln in lines).strip()
        if len(code) > 20:
            documents.append(Document(
                page_content=code,
                metadata={"type": "code", "chapter": chapter, "source": rel_path},
            ))
            consumed_spans.append((match.start(), match.end()))

    # --- Extract figure captions ---
    for match in _RST_FIGURE.finditer(text):
        caption_block = match.group(2)
        # Pull :alt: or first non-directive line as caption
        alt = re.search(r":alt:\s*(.+)", caption_block)
        caption = alt.group(1).strip() if alt else caption_block.strip()
        if caption:
            documents.append(Document(
                page_content=f"Figure: {caption}",
                metadata={"type": "figure", "chapter": chapter, "source": rel_path},
            ))
            consumed_spans.append((match.start(), match.end()))

    # --- Extract theory text (everything not in a code block or figure) ---
    theory_parts = []
    pos = 0
    for start, end in sorted(consumed_spans):
        if pos < start:
            theory_parts.append(text[pos:start])
        pos = end
    if pos < len(text):
        theory_parts.append(text[pos:])

    for part in theory_parts:
        cleaned = _rst_clean_text(part)
        if len(cleaned) > 50:
            documents.append(Document(
                page_content=cleaned,
                metadata={"type": "theory", "chapter": chapter, "source": rel_path},
            ))

    return documents


# ---------------------------------------------------------------------------
# Markdown extraction
# ---------------------------------------------------------------------------

def extract_chunks_from_md(file_path: Path, repo_root: Path) -> list[Document]:
    text = file_path.read_text(encoding="utf-8", errors="replace")
    rel_path = str(file_path.relative_to(repo_root))

    heading_match = _MD_HEADING.search(text)
    chapter = heading_match.group(1).strip() if heading_match else file_path.stem

    documents = []
    consumed_spans: list[tuple[int, int]] = []

    # --- Extract fenced code blocks ---
    for match in _MD_CODE_BLOCK.finditer(text):
        code = match.group(2).strip()
        if len(code) > 20:
            documents.append(Document(
                page_content=code,
                metadata={"type": "code", "chapter": chapter, "source": rel_path},
            ))
            consumed_spans.append((match.start(), match.end()))

    # --- Extract image alt text as figure chunks ---
    for match in _MD_IMAGE.finditer(text):
        alt = match.group(1).strip()
        if alt:
            documents.append(Document(
                page_content=f"Figure: {alt}",
                metadata={"type": "figure", "chapter": chapter, "source": rel_path},
            ))
            consumed_spans.append((match.start(), match.end()))

    # --- Theory text ---
    theory_parts = []
    pos = 0
    for start, end in sorted(consumed_spans):
        if pos < start:
            theory_parts.append(text[pos:start])
        pos = end
    if pos < len(text):
        theory_parts.append(text[pos:])

    for part in theory_parts:
        # Strip markdown inline markup
        cleaned = _MD_INLINE.sub(lambda m: m.group(0).strip("`*[]()"), part)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        if len(cleaned) > 50:
            documents.append(Document(
                page_content=cleaned,
                metadata={"type": "theory", "chapter": chapter, "source": rel_path},
            ))

    return documents


# ---------------------------------------------------------------------------
# File discovery
# ---------------------------------------------------------------------------

# Directories that never contain book content
_SKIP_DIRS = {
    ".git", ".github", "_build", "build", "dist", "node_modules",
    "__pycache__", ".tox", "venv", ".venv", "site", "docs/_build",
}

# Files to skip regardless of extension
_SKIP_FILES = {
    "conf.py", "setup.py", "setup.cfg", "CHANGELOG.rst", "CHANGES.rst",
    "CONTRIBUTING.rst", "CONTRIBUTING.md", "LICENSE", "LICENSE.rst",
    "LICENSE.md", "CODEOWNERS",
}


def collect_source_files(repo_dir: Path) -> list[Path]:
    """Walk repo and return all .rst and .md files worth processing."""
    files = []
    for path in sorted(repo_dir.rglob("*")):
        if any(skip in path.parts for skip in _SKIP_DIRS):
            continue
        if path.name in _SKIP_FILES:
            continue
        if path.suffix in (".rst", ".md") and path.is_file():
            files.append(path)
    return files


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def process_github_repo(github_url: str, output_dir: str, branch: str = "") -> None:
    repo_name = github_url.rstrip("/").split("/")[-1]
    clone_dir = Path("/tmp") / f"learn-ai-{repo_name}"

    if not branch:
        branch = detect_default_branch(github_url)

    clone_repo(github_url, branch, clone_dir)

    source_files = collect_source_files(clone_dir)
    print(f"  Found {len(source_files)} source files (.rst / .md)")

    raw_chunks: list[Document] = []
    for f in source_files:
        try:
            if f.suffix == ".rst":
                raw_chunks.extend(extract_chunks_from_rst(f, clone_dir))
            elif f.suffix == ".md":
                raw_chunks.extend(extract_chunks_from_md(f, clone_dir))
        except Exception as e:
            print(f"  Warning: skipping {f.name} — {e}")

    print(f"  Extracted {len(raw_chunks)} raw chunks (theory/code/figure)")

    # Split theory chunks; keep code and figure chunks intact
    splitter = TokenTextSplitter(encoding_name="cl100k_base", chunk_size=200, chunk_overlap=40)
    final_chunks: list[Document] = []
    for chunk in raw_chunks:
        if chunk.metadata["type"] == "theory":
            final_chunks.extend(splitter.split_documents([chunk]))
        else:
            final_chunks.append(chunk)

    print(f"  Total chunks after splitting: {len(final_chunks)}")

    type_counts: dict[str, int] = {}
    for c in final_chunks:
        t = c.metadata["type"]
        type_counts[t] = type_counts.get(t, 0) + 1
    for t, count in type_counts.items():
        print(f"    {t}: {count} chunks")

    embedding = OpenAIEmbeddings(model="text-embedding-3-small")
    vectorstore = Chroma.from_documents(
        final_chunks, embedding, persist_directory=output_dir
    )
    print(f"  Vector store saved to: {output_dir}")
    print("Done.")
    return vectorstore


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Build a Chroma vector store from a GitHub book repository."
    )
    parser.add_argument("github_url", help="GitHub repo URL (https://github.com/org/repo)")
    parser.add_argument("output_dir", help="Output directory for Chroma vector store")
    parser.add_argument("--branch", default="", help="Branch name (auto-detected if omitted)")
    parser.add_argument(
        "--keep-clone",
        action="store_true",
        help="Keep the cloned repo in /tmp after processing (useful for re-runs)",
    )
    args = parser.parse_args()

    print(f"Processing GitHub repo: {args.github_url}")
    process_github_repo(args.github_url, args.output_dir, args.branch)

    if not args.keep_clone:
        repo_name = args.github_url.rstrip("/").split("/")[-1]
        clone_dir = Path("/tmp") / f"learn-ai-{repo_name}"
        if clone_dir.exists():
            shutil.rmtree(clone_dir)
            print(f"  Cleaned up clone at {clone_dir}")
