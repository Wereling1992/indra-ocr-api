# Indra OCR API

Turn images and PDFs into Markdown, plain text, or structured JSON, powered by the official [indra-ocr](https://github.com/datalab-to/indra) model from Datalab and served by a small FastAPI app. Runs on CPU only.

This is the Docker Hub copy of the repository README. Source, issues and the full documentation live at [github.com/Wereling1992/indra-ocr-api](https://github.com/Wereling1992/indra-ocr-api).

## Tags

| Tag      | Notes                                                                 |
|----------|-----------------------------------------------------------------------|
| `latest` | Currently points to `1.1.0`, the same image as the versioned tag       |
| `1.1.0`  | Versioned release, published for `linux/amd64` and `linux/arm64`       |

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

The image carries the model already, so there is no volume to mount.

## Resource Requirements

|            | RAM        | CPU        |
|------------|------------|------------|
| Minimum    | 1.5–2 GB   | 2 cores    |
| Recommended| 2–4 GB     | 2–4 cores  |

## Configuration

All settings are environment variables, passed with `-e`:

| Variable        | Default | Description                                                                               |
|-----------------|---------|-------------------------------------------------------------------------------------------|
| `INDRA_THREADS` | `4`     | ONNX Runtime threads used for OCR                                                          |
| `MAX_UPLOAD_MB` | `20`    | Largest accepted upload in MB; anything bigger is rejected with `413`                      |
| `MAX_PAGES`     | `50`    | Default page limit for multi-page PDFs, also used when a request omits `max_pages`         |
| `PORT`          | `8000`  | Port used when `server.py` is started directly; the image's command always serves on `8000` |

OCR work is handled one job at a time, because the loaded model is shared, while `/health` keeps responding in the meantime.

## API

### Endpoints

| Method | Path         | Description                                                      |
|--------|--------------|------------------------------------------------------------------|
| GET    | `/health`    | Service status (`ok` or `loading`), thread count, engine version  |
| POST   | `/ocr`       | Upload an image or a PDF and get the extracted text               |
| POST   | `/ocr/image` | Image-only shortcut; always forces `mode=ocr` and `max_pages=1`   |

### `POST /ocr`

Multipart form fields:

| Field       | Default  | Description                                                                                              |
|-------------|----------|----------------------------------------------------------------------------------------------------------|
| `file`      | required | Image (PNG, JPG, WebP, BMP, TIFF) or PDF                                                                  |
| `format`    | `md`     | `md` for Markdown, `text` for plain text, `json` for full detail                                          |
| `mode`      | `auto`   | `auto` uses the PDF text layer when reliable, `ocr` always reads the pixels, `text` reads the text layer only |
| `max_pages` | `50`     | Page limit for multi-page PDFs; follows `MAX_PAGES` when omitted                                           |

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
- **Out of memory on a small machine:** lower `INDRA_THREADS` (2 is a good start) and keep a memory cap in place.
- **`500 OCR failed`:** the engine rejected the file; the reply carries the reason, and the container logs show the full trace.

## License

- **Code:** Apache-2.0. See [LICENSE](https://github.com/Wereling1992/indra-ocr-api/blob/main/LICENSE).
- **Model weights:** modified [OpenRAIL-M](https://huggingface.co/datalab-to/indra-ocr).

> Free for research, personal use, and organizations under $20M funding or revenue. Commercial use beyond those terms requires a paid license from Datalab.

## Credits

- [datalab-to/indra](https://github.com/datalab-to/indra) – official Indra OCR
- FastAPI + Uvicorn
