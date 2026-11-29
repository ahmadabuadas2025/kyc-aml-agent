# API image. Build: docker build -t kyc-aml-api .
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# 1) dependencies first (cached layer while only code changes)
COPY pyproject.toml README.md ./
COPY src/kyc_aml/__init__.py src/kyc_aml/__init__.py
RUN pip install -e .

# 2) application code and data it reads at runtime
COPY src ./src
COPY configs ./configs
COPY data ./data
COPY docs ./docs
COPY evals ./evals
COPY scripts ./scripts

# Optional: bake the embedding model into the image (no download at runtime)
ARG PRELOAD_EMBEDDINGS=false
RUN if [ "$PRELOAD_EMBEDDINGS" = "true" ]; then python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5')"; fi

# run as a non-root user (least privilege)
RUN useradd --create-home app && mkdir -p /app/reports && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "kyc_aml.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
