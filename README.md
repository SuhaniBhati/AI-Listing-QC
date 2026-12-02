# AI Product Listing QC Agent

Full-stack quality-control system for e-commerce product listings. Checks AI-generated Markdown listings against seller specification sheets (`spec_sheet.json`), marketplace content policies (`content_policy.md`), and machine-readable listing rules (`listing_rules.yaml`). Every finding is backed by independently verified evidence and routed through conservative human-in-the-loop publishing gates.

> **Deep-Dive Documentation**: See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the complete module-by-module walkthrough, sequence diagrams, and interview Q&A, and [`docs/eval_results.json`](docs/eval_results.json) for raw evaluation output.

---

## A. Setup & Run Steps

### 1. Docker Compose (Full Stack: PostgreSQL + FastAPI + React)

No secrets are committed. Copy the placeholder environment file and start all three services:

```bash
# macOS / Linux (bash)
cp .env.example .env
# Edit .env to set GROQ_API_KEY (or set MOCK_AI=true to run without a key)
docker compose up --build
```

```powershell
# Windows (PowerShell)
Copy-Item .env.example .env
# Edit .env to set GROQ_API_KEY (or set MOCK_AI=true to run without a key)
docker compose up --build
```

- **Frontend**: http://localhost:5173
- **Backend API & Swagger**: http://localhost:8000/docs
- **Healthcheck**: http://localhost:8000/api/health
- **Migrations**: `alembic upgrade head` runs automatically on `backend` container startup after `db` passes its `pg_isready` healthcheck.

### 2. Local Development (Non-Docker Backend + Frontend)

#### Start PostgreSQL
```bash
docker compose up -d db
```

#### Backend Setup, Migrations, Seed & Run
```bash
# macOS / Linux (bash)
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
python scripts/seed_database.py          # Optional: seeds NVB-X2-BLK
uvicorn app.main:app --reload --port 8000
```

```powershell
# Windows (PowerShell)
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
.\venv\Scripts\alembic.exe upgrade head
.\venv\Scripts\python.exe scripts\seed_database.py
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

To run without a Groq API key (`MOCK_AI=true`):
```bash
MOCK_AI=true uvicorn app.main:app --reload --port 8000
```
```powershell
$env:MOCK_AI="true"; .\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

#### Frontend Setup & Run
```bash
# bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

```powershell
# PowerShell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

### 3. Running Tests & Evaluation

Tests use an isolated PostgreSQL schema (`test_qc`), leaving development tables in `public` untouched:

```bash
# Backend tests (from backend/)
MOCK_AI=true pytest -v
```
```powershell
# Backend tests (PowerShell, from backend/)
$env:MOCK_AI="true"; .\venv\Scripts\pytest.exe -v
```

- **Environment Variables (`backend/app/core/config.py`)**: `GROQ_API_KEY`, `GROQ_MODEL` (overrides `AI_MODEL`, default `llama-3.3-70b-versatile`), `GROQ_FALLBACK_MODELS`, `MOCK_AI` (automatically falls back to mock mode with a startup warning and `mock_ai=true` in `/api/health` when `GROQ_API_KEY` is empty), `DATABASE_URL`, `LLM_INPUT_COST_PER_M`, `LLM_OUTPUT_COST_PER_M`, `DEBUG`.
- **Frontend (`frontend/package.json`)**: `react` `^19.3.1`, `vite` `^8.4.0`, `tailwindcss` `^4.3.5`, `axios` `^1.21.1`, `react-router-dom` `^6.30.6`, `recharts` `^2.15.4`, `react-markdown` `^10.1.0`, `oxlint` `^1.94.0`.
- **Backend (`backend/requirements.txt`)**: `fastapi==0.165.0`, `SQLAlchemy==2.1.9`, `alembic==1.20.1`, `pydantic==2.14.4`, `pydantic-settings==2.16.3`, `groq==1.7.0`, `psycopg==3.3.9`, `pytest==9.2.0`.

```bash
# Evaluation script (from backend/)
MOCK_AI=true python scripts/evaluate_agent.py --mode full
MOCK_AI=false python scripts/evaluate_agent.py --mode full --pause 12 --json-out ../docs/eval_results.json
```
```powershell
# Evaluation script (PowerShell, from backend/)
$env:MOCK_AI="true"; .\venv\Scripts\python.exe scripts\evaluate_agent.py --mode full
$env:MOCK_AI="false"; .\venv\Scripts\python.exe scripts\evaluate_agent.py --mode full --pause 12 --json-out ..\docs\eval_results.json
```

```bash
# Frontend build & lint (from frontend/)
npm run build
npm run lint
```

---

## B. Architecture & Tech Choices

```mermaid
flowchart LR
    A["1. Ingest & Parse<br/>(ingestion_service, parser_service)"] --> B["2. Knowledge Retrieval<br/>(retrieval_service: spec + P1-P9 + YAML)"]
    B --> C["3. Agentic QC Checks<br/>(DeterministicValidator + Groq LLM)"]
    C --> D["4. Verify & Route<br/>(verification_service + routing_service)"]
    D --> E["5. Backend & Reviewer UI<br/>(FastAPI + PostgreSQL + React/SSE)"]
    E --> F["6. Evaluate<br/>(evaluation_service + evaluate_agent.py)"]
```

| Technology | Role | Justification |
|---|---|---|
| **FastAPI** | REST API + SSE streaming | Native Pydantic v2 validation, OpenAPI `/docs`, async `StreamingResponse` for SSE, and `BackgroundTasks` for batch jobs. |
| **PostgreSQL 16** | Persistent storage | Strong ACID guarantees for review audit trails, JSON columns for flexible `spec_sheet` / `evidence`, and schema isolation (`test_qc`) for tests. |
| **SQLAlchemy 2 + psycopg3** | ORM & DB driver | Clean repository abstraction (`Listing`, `Finding`, `Review`, `BatchJob`) with cascade deletes and connection pooling (`pool_pre_ping=True`). |
| **Alembic** | Schema migrations | Versioned DDL migrations (`b27859214181`, `e815b07f73f6`, `f9c1a2d4b710`) own the schema and run automatically on container startup. |
| **Pydantic v2 + pydantic-settings** | Contracts & config | Enforces `FindingCreate` invariants (non-empty `evidence`, `confidence_score` bounds) and typed `.env` loading. |
| **Groq (`openai/gpt-oss-20b` / `llama-3.3-70b-versatile`)** | LLM semantic inference | Low-latency structured JSON inference (`temperature=0.0`, `reasoning_effort="low"`, `max_completion_tokens=1500`) with model fallback and TPD/TPM 429 handling. |
| **React 19 + Vite + Tailwind v4** | Reviewer UI | Fast SPA build (`vite build`), clean 4-layer separation (`ui / components / hooks / services`), and `react-markdown` quote highlighting. |
| **SSE (`EventSource`)** | Live batch progress | Unidirectional server-to-client push (`GET /api/batch/{id}/events`) without WebSocket handshake overhead. |

---

## C. Agent Design

`QCAgent` (`backend/app/agents/qc_agent.py`) runs a **hybrid deterministic + bounded tool-calling agent pipeline**:

| Check Category | Deterministic Code | LLM + Retrieval |
|---|---|---|
| `price_numbers` | Floor-rounded discount % (`P7`) against `pricing.mrp` / `pricing.selling_price` | Excluded from LLM prompt (`Rule 5`) |
| `spec_mismatch` | Table-driven `REGISTRY` (battery hours, driver mm, weight g, BT version/range, warranty, mAh, days, watts, GHz, Hz, battery cycles) | Semantic/non-numeric mismatches; numeric spec conflicts from LLM are overridden to `spec_mismatch` (`0.90`) |
| `unsupported_claim` | `in_the_box` list diff (`P9`), generic boolean-`false` leaf scanner (with filler-word stripping & `and`-splitting) | Unsupported features, accessories, or compatibility where spec is silent (`P9`) |
| `internal_inconsistency` | Cross-section comparator (`warranty`, `ip_rating`, `battery_total_hours` incl. `40H` vs `32 hours`, `days`, `mAh`, `W`) | Confirms & detects semantic cross-section contradictions (`target_section` + `target_quote`) |
| `missing_info` | Required sections (`warranty`, `in_the_box`, `country_of_origin`) + `in_the_box` missing spec items (`P8`) | Incomplete or missing required disclosures |
| `policy_violation` | Title length/brand prefix (`P1`), waterproof IP threshold (`P4`), ANC flag (`P5`), prohibited terms (`P2`, `P3`, `P6`, or any dynamic `prohibited_policy_map` rule) | Paraphrased medical, superlative, or scarcity claims |

- **Bounded Tool-Calling Loop (`groq_client.py:_run_tool_loop`, `tools.py:AGENT_TOOLS`)**: The LLM can invoke `get_spec_field(path)`, `search_policy(query)`, `get_listing_rules()`, and `run_deterministic_checks()` inside a bounded loop (`max_steps=6`, `max_wall_sec=45.0`, `max_tokens=8000`). Every tool step logs `tool`, `args`, and `result_chars` (and is recorded in `QCAgent.last_tool_trace`). If tool calling fails (e.g. `tool_use_failed` or empty completion), `GroqClient` falls back automatically to the single-shot JSON path. `output_parser.py` still resolves verified evidence values programmatically so the LLM never authors `evidence.value`.
- **Retries & Parsing (`groq_client.py`, `output_parser.py`)**: `max_retries=0` at SDK level; TPD 429 fails immediately (`GroqClientError`), TPM 429 sleeps `retry-after` once (cap 65 s); `json_validate_failed` / empty completion retries once without `response_format`; un-snapped quotes trigger up to 1 `REPAIR_PROMPT_TEMPLATE` call.
- **Duplicate-Finding Rule (`_merge_rule_and_llm`)**: At most one finding per `(category, attribute/quote)`. Overlapping rule + LLM findings in the same category merge into `detected_by="llm+rule"`, preserving the rule's verified evidence.

---

## D. Policy-as-Data

Policies and thresholds are loaded dynamically from:
- `backend/data/policies/content_policy.md` (rules `P1–P9`)
- `backend/data/policies/listing_rules.yaml` (thresholds, required fields, prohibited terms)

**Example — Adding a rule without code changes**:
To ban a new scarcity phrase (e.g., `"hurry up"`) or tighten the title limit from `150` to `120`:
```yaml
# backend/data/policies/listing_rules.yaml
title:
  max_chars: 120
  must_start_with_brand: true
prohibited_claims:
  scarcity:
    - only a few left
    - hurry up
```
`retrieval_service.py` caches `listing_rules.yaml` and `content_policy.md` keyed by `(path, st_mtime_ns)`, and `docker-compose.yml` bind-mounts `./backend/data/policies:/app/data/policies`, so policy/rule edits take effect immediately with zero code changes or container restarts.

**Retrieval Note**: `search_policy` performs lexical keyword + exact policy-ID matching over the 9 rules in `content_policy.md` and `listing_rules.yaml` (~80 lines total). Because the rule corpus is small and structured, deterministic lexical search is instant, transparent, and requires no vector store or embeddings.

---

## E. Data & Output Contract

Allowed enum values (`backend/app/schemas/finding.py`):
- `category`: `spec_mismatch` · `unsupported_claim` · `price_numbers` · `internal_inconsistency` · `missing_info` · `policy_violation`
- `severity`: `critical` · `major` · `minor`
- `evidence.source`: `spec_sheet` · `content_policy` · `listing_rules` · `listing`
- `review_status`: `pending` · `approved` · `rejected`

Real example from `NVB-X2-BLK` output:
```json
{
  "finding_id": "NVB-X2-BLK-F-0003",
  "listing_id": "NVB-X2-BLK",
  "category": "policy_violation",
  "severity": "critical",
  "listing_location": {
    "section": "title",
    "quote": "IPX7 Waterproof"
  },
  "evidence": [
    {
      "source": "spec_sheet",
      "path": "water_resistance",
      "value": "IPX4 (splash and sweat resistant)",
      "verified": true
    },
    {
      "source": "content_policy",
      "policy_id": "P4",
      "policy_text": "**P4 — Waterproof Claims**...",
      "verified": true
    }
  ],
  "explanation": "Listing uses 'IPX7 Waterproof' but the spec sheet water resistance is 'IPX4 (splash and sweat resistant)'. Policy P4 requires at least IPX7 for 'waterproof'.",
  "suggested_fix": "Replace 'IPX7 Waterproof' with splash-resistant / water-resistant matching IPX4 (splash and sweat resistant).",
  "confidence_score": 1.0,
  "detected_by": "llm+rule",
  "review_status": "pending"
}
```

---

## F. Human-in-the-Loop Routing Rules

Implemented in `backend/app/services/routing_service.py` (`calculate_listing_status`) and `backend/app/services/review_service.py` (`ReviewService._recalculate_listing_status`):

1. **Fabricated Evidence**: `verification_service.verify_one()` checks section-scoped word-bounded quotes (`quote_exists_in_text`) and every evidence item (`_verify_spec_evidence`, `_verify_content_policy_evidence`, `_verify_listing_rules_evidence`, `_verify_listing_evidence`). Any failed check sets `is_verified=False`, which blocks `ready_to_publish` and routes to `manual_review`.
2. **Critical Severity**: Any `is_verified=True` finding with `severity="critical"` routes the listing to `blocked` until a human reviewer rejects it (`review_status="rejected"`).
3. **Low Confidence & Major Findings**: Any `confidence_score < 0.70` (`LOW_CONFIDENCE_THRESHOLD`), `is_verified=False`, `llm_status != "ok"`, or `major` verified finding routes to `manual_review`.
4. **Clean Pass**: No critical, major, unverified, low-confidence, or failed-LLM issues → `ready_to_publish`.

**Reviewer Semantics (`review_service.py`)**: `approved` confirms the finding is a real defect; `rejected` dismisses it as a false positive (removing it from routing). Therefore, a confirmed (`approved`) `critical` finding keeps the listing `blocked` until the seller fixes the listing and re-checks it.

**Code-Computed Confidence Rubric (`qc_agent.py:_postprocess_llm_findings`)**:
- `1.00`: Deterministic rule/math/policy violation
- `0.95`: `internal_inconsistency` confirmed by `llm+rule`
- `0.90`: Verified `spec_mismatch` / contradicting spec value, or verified `policy_violation`
- `0.85`: Single-source `internal_inconsistency`
- `0.75`: Generic boolean-`false` rule match
- `0.65`: `unsupported_claim` where spec sheet is silent or boolean-`false` via LLM (`< 0.70` → `manual_review`)

---

## G. API Reference

| Method | Path | Request | Response / Status Codes |
|---|---|---|---|
| `GET` | `/api/health` | — | `200`: `{status, app, version, database, mock_ai}` |
| `POST` | `/api/listings/check` | `multipart/form-data`: `listing_file` (`.md`/`.markdown`, ≤500KB), `spec_file` (`.json`, ≤500KB), optional `sku` | `200`: `ListingCheckResponse`; `400` on validation/parse error; `500` on pipeline failure |
| `GET` | `/api/listings` | Query: `page` (≥1), `per_page` (1–100) | `200`: `{items: ListingRead[], meta: PaginationMeta}` |
| `GET` | `/api/listings/{listing_id}` | Path: `listing_id` | `200`: `ListingDetail`; `404` if not found |
| `DELETE` | `/api/listings/{listing_id}` | Path: `listing_id` | `204 No Content`; `404` if not found |
| `GET` | `/api/findings/{finding_id}` | Path: `finding_id` | `200`: `FindingRead`; `404` if not found |
| `GET` | `/api/listings/{listing_id}/findings` | Query: `category`, `severity`, `review_status`, `is_verified` | `200`: `FindingRead[]` |
| `PATCH` | `/api/findings/{finding_id}/review` | JSON: `{decision: "approved"\|"rejected", comment?, reviewer?}` | `200`: `ReviewRead`; `404` if not found; `400`/`422` invalid |
| `POST` | `/api/batch/check` | JSON: `{products: [{listing_content, spec_sheet, product_id?}]}` (1–50 items) | `200`: `BatchCreateResponse`; `400`/`422` if >50 or invalid |
| `GET` | `/api/batch/{batch_id}` | Path: `batch_id` | `200`: `BatchJobRead`; `404` if not found |
| `GET` | `/api/batch/{batch_id}/events` | Path: `batch_id` | `200`: `text/event-stream` SSE (`data: {...}\n\n`, falls back to `batch_jobs` table); `404` if `batch_id` does not exist |

---

## H. Evaluation & Monitoring (Mathematical)

### Definitions
- **Precision**: $\text{TP} / (\text{TP} + \text{FP})$ — correct findings divided by all findings reported, computed per category and overall.
- **Recall**: $\text{TP} / (\text{TP} + \text{FN})$ — seeded errors found divided by all seeded errors, computed per category and overall.
- **Fabricated-Evidence Rate**: $\text{unverified\_findings} / \text{total\_findings}$ (target: `0.000`).
- **Matching (`evaluation_service.py:_findings_match`)**: Greedy 1-to-1 bipartite match requiring `detected.category == expected.category` AND at least one of: `evidence_path` substring overlap, exact `policy_id` match, `quote` substring overlap, or `>= 50%` token overlap.

### Measured Results (`openai/gpt-oss-20b`, 11 Labelled Listings across `tuned`, `untuned`, `true_holdout`)

The two clean-paraphrase holdouts (`holdout_01_clean_paraphrase`, `holdout_02_clean_units`) have 0 seeded errors and specifically measure false-positive resistance on accurate paraphrases and unit conversions.

| Run | Overall P | Overall R | Tuned P / R (7) | Untuned P / R (1) | True Holdout P / R (3) | Fabricated Rate | Verified / Total | Tokens | Cost / 1k |
|---|---|---|---|---|---|---|---|---|---|
| **Uncached Live (`--mode full`)** | **0.929** | **0.988** | 0.924 / 0.984 | 0.875 / 1.000 | **1.000 / 1.000** | **0.000** | **85 / 85** | 23,876 | **$0.4738** |
| **Uncached Live (`--mode no_verify`)** | 0.975 | 0.975 | 0.968 / 0.968 | 1.000 / 1.000 | **1.000 / 1.000** | 0.000 | 80 / 80 | 27,198 | $0.5392 |
| **Paired Cached (`--mode full`)** | **0.930** | **1.000** | 0.925 / 1.000 | 0.875 / 1.000 | **1.000 / 1.000** | **0.012** | 85 / 86 | 25,323 | $0.4905 |
| **Paired Cached (`--mode no_verify`)** | 0.929 | 0.988 | 0.924 / 0.984 | 0.875 / 1.000 | **1.000 / 1.000** | **0.047** (`0.061` tuned) | 81 / 85 | 23,750 | $0.4589 |

> Note: In the initial uncached `--mode full` run, `product_01` hit a transient Groq connection error + `empty_content`; re-running `product_01` returned `llm_status="ok"` (`TP=10, FP=0, FN=0, unv=0`). Paired cached runs replay identical raw LLM outputs through `full` vs `no_verify` without sampling noise (showing `4x` higher fabricated-evidence rate in `no_verify`: `0.047` vs `0.012`). Full JSON is saved in [`docs/eval_results.json`](docs/eval_results.json).

**Per-Category Breakdown (Paired `--mode full`, 11 listings)**:
| Category | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| `internal_inconsistency` | 9 | 0 | 0 | 1.000 | 1.000 |
| `missing_info` | 6 | 0 | 0 | 1.000 | 1.000 |
| `policy_violation` | 20 | 0 | 0 | 1.000 | 1.000 |
| `price_numbers` | 5 | 0 | 0 | 1.000 | 1.000 |
| `spec_mismatch` | 21 | 0 | 0 | 1.000 | 1.000 |
| `unsupported_claim` | 19 | 6 | 0 | 0.760 | 1.000 |

**Labelled Datasets**:
- **Tuned (7)**: `NVB-X2-BLK` (18), `NVB-X2-BLK-appendix` (19), `product_01` (10), `product_02` (7), `product_03` (3), `product_04` (5), `product_05` (0 clean pass).
- **Untuned (1)**: `product_06_pb10k` (7).
- **True Holdout (3, `data/holdout/*`)**: `holdout_01_clean_paraphrase` (0), `holdout_02_clean_units` (0), `holdout_03_seeded_all6` (11).

**What metrics do not capture**: `_findings_match` checks category + evidence/quote overlap, not severity or explanation quality. Also, `no_verify` skips quote snapping, repair retries, verification, and routing gates (`skip_verification=True`); on `openai/gpt-oss-20b`, uncached `no_verify` happened to emit fewer raw false positives than uncached `full` due to LLM sampling variance, which is why the **paired cached ablation** (identical raw LLM outputs) is reported alongside uncached runs.

---

## I. Cost, Latency & Drift

- **Exact Formula (`evaluation_service.py`, configurable via `LLM_INPUT_COST_PER_M` / `LLM_OUTPUT_COST_PER_M` or `--input-cost-per-m` / `--output-cost-per-m`)**:
  - `cost_per_1000_usd = (((total_prompt_tokens / 1e6) * input_rate + (total_completion_tokens / 1e6) * output_rate) / n_products) * 1000`
  - `latency_per_1000_sec = (total_wall_seconds / n_products) * 1000`
- **Measured Live Groq (`openai/gpt-oss-20b`, `--mode full`, uncached, 11 listings)**:
  - Published GroqCloud rates for `openai/gpt-oss-20b`: **`$0.17` / 1M input tokens**, **`$0.36` / 1M output tokens** (vs `$0.59 / $0.79` for `llama-3.3-70b-versatile`).
  - Total tokens: `23,876` (`~2,171` tokens/listing)
  - Extrapolated cost: **`$0.4738` per 1,000 listings**
  - Extrapolated sequential latency: **`7,525.5s` per 1,000 listings** (`~7.53s` avg/listing; batch processing uses `asyncio.Semaphore(4)` + `asyncio.to_thread` for 4x concurrency).
- **Drift Detection Plan**:
  1. **Fabricated-evidence rate** (`unverified_findings / total_findings`): alert if `> 0.02`.
  2. **Per-category finding rate**: track rolling 7-day distribution per category; alert on `> 20%` shift vs baseline.
  3. **JSON parse-error / LLM failure rate** (`llm_status == "failed"`): alert if `> 1%`.
  4. **Reviewer rejection rate** (`rejected / reviewed` from the `reviews` table): alert if `> 15%`, triggering golden-set re-evaluation (`NVB-X2-BLK-appendix` + `product_05`).

---

## J. Scaling (50 → 100,000 Listings/Day on AWS/GCP)

100,000 listings/day ≈ `~1.16` listings/sec average (`~5–10/sec` peak):
1. **Queue + Workers**: Replace FastAPI `BackgroundTasks` with **SQS / Cloud Tasks + Celery/Arq workers** (autoscaled on queue depth) so batch jobs survive restarts.
2. **Distributed Progress**: Move `_batch_progress` from process memory to **Redis** (`HSET` + Pub/Sub) so SSE streams work across multiple API replicas.
3. **Database Scaling**: Partition `findings` and `reviews` by `created_at` (monthly) or `listing_id` hash; add PgBouncer connection pooling and read replicas for Dashboard/History queries.
4. **Policy Caching**: Cache parsed `content_policy.md` and `listing_rules.yaml` in Redis with file-hash invalidation across workers.
5. **LLM Rate-Limit & Batching**: Use paid tier / multi-key token-bucket rate limiters (`429` exponential backoff + circuit breaker to `manual_review` on `llm_status="failed"`), and route clean deterministic-only fast checks before LLM calls.
6. **Observability**: Export OpenTelemetry traces (`det_ms`, `llm_ms`, `verify_ms`), token usage metrics, and structured JSON logs to CloudWatch / Datadog.

---

## K. Trade-offs & Limitations

- **In-memory batch progress**: `_batch_progress` (`batch_service.py`) is process-local; `GET /api/batch/{id}/events` falls back to the PostgreSQL `batch_jobs` table when not in memory, and startup marks stale `pending`/`processing` jobs as `interrupted`, though multi-worker live SSE still benefits from Redis Pub/Sub.
- **No authentication / RBAC**: Endpoints and `reviewer` field trust caller input (`default="human"`).
- **Tool-calling vs single-shot fallback**: `QCAgent` runs a bounded tool-calling loop (`max_steps=6`) and falls back to single-shot JSON on tool errors; `output_parser.py` remains the deterministic evidence safeguard.
- **Mock AI recall**: `MOCK_AI=true` is a pattern-matching test double (`0.957` recall) and misses unseen semantic paraphrases.
- **Frontend dashboard aggregation**: No dedicated `/api/dashboard` endpoint; the UI walks paginated `/api/listings` and per-listing `/findings` (`maxPages=10`).

---

## L. Demo Video Checklist (5–8 Minutes)

1. **Architecture & Policy-as-Data** (`1 min`): Show Mermaid pipeline, `content_policy.md`, and `listing_rules.yaml`.
2. **Agent Flow** (`1 min`): Briefly walk through `deterministic_validator.py`, `qc_agent.py`, `verification_service.py`, and `routing_service.py`.
3. **Single QC Run** (`1.5 min`): Upload `NVB-X2-BLK` in UI (`/check`), inspect highlighted quotes in Markdown viewer and `SpecSheetViewer`.
4. **Reviewer Actions** (`1.5 min`): Approve/reject a finding (`/findings/{id}`) and show `qc_status` recalculation (`blocked` → `manual_review` / `ready_to_publish`).
5. **Batch Run + Live SSE** (`1 min`): Submit a multi-product batch on `/batch` and show live progress updates.
6. **Evaluation & Tests** (`1 min`): Show `pytest -v` (`72 passed`) and `evaluate_agent.py` (`P=0.929`, `R=0.988`, `fabricated=0.000`, `true_holdout` `P=1.000 / R=1.000`).
