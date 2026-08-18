# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A FastAPI service that wraps an XGBoost classifier for e-commerce product recommendations, plus a self-triggering LLM pipeline that scrapes and imports similar products when a signal fires. This repo is one piece of a larger system: it talks to an external Spring Boot + MongoDB backend running on `localhost:8089` (not part of this repo), and a static HTML/JS dashboard in `Frontend/` consumes that Spring Boot API directly (not this Python API).

There is no git repo initialized here, no README, and no automated test suite — `llm_scraper/test_connector.py` and `insert_products.py` are standalone manual scripts, not pytest tests.

## Running the API

```bash
venv\Scripts\activate
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

`--host 0.0.0.0` is required whenever the Expo mobile app (`mobile/`) is used from a phone: the app calls the PC's LAN IP on port 8001, and the default 127.0.0.1 binding makes the ML API unreachable from the device (the Validation screen then falls back to demo data). An inbound Windows-firewall rule "API ML XGBoost (port 8001)" already allows TCP 8001.

Requires `GROQ_API_KEY` set in the environment before the process starts — `llm_scraper/query_generator.py` and `llm_parser.py`/`llm_ranker.py` raise on import if it's missing, since the client is constructed at module load time, not per-request.

Manual verification scripts (require the Spring Boot backend running on `localhost:8089`):
```bash
python llm_scraper/test_connector.py   # end-to-end create/get/delete against Spring Boot
python insert_products.py              # bulk-seeds sample products into Spring Boot/MongoDB
```

## Architecture

### Request flow
`app/main.py` mounts `app/routes/predict.py` under `/api/v1`. `POST /predict` (and `/predict/batch`) validate input against `ProductInput` (app/schemas.py), then call `app/model.py:predict()`.

`model.py` loads the trained artifacts once at import time from `models/`:
- `xgboost_model.json` — the XGBClassifier
- `label_encoderss.pkl` — encoders for the two categorical features (`category_enc`, `season_enc`)
- `target_encoderr.pkl` — decodes the predicted class index back to a label

`FEATURE_ORDER` in model.py is the exact column order the model was trained on — input dicts are reindexed to this order before inference, and unseen categorical values silently fall back to the encoder's first known class rather than erroring.

The prediction is one of three labels: `HIGH_SALES_GROWTH`, `INCREASE_STOCK`, `PUT_ON_PROMOTION`.

### The HIGH_SALES_GROWTH side effect

This is the part most likely to surprise you: when a prediction resolves to `HIGH_SALES_GROWTH`, `predict.py` spawns a **daemon thread** (fire-and-forget, no error surfacing to the HTTP response) that runs `llm_scraper.orchestrator.run_llm_scraper`. The API response returns immediately regardless of what that thread does.

The pipeline, in `llm_scraper/`, runs 5 stages in strict sequence (see `orchestrator.py`):
1. **`query_generator.py`** — Groq (`llama-3.3-70b-versatile`) turns the triggering product into search queries per target site
2. **`scraper.py`** — DDGS (DuckDuckGo) text search per site, filtered post-hoc by domain (no direct site scraping/API use)
3. **`llm_parser.py`** — Groq cleans/structures raw scrape results and filters to `is_similar` matches, deduped by name prefix
4. **`llm_ranker.py`** — Groq scores each candidate 0–100 across four weighted criteria and assigns `AJOUTER_CATALOGUE` / `SURVEILLER` / `IGNORER`
5. **`erp_connector.py`** — routes each ranked product by score:
   - `>= 85` → `POST` directly to Spring Boot `/api/products`; on connection failure, falls back to the pending log instead of dropping it
   - `60–84` → appended to `pending_validations.json` (append-only JSON-lines log) for manual review
   - `< 60` → dropped

All four Groq calls (query gen, parse, rank) use the same brittle contract: prompt the model to return raw JSON, then strip ```json fences before `json.loads`. There's no schema validation or retry — a malformed LLM response raises unhandled inside the daemon thread and is only visible in server logs, never in the API response.

`erp_connector.py:map_to_product_dto` is the field-mapping boundary between the scraper's product shape and Spring Boot's `Product` model (camelCase field names like `unitPrice`, `categoryEnc`) — check both sides when adding fields.

### Frontend

`Frontend/*.html/js/css` is a vanilla dashboard (no build step, no framework) that talks to Spring Boot on `localhost:8089` directly — it does not call this repo's FastAPI service. `dashboard_xgboost.html` at the repo root is a separate standalone dashboard file.
