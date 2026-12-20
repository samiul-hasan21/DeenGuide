# DeenGuide API server.  Build:  docker build -t deenguide .
# Run:  docker run -p 8000:8000 -v deenguide-data:/data --env-file .env deenguide
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf \
    STORAGE_DIR=/data
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
ENV EMBEDDING_MODEL=${EMBEDDING_MODEL}

WORKDIR /app

# CPU-only PyTorch: the default wheel drags in ~2 GB of CUDA libraries a normal server can't use.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements-server.txt .
RUN pip install -r requirements-server.txt

# Bake the embedding model into the image so start-up never has to download it.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${EMBEDDING_MODEL}')"

COPY . .

# Build the search index (ChromaDB) at BUILD time, into a seed folder. No API keys are needed for this step.
RUN STORAGE_DIR=/opt/seed python -m scripts.ingest_data \
 && cat /proc/sys/kernel/random/uuid > /opt/seed/.build-id

RUN sed -i "s/\r$//" docker-entrypoint.sh && chmod +x docker-entrypoint.sh
EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
