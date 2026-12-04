# Backend API image: FastAPI + Uvicorn, migrations applied on start (entrypoint.sh).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Unprivileged user that runs the app.
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin appuser

# Dependencies first, so this layer is cached until requirements/constraints change.
# constraints.txt locks every transitive package, so an upstream release cannot change the image.
COPY requirements.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt

# Only what the app needs at runtime (see .dockerignore: no tests, caches, venvs or .env).
COPY --chown=appuser:appuser alembic.ini ./
COPY --chown=appuser:appuser alembic ./alembic
COPY --chown=appuser:appuser app ./app
COPY --chown=appuser:appuser entrypoint.sh ./entrypoint.sh

# Defensive: strip Windows CRLF line endings (a CR in the shebang breaks the script)
# in case the repository was checked out with autocrlf despite .gitattributes.
RUN sed -i 's/\r$//' entrypoint.sh && chmod 0755 entrypoint.sh

USER appuser

EXPOSE 8000

# Python-based check (the slim image has no curl): /health must answer 2xx.
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

ENTRYPOINT ["./entrypoint.sh"]
