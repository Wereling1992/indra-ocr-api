# Indra OCR API - Official Python indra-ocr + FastAPI
#
# Docker Hub: https://hub.docker.com/r/wereling1992/indra-ocr-api
#
# Build:
#   docker build -t wereling1992/indra-ocr-api:1.1.0 .
#   docker tag  wereling1992/indra-ocr-api:1.1.0 wereling1992/indra-ocr-api:latest
#
# Run:
#   docker run -d -p 8000:8000 wereling1992/indra-ocr-api:latest
#
# Push:
#   docker push wereling1992/indra-ocr-api:1.1.0
#   docker push wereling1992/indra-ocr-api:latest

FROM python:3.12-slim

# System deps for onnxruntime / opencv-python-headless.
# opencv-headless ships no GUI, so libgl1 is not needed; libgomp1 is onnxruntime's
# OpenMP runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (better layer caching).
# requirements.lock.txt pins the whole resolved set for a reproducible build.
COPY requirements.txt requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt

# Non-root user first, so the model cache lands once, directly in the runtime path.
RUN useradd -m -u 1000 appuser \
    && mkdir -p /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /home/appuser /app

ENV HOME=/home/appuser \
    HF_HOME=/home/appuser/.cache/huggingface

USER appuser

# Pre-download models during build so container starts instantly
# (models go to HF_HOME, i.e. /home/appuser/.cache/huggingface)
RUN python -c "import indra_ocr; indra_ocr.load(threads=1); print('Models cached successfully')"

# App code
COPY --chown=appuser:appuser server.py .

ENV INDRA_THREADS=4
ENV MAX_UPLOAD_MB=20
ENV MAX_PAGES=50
ENV PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

# Single worker is recommended (ONNX Runtime + shared model)
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
