# 1. Build the React app
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2. Run the Python app, which also serves the React app
FROM python:3.13-slim
RUN useradd --create-home app
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1 FASTEMBED_CACHE_PATH=/app/models OMP_NUM_THREADS=1
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Download the text-matching models now, so the site starts faster
RUN python -c "from fastembed import TextEmbedding, SparseTextEmbedding; TextEmbedding('sentence-transformers/all-MiniLM-L6-v2'); SparseTextEmbedding('Qdrant/bm25')"
COPY backend/ ./
COPY --from=web /web/dist /app/frontend/dist
RUN mkdir -p data && chown -R app:app /app
USER app
CMD ["sh", "-c", "python -m uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
