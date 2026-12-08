FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml rules.yaml alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY client ./client
COPY scripts ./scripts

RUN pip install --no-cache-dir -e .
