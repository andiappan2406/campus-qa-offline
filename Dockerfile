FROM python:3.13-slim AS builder
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
ENV PYTHONPATH=/install/lib/python3.13/site-packages \
    FASTEMBED_CACHE_PATH=/app/model-cache
COPY app app
RUN python -c 'from fastembed import TextEmbedding; TextEmbedding(model_name="BAAI/bge-small-en-v1.5", threads=4)'
RUN mkdir -p /app/models && curl --fail --location --retry 3 \
    https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/dd26da440ef0330c47919d1ecae0966d24022222/qwen2.5-1.5b-instruct-q4_k_m.gguf \
    --output /app/models/answer.gguf

FROM python:3.13-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /install /usr/local
COPY --from=builder /app /app
ENV HF_HUB_OFFLINE=1 FASTEMBED_CACHE_PATH=/app/model-cache \
    LOCAL_GGUF_MODEL_PATH=/app/models/answer.gguf \
    PYTHONDONTWRITEBYTECODE=1
EXPOSE 9000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9000"]
