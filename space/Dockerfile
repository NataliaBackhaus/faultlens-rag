FROM python:3.11-slim

RUN apt-get update && apt-get install -y supervisor && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --no-dev --frozen

# Pre-download embedding models so cold start is faster
RUN uv run python -c "from fastembed import TextEmbedding, SparseTextEmbedding; \
    TextEmbedding('BAAI/bge-base-en-v1.5'); \
    SparseTextEmbedding('Qdrant/bm25')"

COPY . .

RUN chmod +x space/startup.sh

# HF Spaces expose port 7860
EXPOSE 7860

ENV SPACE_MODE=1

CMD ["bash", "space/startup.sh"]
