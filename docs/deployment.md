# Deployment Guide

## Prerequisites

Before deploying, make these two changes to `apps/dbms_assistant/config.py` so the app reads configuration from environment variables instead of hardcoded values:

```python
import os
from urllib.parse import urlparse

VECTOR_STORE_DIR = os.getenv("VECTOR_STORE_DIR", "data/dbms")

_db = urlparse(os.getenv("DATABASE_URL", ""))
PG_CONFIG = {
    "host": _db.hostname or "localhost",
    "port": _db.port or 5432,
    "dbname": (_db.path or "/postgres").lstrip("/"),
    "user": _db.username or "postgres",
    "password": _db.password or "",
}
```

This makes the app portable across local, Render, Railway, and AWS without code changes per environment.

---

## Docker

The app requires Tesseract OCR (for scanned PDF processing) and `libpq-dev` (for psycopg2). Both must be installed at the OS level.

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    tesseract-ocr \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501
CMD ["streamlit", "run", "apps/dbms_assistant/ui.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
```

Save as `Dockerfile` at the project root.

**Build and run locally:**
```bash
docker build -t dbms-assistant .
docker run -p 8501:8501 \
  -e OPENAI_API_KEY=sk-... \
  -e DATABASE_URL=postgresql://postgres@host.docker.internal:5432/postgres \
  -v $(pwd)/data/dbms:/app/data/dbms \
  dbms-assistant
```

The `-v` mount is critical — it makes the pre-built Chroma vector store available inside the container. Without it, the container starts with an empty `data/dbms/` and RAG returns no results.

---

## Render (Recommended)

Render supports persistent disks, managed Postgres, auto-deploy from GitHub, and HTTPS out of the box. Lowest ops burden for this stack.

### `render.yaml`

Place at project root:

```yaml
services:
  - type: web
    name: dbms-assistant
    runtime: docker
    plan: starter          # $7/month
    healthCheckPath: /
    disk:
      name: chroma-store
      mountPath: /app/data/dbms
      sizeGB: 1            # $0.25/GB/month
    envVars:
      - key: OPENAI_API_KEY
        sync: false        # set manually in Render dashboard
      - key: VECTOR_STORE_DIR
        value: data/dbms

databases:
  - name: dbms-postgres
    plan: starter          # $7/month
    databaseName: postgres
    user: postgres
```

Render injects `DATABASE_URL` automatically when a database is linked to a service — no manual configuration needed.

### Deploy steps

1. Push `Dockerfile` and `render.yaml` to GitHub
2. Go to [render.com](https://render.com) → New → Blueprint
3. Connect your GitHub repo
4. Render reads `render.yaml` and creates the service + database
5. In the service's Environment tab, set `OPENAI_API_KEY`
6. **Upload the vector store**: the disk starts empty. SSH into the service or use Render's shell to run:
   ```bash
   python pipeline/process_document.py \
     data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf \
     data/dbms
   ```
   This only needs to run once. The disk persists across deploys.

### Estimated monthly cost

| Resource | Cost |
|---|---|
| Web service (starter) | $7 |
| PostgreSQL (starter) | $7 |
| Persistent disk (1 GB) | $0.25 |
| **Total** | **~$14.25/month** |

---

## AWS

### Option A — Lightsail (Simplest AWS path)

Lightsail bundles compute + storage + networking into a fixed monthly price.

```
Lightsail instance ($10/month, 2GB RAM)
├── Docker container (Streamlit + Chroma)
├── Nginx reverse proxy (HTTPS via Let's Encrypt)
└── Lightsail Managed Database — PostgreSQL ($15/month)
```

**Setup:**
```bash
# On the Lightsail instance
sudo apt-get install docker.io nginx certbot python3-certbot-nginx

# Pull and run the container
docker run -d --name dbms-assistant \
  -p 8501:8501 \
  -e OPENAI_API_KEY=sk-... \
  -e DATABASE_URL=postgresql://user:pass@db-endpoint:5432/postgres \
  -v /data/chroma:/app/data/dbms \
  --restart unless-stopped \
  your-image:latest
```

**Nginx config** (`/etc/nginx/sites-available/dbms`):
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8501;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

Streamlit uses WebSockets — the `Upgrade` and `Connection` headers are required.

**Estimated monthly cost**: ~$25/month (instance + managed DB)

---

### Option B — ECS Fargate + RDS + EFS (Production-grade)

```
ALB (HTTPS)
    │
    ▼
ECS Fargate task
├── Streamlit container
└── EFS mount at /app/data/dbms (Chroma)
    │
    ▼
RDS PostgreSQL (db.t3.micro)
```

**ECS task definition (key parts):**
```json
{
  "containerDefinitions": [{
    "name": "dbms-assistant",
    "image": "your-ecr-repo/dbms-assistant:latest",
    "portMappings": [{"containerPort": 8501}],
    "environment": [
      {"name": "VECTOR_STORE_DIR", "value": "data/dbms"}
    ],
    "secrets": [
      {"name": "OPENAI_API_KEY", "valueFrom": "arn:aws:secretsmanager:..."},
      {"name": "DATABASE_URL", "valueFrom": "arn:aws:secretsmanager:..."}
    ],
    "mountPoints": [{
      "sourceVolume": "chroma-efs",
      "containerPath": "/app/data/dbms"
    }]
  }],
  "volumes": [{
    "name": "chroma-efs",
    "efsVolumeConfiguration": {
      "fileSystemId": "fs-xxxxxxxx"
    }
  }]
}
```

**Estimated monthly cost:**

| Resource | Cost |
|---|---|
| ECS Fargate (0.5 vCPU, 1GB, ~730h) | ~$15 |
| RDS PostgreSQL db.t3.micro | ~$15 |
| EFS (1 GB) | ~$1 |
| ALB | ~$18 |
| **Total** | **~$49/month** |

---

## GCP

### Cloud Run + Cloud SQL

```
Cloud Run service (Streamlit container)
├── GCS FUSE mount or Cloud Storage FUSE for Chroma
└── Cloud SQL PostgreSQL (db-f1-micro)
```

**Cloud Run has a cold start problem with Streamlit.** The WebSocket connection times out during cold starts. Set `--min-instances=1` to keep one instance warm:

```bash
gcloud run deploy dbms-assistant \
  --image gcr.io/your-project/dbms-assistant \
  --platform managed \
  --region us-central1 \
  --port 8501 \
  --min-instances 1 \
  --set-env-vars VECTOR_STORE_DIR=data/dbms \
  --set-secrets OPENAI_API_KEY=openai-key:latest \
  --set-secrets DATABASE_URL=db-url:latest
```

**Chroma on GCS**: Cloud Run doesn't support persistent local disks. Use [gcsfuse](https://github.com/GoogleCloudPlatform/gcsfuse) to mount a GCS bucket at `/app/data/dbms`. Requires a custom Docker entrypoint:

```dockerfile
RUN apt-get install -y gcsfuse
COPY entrypoint.sh /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
```

```bash
# entrypoint.sh
gcsfuse --implicit-dirs your-bucket-name /app/data/dbms
exec streamlit run apps/dbms_assistant/ui.py --server.port=8501 --server.headless=true
```

**Estimated monthly cost**: ~$20–25/month (Cloud Run + Cloud SQL + GCS)

---

## Environment Variables Reference

| Variable | Required | Description | Example |
|---|---|---|---|
| `LLM_PROVIDER` | No | `bedrock` (default) or `openai` | `bedrock` |
| `AWS_DEFAULT_REGION` | Bedrock only | AWS region for Bedrock | `us-east-1` |
| `BEDROCK_MODEL` | No | Override Bedrock model ID | `anthropic.claude-3-5-haiku-20241022-v1:0` |
| `OPENAI_API_KEY` | OpenAI / embeddings | OpenAI API key (also used for RAG embeddings) | `sk-...` |
| `OPENAI_MODEL` | No | Override OpenAI model | `gpt-4o-mini` |
| `DATABASE_URL` | Yes (cloud) | Full PostgreSQL connection URL | `postgresql://user:pass@host:5432/dbname` |
| `VECTOR_STORE_DIR` | No | Path to Chroma store (default: `data/dbms`) | `data/dbms` |
| `USE_MODAL` | No | `true` to run eligible tools in Modal sandboxes | `false` |
| `LANGCHAIN_TRACING_V2` | No | `true` to enable LangSmith tracing | `false` |
| `LANGCHAIN_API_KEY` | LangSmith only | LangSmith API key | `ls__...` |
| `LANGCHAIN_PROJECT` | No | LangSmith project name for grouping traces | `learn-ai-udemy` |

AWS credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`) are never set in `.env`. Use `~/.aws/credentials` locally or an instance/task role in cloud deployments.

---

## LangSmith Tracing

LangSmith provides full observability into every agent invocation with zero code changes — LangChain/LangGraph automatically traces when the env vars are set.

**Setup:**
1. Go to [smith.langchain.com](https://smith.langchain.com) and sign up (free tier available)
2. Settings → API Keys → Create API Key
3. Add to `.env`:

```bash
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=learn-ai-udemy
```

**What gets traced automatically:**

| Trace | What you see |
|---|---|
| Agent invocation | Full ReAct loop — every reasoning step |
| Tool calls | Input args + output for every tool (`search_dbms_knowledge`, `create_workbook`, etc.) |
| LLM calls | Prompt, completion, token usage, latency per call |
| Errors | Full stack trace when a tool or LLM call fails |
| Thread history | All turns grouped by `thread_id` |

**For cloud deployments**, add `LANGCHAIN_TRACING_V2` and `LANGCHAIN_API_KEY` as secrets:
- Render: Environment tab → Add environment variable
- ECS: AWS Secrets Manager → inject via `secrets` in task definition
- GCP Cloud Run: `--set-secrets LANGCHAIN_API_KEY=langsmith-key:latest`

**Privacy note**: LangSmith receives the full prompt and completion content. If your workbook contains sensitive data, either disable tracing or enable [LangSmith data masking](https://docs.smith.langchain.com/how_to_guides/tracing/mask_inputs_outputs) in your project settings.

---

## User and Session Management

The current implementation stores all session data in `st.session_state` (in-memory, per
browser tab). For a multi-user production deployment, sessions need to be persisted.

### Recommended approach: PostgreSQL-backed sessions + Streamlit OAuth

**Step 1 — Add auth** (Streamlit 1.41+):
```toml
# .streamlit/secrets.toml
[auth]
redirect_uri = "https://your-app.com/oauth2callback"
cookie_secret = "<random-32-char-secret>"

[auth.google]
client_id = "<google-client-id>"
client_secret = "<google-client-secret>"
```

```python
# ui.py — add at the top after set_page_config
if not st.experimental_user.is_logged_in:
    st.login()
    st.stop()
user_id = st.experimental_user.email
```

**Step 2 — Add session persistence schema**:
```sql
CREATE TABLE agent_sessions (
    session_id  TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    name        TEXT NOT NULL,
    thread_id   TEXT UNIQUE NOT NULL,
    messages    JSONB DEFAULT '[]',
    workbook_state JSONB DEFAULT '{}',
    created_at  TIMESTAMP DEFAULT NOW(),
    updated_at  TIMESTAMP DEFAULT NOW()
);
CREATE INDEX ON agent_sessions(user_id);
```

**Step 3 — Key LangGraph threads by user**:
```python
thread_id = f"{user_id}:{session_id}"  # e.g. "user@gmail.com:abc123"
```

This guarantees LangGraph MemorySaver threads are never shared between users.

**Step 4 — Load/save sessions from PG** instead of `st.session_state.sessions`.

### Options summary

| Option | Auth | Persistence | Complexity |
|---|---|---|---|
| Current (in-memory) | None | Lost on refresh | None |
| Username form + PG | Self-managed | PostgreSQL | Low |
| Streamlit OAuth + PG | Google/GitHub | PostgreSQL | Medium |
| Auth0/Cognito + PG | Enterprise | PostgreSQL | High |

---


## CI/CD Pipeline

The GitHub Actions setup has 4 workflows:

### `ci.yml` — runs on every push and PR

4 jobs run in parallel:

| Job | What it does |
|---|---|
| `lint` | flake8 + flake8-bugbear, max-line-length=120 |
| `security` | bandit static analysis, uploads JSON report as artifact |
| `dependency-audit` | pip-audit against requirements.txt, known CVEs ignored |
| `test` | pytest matrix (Python 3.11 + 3.12), coverage ≥ 70%, uploads coverage XML |

Also exposes `on: workflow_call:` so it can be used as a reusable CI gate by the CD workflows.

### `cd-dev.yml` — runs on push to `develop`

```
push to develop
    │
    ▼
ci-gate (calls ci.yml as reusable workflow — all 4 jobs must pass)
    │
    ▼
deploy-dev (environment: dev)
    ├── pip install -r requirements.txt
    ├── verify imports cleanly (mocked streamlit)
    └── notify
```

Requires a `dev` environment configured in GitHub Settings → Environments.

### `cd-prod.yml` — runs on push to `main`

```
push to main
    │
    ▼
ci-gate (calls ci.yml)
    │
    ▼
approval (environment: prod — requires manual reviewer approval)
    │
    ▼
deploy-prod (environment: prod)
    ├── pip install -r requirements.txt
    ├── verify imports cleanly
    ├── git tag release-YYYYMMDD-HHMMSS (requires contents: write permission)
    └── notify
```

`cancel-in-progress: false` — a prod deploy in flight is never cancelled by a new push.

### `dependency-review.yml` — runs on PRs to `main` or `develop`

Blocks merge if any dependency change introduces:
- A vulnerability with `high` or `critical` severity
- A package with GPL-2.0, GPL-3.0, or AGPL-3.0 license

Requires the **Dependency Graph** feature to be enabled on the repository (GitHub Settings → Security & Analysis → Dependency graph). This is required for private repos — it's enabled by default on public repos.

### Dependabot

Configured in `.github/dependabot.yml` for weekly updates:
- **pip**: grouped into 3 PRs (langchain/langgraph, openai/langchain-openai, streamlit)
- **github-actions**: all action version bumps grouped into 1 PR

Each Dependabot PR triggers `ci.yml` and `dependency-review.yml` automatically.

---

## Secrets and Environments Setup

### GitHub Secrets

Go to Settings → Secrets and variables → Actions:

| Secret | Where used |
|---|---|
| `OPENAI_API_KEY` | `cd-dev.yml`, `cd-prod.yml` (import verification step) |
| `CODECOV_TOKEN` | `ci.yml` (coverage upload, optional) |

### GitHub Environments

Go to Settings → Environments:

**`dev` environment:**
- No required reviewers
- Add secret: `OPENAI_API_KEY`
- Add variable: `DEV_APP_URL` (your dev app URL)

**`prod` environment:**
- Add required reviewer: `sudhir512kj`
- Protection rule: require approval before deployment
- Add secret: `OPENAI_API_KEY`
- Add variable: `PROD_APP_URL` (your prod app URL)

---

## Building the Vector Store on a Fresh Deployment

The Chroma vector store is not committed to git (it's in `.gitignore`). On a fresh deployment, run the pipeline once:

```bash
# Activate venv
source venv/bin/activate

# Build DBMS vector store (~5-10 minutes depending on PDF size)
python pipeline/process_document.py \
  data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf \
  data/dbms

# Build intro-to-AI vector store (optional)
python pipeline/process_document.py \
  data/intro-to-ai/Intro_to_AI_transcript.pdf \
  data/intro-to-ai
```

On Render, run this via the service's shell after first deploy. The persistent disk at `/app/data/dbms` will retain the vector store across all future deploys.

On AWS ECS, run this as a one-time ECS task (same image, same EFS mount, override the command to run the pipeline script instead of Streamlit).
