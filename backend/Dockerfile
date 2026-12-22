FROM python:3.12-slim AS runtime
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
RUN useradd --system --uid 10001 sova
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
USER sova
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers"]

FROM runtime AS test
USER root
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.14.0 && uv sync --locked --no-managed-python
COPY tests ./tests
USER sova
CMD ["/app/.venv/bin/pytest", "-q", "-p", "no:cacheprovider"]

FROM runtime AS app
