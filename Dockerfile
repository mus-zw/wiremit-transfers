FROM python:3.12-slim

# Don't write .pyc files; print logs straight away.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTEST_ADDOPTS="-p no:cacheprovider"

WORKDIR /app

# Install dependencies first so this layer is cached when only code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# schema.sql is needed by the tests (conftest applies it to wiremit_test).
COPY schema.sql .
COPY app/ app/
COPY tests/ tests/

# Run as an unprivileged user, not root.
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
