# Production-ready local Backend Dockerfile for PigFarm AI MLOps
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# System runtime libraries required by OpenCV headless/GUI bindings and healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for container hardening
RUN groupadd -r -g 10001 appgroup && useradd -r -u 10001 -g appgroup -m -d /app appuser

WORKDIR /app

# Install Python dependencies first for efficient layer caching
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy only required application source code (datasets/weights/dbs/secrets excluded via .dockerignore)
COPY alembic.ini ./alembic.ini
COPY backend ./backend
COPY database ./database
COPY ai_engine ./ai_engine
COPY computer_vision ./computer_vision
COPY mlops ./mlops
COPY datasets/reports ./datasets/reports
COPY datasets/sources ./datasets/sources
COPY datasets/dataset_manifest.csv ./datasets/dataset_manifest.csv

# Ensure writable runtime directories exist and belong to appuser
RUN mkdir -p /app/logs /app/uploads/images /app/uploads/videos /app/uploads/processed /app/uploads/reports \
    /app/ai_engine/artifacts /app/computer_vision/weights /app/artifacts /app/database_data \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=20s --timeout=5s --start-period=25s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

# Run Alembic migrations safely against the persistent DB path, then start FastAPI
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
