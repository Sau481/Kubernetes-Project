# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system certificates
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Install backend dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source, config and assets
COPY src ./src
COPY backend ./backend
COPY data ./data
COPY alembic ./alembic
COPY alembic.ini ./alembic.ini
COPY frontend ./frontend

EXPOSE 8000

CMD ["python", "backend/main.py"]

