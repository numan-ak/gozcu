# Prompt injection detection service (FR-27, NFR-09)
#
#   python -m service.export                         # once: writes models/service/
#   docker build -t pidetect .
#   docker run --rm -p 8000:8000 pidetect             # -> http://localhost:8000/docs
#
# Optional: -e PIDETECT_THRESHOLD=0.9 (stricter), -e PIDETECT_MAX_CHARS=8000,
#           -e PIDETECT_NORMALISE=0 (no Unicode / leetspeak normalisation, D-014)

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src:/app \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    PIDETECT_MODEL_DIR=/app/models/service

WORKDIR /app

# CPU-only PyTorch keeps the image ~1.5 GB instead of ~5 GB with CUDA libraries
RUN pip install --no-cache-dir torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
COPY requirements-service.txt .
RUN pip install --no-cache-dir -r requirements-service.txt

COPY src/ src/
COPY service/ service/
COPY models/service/ models/service/

RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

CMD ["python", "-m", "service", "--host", "0.0.0.0", "--port", "8000"]
