# Indra OCR API

將圖片同 PDF 轉做 Markdown、純文字或結構化 JSON，由 Datalab 官方 [indra-ocr](https://github.com/datalab-to/indra) 模型驅動，外面包一個細細嘅 FastAPI 服務。只用 CPU 都跑得。

[![Docker Pulls](https://img.shields.io/docker/pulls/wereling1992/indra-ocr-api)](https://hub.docker.com/r/wereling1992/indra-ocr-api)
[![License](https://img.shields.io/github/license/Wereling1992/indra-ocr-api.svg)](LICENSE)

- **資料來源：** 你上傳嘅檔案留喺自己嘅伺服器；模型喺 container 內本機運行，處理請求期間唔會呼叫任何雲端服務
- **運行方式：** 獨立 Docker container，只用 CPU，模型已經打包入 image

English documentation: [README.md](README.md).

## 功能

- **官方引擎：** 直接包官方 Python `indra-ocr` 套件，唔係自己重寫。
- **圖片同 PDF：** 收 PNG、JPG、WebP、BMP、TIFF 同 PDF。
- **三種輸出：** Markdown、純文字，或者連線框、信心分數同版面區塊都齊嘅完整 JSON。
- **先用文字層：** `auto` 模式會先用 PDF 文字層（可靠嘅時候），唔夠先至真係做 OCR。
- **即時起動：** 模型喺 build image 時已經下載同 cache 好，起 container 唔使再等下載。
- **純 CPU：** 唔使 GPU，執行緒數量可以自己調。
- **健康檢查：** 長時間 OCR 期間 `/health` 照樣答得到，image 本身亦內置 Docker healthcheck。
- **唔怕冇副檔名：** 冇副檔名嘅檔案都收，因為除咗檔名，仲會睇檔案位元組同 `Content-Type` 標頭。

## 安裝

### Docker（推薦）

1. 確認 Docker 已安裝並運行緊。
2. 起 container：

   ```bash
   docker run -d \
     --name indra-ocr-api \
     -p 8000:8000 \
     --restart unless-stopped \
     wereling1992/indra-ocr-api:latest
   ```

3. 確認仲生：`curl http://localhost:8000/health`（模型載入好之後會回 `"status": "ok"`）。
4. 開互動式 API 文件 `http://localhost:8000/docs`，或者即刻送個檔案試吓：

   ```bash
   curl -F "file=@image.png" -F "format=md" http://localhost:8000/ocr
   curl -F "file=@document.pdf" -F "format=json" http://localhost:8000/ocr
   ```

5. 可選：起 container 時加 `-e INDRA_THREADS=8` 俾佢多啲 CPU 算力。
6. 要停或者刪：`docker stop indra-ocr-api && docker rm indra-ocr-api`。

已發佈嘅 image 同時支援 `linux/amd64` 同 `linux/arm64`。

### Docker Compose

repo 入面嘅 `docker-compose.yml` 係即用範例：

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

用 `docker compose up --build -d` 跑。呢個 compose 檔會將 container 限制喺 2 GB 記憶體同 4 個 CPU。

### 資源需求

|            | RAM        | CPU        |
|------------|------------|------------|
| 最低       | 1.5–2 GB   | 2 核       |
| 建議       | 2–4 GB     | 2–4 核     |

## 設定

所有設定都係環境變數。

| 變數            | 預設    | 說明                                                                        |
|-----------------|---------|-----------------------------------------------------------------------------|
| `INDRA_THREADS` | `4`     | OCR 用嘅 ONNX Runtime 執行緒數                                              |
| `MAX_UPLOAD_MB` | `20`    | 最多收幾 MB，超過就回 `413`                                                  |
| `MAX_PAGES`     | `50`    | 多頁 PDF 嘅預設頁數上限，請求冇寫 `max_pages` 時都會用呢個值                |
| `PORT`          | `8000`  | 直接跑 `server.py` 時用嘅埠；image 嘅指令一律服務 `8000`                     |

OCR 一次只處理一個 job，因為載入嘅模型係共用嘅；但期間 `/health` 照樣答得到。

## API

### 端點

| 方法   | 路徑         | 說明                                                  |
|--------|--------------|-------------------------------------------------------|
| GET    | `/health`    | 服務狀態（`ok` 或 `loading`）、執行緒數、引擎版本      |
| POST   | `/ocr`       | 上傳圖片或 PDF，攞返抽出嘅文字                          |
| POST   | `/ocr/image` | 只收圖片嘅捷徑；固定用 `mode=ocr` 同 `max_pages=1`       |

### `POST /ocr`

multipart 表單欄位：

| 欄位        | 預設     | 說明                                                                                          |
|-------------|----------|-----------------------------------------------------------------------------------------------|
| `file`      | 必填     | 圖片（PNG、JPG、WebP、BMP、TIFF）或 PDF                                                       |
| `format`    | `md`     | `md` 出 Markdown、`text` 出純文字、`json` 出完整細節                                          |
| `mode`      | `auto`   | `auto` 文字層可靠就用文字層、`ocr` 一律讀像素、`text` 只用文字層                              |
| `max_pages` | `50`     | 多頁 PDF 嘅頁數上限；冇寫就跟 `MAX_PAGES`                                                      |

每版結果會帶 `page`、`source`、`text`、`markdown`、`rotation`、`skew`、`timings`，另外有 `lines`（`box`、`text`、`conf`）同 `blocks`（`label`、`bbox`、`text`）。用 `format=md` 會抽走線同區塊細節，用 `format=text` 連 Markdown 都抽走，用 `format=json` 就全部保留。

狀態碼：模型仲載入緊係 `503`、檔案太大係 `413`、唔支援嘅檔案類型係 `400`、OCR 本身失敗係 `500`。

### 請求範例

```bash
curl -F "file=@invoice.pdf" \
  -F "format=md" \
  -F "mode=auto" \
  http://localhost:8000/ocr
```

## 故障排除

- **`{"status":"loading"}` 或 `503 Model not ready yet`：** 模型仲載入緊；等幾秒再試，如果一直唔好就用 `docker logs indra-ocr-api` 睇 log。
- **`413 File too large`：** 檔案大過 `MAX_UPLOAD_MB`（預設 20 MB）；加大個變數或者拆細份文件。
- **`400 Unsupported or unknown file type`：** 只收 PNG、JPG、WebP、BMP、TIFF 同 PDF；回覆會列出可收嘅類型。
- **`400 Use /ocr for PDF files`：** 你叫咗 `/ocr/image`，佢只收圖片；PDF 請送去 `/ocr`。
- **container 報 unhealthy：** healthcheck 有 40 秒起動寬限；如果仲係唔得，確認埠映射（`-p 8000:8000`）同睇 `docker logs indra-ocr-api`。
- **細機唔夠記憶體：** 降低 `INDRA_THREADS`（由 2 開始試幾好），並保留一個記憶體上限。
- **`500 OCR failed`：** 引擎拒收咗個檔案；回覆會帶原因，container log 有完整 trace。

## 由原始碼建置

唔用 Docker，本機跑：

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn server:app --port 8000
```

Docker build：

```bash
docker build -t indra-ocr-api .
docker run -p 8000:8000 indra-ocr-api
```

`requirements.lock.txt` 釘實成組相依套件，令 build 可重現；Dockerfile 會用非 root 用戶 `appuser` 預先下載模型，所以 cache 放喺 `/home/appuser/.cache/huggingface`。

## 授權

- **程式碼：** Apache-2.0。見 [LICENSE](LICENSE)。
- **模型權重：** 修改版 [OpenRAIL-M](https://huggingface.co/datalab-to/indra-ocr)。

> 研究、個人使用，以及資金／收入低於 2,000 萬美元嘅機構可以免費使用。超出上述條款嘅商業用途需要向 Datalab 購買授權。

## 鳴謝

- [datalab-to/indra](https://github.com/datalab-to/indra) – 官方 Indra OCR
- FastAPI + Uvicorn
