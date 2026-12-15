FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Production images install runtime deps only. docker-compose (local dev and
# `make test`) builds with REQUIREMENTS=requirements-dev.txt to add pytest/ruff.
ARG REQUIREMENTS=requirements.txt

# asyncpg / psycopg2-binary ship manylinux wheels, so no compiler is needed.
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r "${REQUIREMENTS}"

COPY . .

# Run as an unprivileged user.
RUN useradd --system --uid 10001 --no-create-home idle
USER idle

EXPOSE 8000

# Production-ish default; docker-compose overrides this with --reload for dev.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
