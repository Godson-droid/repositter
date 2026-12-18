# RepoSitter hosted classify / quorum / chat service.
# Provider keys are runtime environment variables only
# (CORTENSOR_API_KEY, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY);
# none is baked in.
# With no key set the service runs in clearly labelled demo mode.
#
# Multi stage: web/dist is not committed, so the dashboard is built
# from committed source in the Node stage and copied into the Python
# runtime. A clean checkout therefore builds with no local prebuild.

FROM node:22-slim AS web-build

WORKDIR /build/web

# Install from the committed lockfile first so this layer caches.
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY web/ ./
# Build from the committed src/data.json. The data regeneration step
# (scripts/build-data.mjs) reads run artifacts from the repo root and
# is a local publish step; running it here without those artifacts
# would degrade the dashboard data, so tsc and vite run directly.
RUN rm -rf dist node_modules/.vite \
    && npx tsc -b \
    && npx vite build

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=10000

WORKDIR /app

COPY requirements-hosted.txt ./
RUN pip install --no-cache-dir -r requirements-hosted.txt

# Only the service code and the built dashboard ship: no runs, docs or
# local state. The service serves web/dist same origin with the API, so
# one hosted URL is the whole judge path.
COPY repositter/ ./repositter/
COPY scripts/classify_server.py ./scripts/classify_server.py
COPY --from=web-build /build/web/dist/ ./web/dist/

RUN useradd --create-home --uid 10001 repositter \
    && chown -R repositter:repositter /app
USER repositter

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','10000')+'/health', timeout=4)"

CMD ["python", "scripts/classify_server.py"]
