# Indra OCR API

Turn images and PDFs into Markdown, plain text, or structured JSON, powered by the official [indra-ocr](https://github.com/datalab-to/indra) model from Datalab and served by a small FastAPI app. Runs on CPU only.

[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/indra-ocr-api)](https://hub.docker.com/r/wereling1992/indra-ocr-api)
[![License](https://img.shields.io/github/license/Wereling1992/indra-ocr-api.svg)](LICENSE)

- **Data source:** the files you upload stay on your own server; the model runs locally inside the container and no cloud service is called while a request is handled
- **Runs as:** a standalone Docker container on CPU only, with the model already baked into the image

Documentation is also available in [繁體中文](README.zh-HK.md).

## Features

- **Official engine:** wraps the official Python `indra-ocr` package instead of reimplementing it.
- **Images and PDFs:** PNG, JPG, WebP, BMP, TIFF and PDF input.
- **Three output shapes:** Markdown, plain text, or full JSON with line boxes, confidence score and layout blocks.
- **Text layer first:** `auto` mode reads the PDF text layer when it is reliable and falls back to OCR only when needed.
- **Instant start:** the models are downloaded and cached during the image build, so starting the container needs no extra download.
- **CPU only:** no GPU required, and the thread count is adjustable.
- **Health endpoint:** `/health` keeps answering while a long job runs, and the image ships a Docker healthcheck.
- **Forgiving uploads:** files with no extension still work, because the type is also checked from the bytes and the `Content-Type` header.

## Installation

### Docker (Recommended)

1. Make sure Docker is installed and running.
2. Start the container:

   ```bash
   docker run -d \
     --name indra-ocr-api \
     -p 8000:8000 \
     --restart unless-stopped \
     wereling1992/indra-ocr-api:latest
   ```

3. Confirm it is alive: `curl http://localhost:8000/health` (it reports `"status": "ok"` once the model is loaded).
4. Open the interactive API docs at `http://localhost:8000/docs`, or send a file straight away:

   ```bash
   curl -F "file=@image.png" -F "format=md" http://localhost:8000/ocr
   curl -F "file=@document.pdf" -F "format=json" http://localhost:8000/ocr
   ```

5. Optional: give it more CPU power with `-e INDRA_THREADS=8` when starting the container.
6. To stop or remove it: `docker stop indra-ocr-api && docker rm indra-ocr-api`.

The published image covers both `linux/amd64` and `linux/arm64`.

### Docker Compose

`docker-compose.yml` in the repository is a ready-to-use example:

```yaml
services:
  indra-ocr:
    build: .
    image: indra-ocr-api:1.1.0
    container_name: indra-ocr-api
    ports:
      - "8000:8000"
    environment:
      - INDRA_THREADS=4
      - MAX_UPLOAD_MB=20
      - MAX_PAGES=50
      - PORT=8000
    volumes:
      - hf-cache:/home/appuser/.cache/huggingface
    restart: unless-stopped
    deploy:
      resources:
        limits:
          cpus: "4.0"
          memory: 2G
        reservations:
          memory: 1G
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s

volumes:
  hf-cache:
```

Run it with `docker compose up --build -d`. The compose file caps the container at 2 GB memory and 4 CPUs.

### Resource Requirements

|            | RAM        | CPU        |
|------------|------------|------------|
| Minimum    | 1.5–2 GB   | 2 cores    |
| Recommended| 2–4 GB     | 2–4 cores  |

## Configuration

All settings are environment variables.

| Variable        | Default | Description                                                                                          |
|-----------------|---------|------------------------------------------------------------------------------------------------------|
| `INDRA_THREADS` | `4`     | ONNX Runtime threads used for OCR                                                                     |
| `MAX_UPLOAD_MB` | `20`    | Largest accepted upload in MB; anything bigger is rejected with `413`                                 |
| `MAX_PAGES`     | `50`    | Default page limit for multi-page PDFs, also used when a request omits `max_pages`                    |
| `PORT`          | `8000`  | Port used when `server.py` is started directly; the image's command always serves on `8000`            |

OCR work is handled one job at a time, because the loaded model is shared, while `/health` keeps responding in the meantime.

## API

### Endpoints

| Method | Path         | Description                                                     |
|--------|--------------|-----------------------------------------------------------------|
| GET    | `/health`    | Service status (`ok` or `loading`), thread count, engine version |
| POST   | `/ocr`       | Upload an image or a PDF and get the extracted text              |
| POST   | `/ocr/image` | Image-only shortcut; always forces `mode=ocr` and `max_pages=1`  |

### `POST /ocr`

Multipart form fields:

| Field       | Default  | Description                                                          |
|-------------|----------|----------------------------------------------------------------------|
| `file`      | required | Image (PNG, JPG, WebP, BMP, TIFF) or PDF                              |
| `format`    | `md`     | `md` for Markdown, `text` for plain text, `json` for full detail      |
| `mode`      | `auto`   | `auto` uses the PDF text layer when reliable, `ocr` always reads the pixels, `text` reads the text layer only |
| `max_pages` | `50`     | Page limit for multi-page PDFs; follows `MAX_PAGES` when omitted      |

Each returned page carries `page`, `source`, `text`, `markdown`, `rotation`, `skew`, `timings`, plus `lines` (`box`, `text`, `conf`) and `blocks` (`label`, `bbox`, `text`). With `format=md` the line and block detail is dropped, with `format=text` the Markdown is dropped as well, and `format=json` keeps everything.

Statuses: `503` while the model is still loading, `413` when the upload is too large, `400` for an unsupported file type, `500` when OCR itself fails.

### Example Request

```bash
curl -F "file=@invoice.pdf" \
  -F "format=md" \
  -F "mode=auto" \
  http://localhost:8000/ocr
```

## Troubleshooting

- **`{"status":"loading"}` or `503 Model not ready yet`:** the model is still loading; wait a few seconds and retry, and check `docker logs indra-ocr-api` if it does not settle.
- **`413 File too large`:** the upload is bigger than `MAX_UPLOAD_MB` (20 MB by default); raise the variable or split the document.
- **`400 Unsupported or unknown file type`:** only PNG, JPG, WebP, BMP, TIFF and PDF are accepted; the reply lists the allowed set.
- **`400 Use /ocr for PDF files`:** you called `/ocr/image`, which is images only; send PDFs to `/ocr`.
- **Container reported unhealthy:** the healthcheck allows a 40 second start period; if it still fails, confirm the port mapping (`-p 8000:8000`) and read `docker logs indra-ocr-api`.
- **Out of memory on a small machine:** lower `INDRA_THREADS` (2 is a good start) and keep the compose 2 GB memory cap in place.
- **`500 OCR failed`:** the engine rejected the file; the reply carries the reason, and the container logs show the full trace.

## Building from Source

Local run without Docker:

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn server:app --port 8000
```

Docker build:

```bash
docker build -t indra-ocr-api .
docker run -p 8000:8000 indra-ocr-api
```

`requirements.lock.txt` pins the full dependency set for a reproducible build, and the Dockerfile pre-downloads the models as the non-root `appuser`, so the cache lives under `/home/appuser/.cache/huggingface`.

## License

- **Code:** Apache-2.0. See [LICENSE](LICENSE).
- **Model weights:** modified [OpenRAIL-M](https://huggingface.co/datalab-to/indra-ocr).

> Free for research, personal use, and organizations under $20M funding or revenue. Commercial use beyond those terms requires a paid license from Datalab.

## Credits

- [datalab-to/indra](https://github.com/datalab-to/indra) – official Indra OCR
- FastAPI + Uvicorn
