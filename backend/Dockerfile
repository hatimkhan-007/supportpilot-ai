# SupportPilot AI API
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Unprivileged user; /data holds uploads and the vector store (mount a volume there).
RUN useradd --create-home --uid 10001 app && mkdir -p /data && chown app:app /data

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER app
ENV UPLOAD_DIR=/data/uploads \
    VECTOR_STORE_PATH=/data/chroma_db

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"

# One worker on purpose: rate limiting is in memory and the embedded ChromaDB
# supports a single API process. --no-access-log because uvicorn's own access log
# prints full URLs (query strings, ids); the app logs safe request lines itself.
# Migrations run automatically at start-up (AUTO_MIGRATE=true).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
