#!/opt/homebrew/bin/bash
# =============================================================================
# build_vector_stores.sh
# Builds all Chroma vector stores for production.
#
# Usage:
#   ./pipeline/build_vector_stores.sh [--subject SUBJECT]
#
# Examples:
#   ./pipeline/build_vector_stores.sh              # build all subjects
#   ./pipeline/build_vector_stores.sh --subject dbms
#   ./pipeline/build_vector_stores.sh --subject networking
#   ./pipeline/build_vector_stores.sh --subject intro-to-ai
#
# Requirements:
#   - OPENAI_API_KEY set in environment or .env file
#   - Python venv at ./venv (or VENV_DIR env var override)
#   - git available on PATH (for GitHub repo sources)
# =============================================================================

set -euo pipefail

# ── Config ────────────────────────────────────────────────────────────────────

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="${VENV_DIR:-$PROJECT_ROOT/venv}"
ENV_FILE="$PROJECT_ROOT/.env"
FILTER_SUBJECT=""

# ── Colours ───────────────────────────────────────────────────────────────────

GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
CYAN="\033[0;36m"
RESET="\033[0m"

log()    { echo -e "${CYAN}[build]${RESET} $*"; }
ok()     { echo -e "${GREEN}[ok]${RESET}    $*"; }
warn()   { echo -e "${YELLOW}[warn]${RESET}  $*"; }
error()  { echo -e "${RED}[error]${RESET} $*" >&2; }

# ── Arg parsing ───────────────────────────────────────────────────────────────

while [[ $# -gt 0 ]]; do
    case "$1" in
        --subject) FILTER_SUBJECT="$2"; shift 2 ;;
        -h|--help)
            sed -n '3,15p' "$0" | sed 's/^# \?//'
            exit 0
            ;;
        *) error "Unknown argument: $1"; exit 1 ;;
    esac
done

# ── Pre-flight checks ─────────────────────────────────────────────────────────

cd "$PROJECT_ROOT"

# Load .env if present (won't override already-set env vars)
if [[ -f "$ENV_FILE" ]]; then
    set -o allexport
    # shellcheck disable=SC1090
    source "$ENV_FILE"
    set +o allexport
fi

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
    error "OPENAI_API_KEY is not set. Add it to .env or export it before running."
    exit 1
fi

if [[ ! -d "$VENV_DIR" ]]; then
    error "Virtual environment not found at $VENV_DIR"
    error "Run: python -m venv venv && pip install -r requirements.txt"
    exit 1
fi

# Activate venv
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

PYTHON="$VENV_DIR/bin/python"

# ── Subject definitions ───────────────────────────────────────────────────────
# Format per subject:
#   SOURCE_TYPE : "pdf" or "github"
#   SOURCE      : path to PDF  OR  GitHub URL
#   OUTPUT_DIR  : where to write the Chroma vector store
#   EXTRA_ARGS  : any extra CLI flags (e.g. --branch, --keep-clone)

declare -A SUBJECTS_TYPE
declare -A SUBJECTS_SOURCE
declare -A SUBJECTS_OUTPUT
declare -A SUBJECTS_EXTRA

SUBJECTS_TYPE["dbms"]="pdf"
SUBJECTS_SOURCE["dbms"]="data/dbms/DATABASE_MANAGEMENT_SYSTEMS.pdf"
SUBJECTS_OUTPUT["dbms"]="data/dbms"
SUBJECTS_EXTRA["dbms"]=""

SUBJECTS_TYPE["intro-to-ai"]="pdf"
SUBJECTS_SOURCE["intro-to-ai"]="data/intro-to-ai/Intro_to_AI_transcript.pdf"
SUBJECTS_OUTPUT["intro-to-ai"]="data/intro-to-ai"
SUBJECTS_EXTRA["intro-to-ai"]=""

SUBJECTS_TYPE["networking"]="github"
SUBJECTS_SOURCE["networking"]="https://github.com/SystemsApproach/book"
SUBJECTS_OUTPUT["networking"]="data/networking"
SUBJECTS_EXTRA["networking"]="--keep-clone"

# ── Build function ────────────────────────────────────────────────────────────

build_subject() {
    local name="$1"
    local type="${SUBJECTS_TYPE[$name]}"
    local source="${SUBJECTS_SOURCE[$name]}"
    local output="${SUBJECTS_OUTPUT[$name]}"
    local extra="${SUBJECTS_EXTRA[$name]}"

    echo ""
    log "━━━ Building: $name ━━━"

    if [[ "$type" == "pdf" ]]; then
        if [[ ! -f "$source" ]]; then
            error "PDF not found: $source — skipping $name"
            return 1
        fi
        log "Source : $source (PDF)"
        log "Output : $output"
        # shellcheck disable=SC2086
        PYTHONPATH="$PROJECT_ROOT" "$PYTHON" pipeline/process_document.py "$source" "$output" $extra

    elif [[ "$type" == "github" ]]; then
        if ! command -v git &>/dev/null; then
            error "git not found on PATH — skipping $name"
            return 1
        fi
        log "Source : $source (GitHub)"
        log "Output : $output"
        # shellcheck disable=SC2086
        PYTHONPATH="$PROJECT_ROOT" "$PYTHON" pipeline/process_github_repo.py "$source" "$output" $extra

    else
        error "Unknown source type '$type' for subject '$name'"
        return 1
    fi

    ok "$name vector store built → $output"
}

# ── Main ──────────────────────────────────────────────────────────────────────

SUBJECTS=("dbms" "intro-to-ai" "networking")
BUILT=0
FAILED=0
SKIPPED=0

echo ""
log "Learn AI — Vector Store Builder"
log "Project root : $PROJECT_ROOT"
log "Python       : $($PYTHON --version)"
log "Filter       : ${FILTER_SUBJECT:-all subjects}"

for subject in "${SUBJECTS[@]}"; do
    if [[ -n "$FILTER_SUBJECT" && "$subject" != "$FILTER_SUBJECT" ]]; then
        SKIPPED=$((SKIPPED + 1))
        continue
    fi

    if build_subject "$subject"; then
        BUILT=$((BUILT + 1))
    else
        FAILED=$((FAILED + 1))
    fi
done

echo ""
log "━━━ Summary ━━━"
ok  "Built  : $BUILT"
[[ $SKIPPED -gt 0 ]] && warn "Skipped: $SKIPPED"
[[ $FAILED  -gt 0 ]] && error "Failed : $FAILED"

[[ $FAILED -gt 0 ]] && exit 1
exit 0
