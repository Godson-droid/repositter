# RepoSitter hosted classify / quorum / chat service.
# Provider keys are runtime environment variables only
# (CORTENSOR_API_KEY, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY);
# none is baked in.
# With no key set the service runs in clearly labelled demo mode.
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
# one hosted URL is the whole judge path. Build the dashboard first
# (cd web && npm run build) so dist matches the committed source.
COPY repositter/ ./repositter/
COPY scripts/classify_server.py ./scripts/classify_server.py
COPY web/dist/ ./web/dist/

RUN useradd --create-home --uid 10001 repositter \
    && chown -R repositter:repositter /app
USER repositter

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','10000')+'/health', timeout=4)"

CMD ["python", "scripts/classify_server.py"]
