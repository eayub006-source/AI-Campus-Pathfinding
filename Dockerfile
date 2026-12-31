# =============================================================================
# AI-Campus-Pathfinding — container image
# =============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Deployed-commit identifier (see config.runtime_commit_label). The build context
# excludes .git (see .dockerignore), so pass it explicitly, e.g.:
#   docker build --build-arg APP_GIT_SHA=$(git rev-parse HEAD) .
ARG APP_GIT_SHA=""
ENV APP_GIT_SHA=$APP_GIT_SHA

WORKDIR /app

# Install dependencies first for better layer caching.
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Application source
COPY . .

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

CMD ["streamlit", "run", "app.py", \
     "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
