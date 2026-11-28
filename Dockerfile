# ── Stage 1: builder ──────────────────────────────────────────────────────────
# Install all Python dependencies in an isolated layer so the final image
# doesn't need build tools (gcc, libpq-dev headers, etc.)
FROM python:3.11-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: final ────────────────────────────────────────────────────────────
# Lean runtime image — no build tools, no cache, no dev files
FROM python:3.11-slim

# Tesseract OCR — required by pipeline/process_document.py for scanned PDFs
# libpq5 — psycopg2 runtime shared library (not the -dev headers)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Copy installed Python packages from builder
COPY --from=builder /install /usr/local

WORKDIR /app

# Copy only the source code needed for the dbms agent
# Notebooks, intro_chatbot, and test files are excluded via .dockerignore
COPY apps/              apps/
COPY pipeline/          pipeline/
COPY conftest.py        conftest.py

# data/dbms/ is mounted as a volume at runtime — the PDF and vector store
# live there. We create the directory so the mount point exists.
RUN mkdir -p data/dbms

# Streamlit config — disable the browser auto-open and usage stats prompt
RUN mkdir -p /root/.streamlit
COPY docker/streamlit_config.toml /root/.streamlit/config.toml

EXPOSE 8501

# OPENAI_API_KEY and DATABASE_URL are injected at runtime via environment
# variables — never baked into the image.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VECTOR_STORE_DIR=data/dbms

CMD ["streamlit", "run", "apps/dbms_assistant/ui.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
