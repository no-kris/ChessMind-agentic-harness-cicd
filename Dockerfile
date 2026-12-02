# Combined image: LaunchCode Module 4.2 harness (CI/CD) + ChessMind target codebase
# and its TDD/memory agent setup.
FROM python:3.13-slim

WORKDIR /workspace

# --- Environment ---
# Python: no .pyc files, unbuffered logs.
# Model caches live outside /workspace so a bind mount of the repo cannot shadow
# the offline embedding model pre-cached at build time (see the RUN below).
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf-cache \
    SENTENCE_TRANSFORMERS_HOME=/opt/hf-cache/sentence-transformers \
    STOCKFISH_PATH=/usr/games/stockfish \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

# --- OS packages ---
#   build-essential / python3-dev  compile Python packages with C extensions
#   sqlite3                        inspect SQLite DBs used by the storage MCP server
#   jq                             parse/pretty-print JSON from MCP responses
#   ripgrep                        fast code search for agents
#   stockfish                      chess engine used by ChessMind's tests and services
#   iproute2 / net-tools / lsof    inspect listening ports and network state
#   dnsutils                       DNS lookup inside the container
#   make                           run Makefiles in lesson starter kits
# Node.js is installed from NodeSource below (not the distro package) so that
# npm and node versions are the ones ChessMind expects.
RUN apt-get update && apt-get install -y \
    curl \
    git \
    bash \
    ca-certificates \
    nano \
    procps \
    gettext-base \
    build-essential \
    python3-dev \
    sqlite3 \
    jq \
    ripgrep \
    stockfish \
    unzip \
    less \
    tree \
    iproute2 \
    net-tools \
    lsof \
    dnsutils \
    make \
    && rm -rf /var/lib/apt/lists/*

# Node 22 LTS (includes npm)
RUN curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# uv (used by ChessMind's backend and MCP servers)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# --- Python packages (system interpreter, course requirements) ---
# CPU-only PyTorch, pinned as a constraint so requirements.txt (sentence-transformers)
# cannot replace it with the CUDA build from PyPI.
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && python3 -c "import torch; open('/tmp/torch-constraint.txt','w').write('torch==' + torch.__version__ + '\n')"
COPY requirements.txt .
RUN pip install --no-cache-dir -c /tmp/torch-constraint.txt -r requirements.txt \
    && rm -f /tmp/torch-constraint.txt

# Fail fast on a bad package rather than at runtime.
RUN python3 -c "\
import fastmcp; \
import mcp; \
import aiosqlite; \
import chromadb; \
import sentence_transformers; \
import sklearn; \
import pydantic; \
import httpx; \
import rank_bm25; \
print('All Module 4.2 imports OK')"

# --- Dedicated MCP runtime for ChessMind's storage and retrieval servers ---
# Its own venv so the MCP servers do not depend on the course requirements.
# CPU-only PyTorch goes in first (as in ChessMind's original Dockerfile) so
# sentence-transformers does not pull the CUDA build. The embedding model is
# pre-cached here for offline use.
RUN uv venv /opt/mcp-venv \
    && uv pip install --python /opt/mcp-venv/bin/python --index-url https://download.pytorch.org/whl/cpu torch \
    && uv pip install --python /opt/mcp-venv/bin/python fastmcp sqlite-vec sentence-transformers uvicorn \
    && /opt/mcp-venv/bin/python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

# Offline at runtime: no model downloads once the container is running.
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

# --- Node/npm agent tooling ---
# Claude Code is the primary agent harness for this course.
RUN npm install -g @anthropic-ai/claude-code

# OpenCode is supported as an alternative harness.
RUN npm install -g opencode-ai

# MCP servers for Slack and Gmail integrations.
RUN npm install -g @modelcontextprotocol/server-slack
RUN npm install -g @gongrzhe/server-gmail-autoauth-mcp

# Verify Node tooling (fatal for missing binaries, non-fatal for version flags).
RUN node --version && \
    npm --version && \
    (claude --version 2>/dev/null || claude version 2>/dev/null || echo "claude installed (no --version flag)") && \
    (opencode --version 2>/dev/null || opencode version 2>/dev/null || echo "opencode installed (no --version flag)")

# --- ngrok ---
RUN curl -sSL https://ngrok-agent.s3.amazonaws.com/ngrok.asc \
    | tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null \
    && echo "deb https://ngrok-agent.s3.amazonaws.com buster main" \
    | tee /etc/apt/sources.list.d/ngrok.list \
    && apt-get update && apt-get install -y ngrok \
    && rm -rf /var/lib/apt/lists/*

# --- Claude Code user settings and status line (ChessMind) ---
COPY settings.json /root/.claude/settings.json
COPY statusline.sh /root/.claude/statusline.sh
RUN sed -i 's/\r$//' /root/.claude/statusline.sh \
    && chmod +x /root/.claude/statusline.sh

# --- Claude Code user configuration (course skills and agents) ---
RUN mkdir -p /root/.claude/skills /root/.claude/agents
COPY skills/ /root/.claude/skills/
COPY .claude/agents/ /root/.claude/agents/

# --- Workspace content ---
# Copied so the environment works without a bind mount. When /workspace is
# bind-mounted at runtime, the host copy wins and students edit it directly.
COPY mcp-servers/ /workspace/mcp-servers/
COPY scripts/ /workspace/scripts/
COPY docs/ /workspace/docs/
COPY eval/ /workspace/eval/
COPY schemas/ /workspace/schemas/
COPY CLAUDE.md /workspace/CLAUDE.md

# --- Workspace directory structure ---
# Creating these here documents the expected layout in the image-only case.
#   .agents / .skills   per-role governance scope files (eval/test_policy.py reads these)
#   docs/adr            Architecture Decision Records checked by eval tests
#   logs                runtime audit logs from storage/retrieval MCP servers
#   .memory/reference   persistent agent memory mount point
# Default image tag used by scripts/run-agent.sh and run-agent.ps1: chessmind-harness
# (set AGENT_IMAGE to override).
RUN mkdir -p \
    /workspace/mcp-servers/storage \
    /workspace/mcp-servers/retrieval \
    /workspace/.agents \
    /workspace/.skills \
    /workspace/.memory/reference \
    /workspace/docs/adr \
    /workspace/eval \
    /workspace/scripts \
    /workspace/schemas \
    /workspace/logs \
    /workspace/tests

# --- Entrypoint ---
# Strips CRLF so the script runs when the repo was checked out on Windows.
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh

# --- Shell quality-of-life for learners ---
RUN echo 'export PS1="ai-course:\w# "' >> /root/.bashrc && \
    echo 'alias ll="ls -alF"' >> /root/.bashrc && \
    echo 'alias la="ls -A"' >> /root/.bashrc && \
    echo 'alias l="ls -CF"' >> /root/.bashrc && \
    echo 'alias python="python3"' >> /root/.bashrc && \
    echo 'alias py="python3"' >> /root/.bashrc && \
    echo 'alias pip="pip3"' >> /root/.bashrc && \
    echo 'alias ports="lsof -i -P -n"' >> /root/.bashrc && \
    echo 'alias mcp-servers="find /workspace/mcp-servers -maxdepth 3 -type f | sort"' >> /root/.bashrc

EXPOSE 8000 5173

ENTRYPOINT ["docker-entrypoint.sh"]

# Default: if a target codebase is mounted (ChessMind's backend/ and frontend/),
# install its dependencies, then open a shell. Without them, just the shell.
CMD ["bash", "-c", "\
    if [ -f backend/pyproject.toml ]; then (cd backend && uv sync); fi; \
    if [ -f frontend/package-lock.json ]; then \
      cd frontend && { [ package-lock.json -nt node_modules/.package-lock.json ] && npm ci; true; }; \
      cd /workspace; \
    fi; \
    exec bash"]
