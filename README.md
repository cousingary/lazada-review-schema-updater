# Lazada review schema updater

Automated review schema pipeline for Lazada reviews on [Waking Cup](https://wakingcup.com). Fetches marketplace reviews via API, updates per-product JSON-LD schema files, and deploys them to the production server via SFTP.

## Try it

No packages, credentials or network needed:

```bash
cp -r sample /tmp/review-demo
BASE_DIR=/tmp/review-demo SKIP_DEPLOY=true python pipeline.py
python -m unittest discover -s tests
```

The sample adds one new review and ignores one duplicate.

---

## What it does

1. **API Import** — fetches new reviews from marketplace APIs and merges them into per-product JSON-LD files, with deduplication
2. **Aggregate Ratings** — recomputes `aggregateRating` for each product from live review data
3. **Rebuild Master Schema** — consolidates per-product files into a single `product-schema.json`
4. **SFTP Deploy** — pushes updated files to Hostinger via key-authenticated SFTP

Runs daily via cron. Can also be triggered manually or in backfill mode.

---

## Stack

- Python 3.12
- `paramiko` for SFTP deployment
- WooCommerce on Hostinger (deploy target)
- Custom JSON-LD schema system (not WooCommerce native reviews)

---

## Directory structure

```
/home/wcpipeline/
├── pipeline.py           # Orchestrator — runs all four steps in sequence
├── api_importer.py       # Review merge from a local file (production API version is private)
├── sftp_deploy.py        # SFTP deploy via paramiko
├── memory_logger.py      # Second Brain integration — logs run summaries to Supabase
├── .env                  # Credentials and config (never committed)
├── product_schema/       # Per-product JSON-LD files (one per SKU)
├── backups/              # Rolling backups of product_schema/ (last 7 runs)
└── logs/
    └── pipeline.log      # Cron output
```

---

## Setup

### 1. VPS user and directories

```bash
sudo useradd -m -s /bin/bash wcpipeline
sudo mkdir -p /home/wcpipeline/{product_schema,backups,logs}
sudo chown -R wcpipeline:wcpipeline /home/wcpipeline
```

### 2. Python environment

```bash
sudo su wcpipeline
cd /home/wcpipeline
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt
```

### 3. Environment variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
nano .env
```

### 4. SFTP key auth (recommended over password)

Generate a key pair on the VPS:

```bash
ssh-keygen -t ed25519 -f /home/wcpipeline/.ssh/hostinger_key -N ""
```

Add the contents of `hostinger_key.pub` to your Hostinger SSH Keys panel, then set `SFTP_KEY_PATH` in `.env`.

### 5. Deploy pipeline files

```bash
scp pipeline.py api_importer.py sftp_deploy.py memory_logger.py requirements.txt your_user@YOUR_VPS_IP:/home/wcpipeline/
scp -r product_schema/ your_user@YOUR_VPS_IP:/home/wcpipeline/
```

---

## Running

```bash
# Standard run
cd /home/wcpipeline && venv/bin/python pipeline.py

# Dry run (no files written, no upload)
DRY_RUN=true venv/bin/python pipeline.py

# Backfill from a date
BACKFILL_SINCE=2025-01-01 venv/bin/python pipeline.py

# Skip deploy (import and rebuild only)
SKIP_DEPLOY=true venv/bin/python pipeline.py
```

---

## Cron

Runs daily at 10:33 Bangkok time (03:33 UTC):

```
33 3 * * * cd /home/wcpipeline && venv/bin/python pipeline.py >> /home/wcpipeline/logs/pipeline.log 2>&1
```

---

## Environment variables

See `.env.example` for the full list. Required variables:

| Variable | Description |
|---|---|
| `LAZADA_APP_KEY` | Lazada Open Platform app key |
| `LAZADA_APP_SECRET` | Lazada Open Platform app secret |
| `LAZADA_ACCESS_TOKEN` | Lazada seller access token |
| `SFTP_HOST` | Hostinger server IP |
| `SFTP_PORT` | SSH port (Hostinger default: 65002) |
| `SFTP_USER` | Hostinger SSH username |
| `SFTP_REMOTE_DIR` | Absolute path of the web root on the server |
| `SFTP_KEY_PATH` | Path to private key file |
| `SUPABASE_URL` | Supabase project URL (for Second Brain logging) |
| `SUPABASE_SERVICE_KEY` | Supabase service role key (for Second Brain logging) |
| `OPENAI_API_KEY` | OpenAI API key (for Second Brain embeddings) |

---

## Note on api_importer.py

The production importer makes authenticated Lazada API calls and is private. The version here has the same `run_import()` interface and merges reviews from a local JSON file, so the rest of the pipeline can be run and tested without credentials.

To adapt it, replace `run_import()` with your own importer that returns:

```python
{
    "processed": int,   # number of products processed
    "new_reviews": int, # number of new reviews added
    "skipped": list     # product IDs that failed or were skipped
}
```

A run that skips a product or fails an upload exits with status 1, so a scheduler can raise an alert.

The live system has since moved on from this code: it refreshes its own API tokens and deploys over FTPS.

---

## License

Private. Not licensed for reuse.
