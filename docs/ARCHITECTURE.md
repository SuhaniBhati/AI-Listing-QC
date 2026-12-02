# Architecture & Interview Deep-Dive (`AI-Listing-QC`)

This document is a code-accurate walkthrough of the AI Product Listing QC Agent backend and frontend, written for live technical interview defense. Every file path, class, and function name below was verified directly against the repository.

---

## Part 1 — Backend Architecture

### 1. Application Startup & Core Infrastructure

- **Entry point (`backend/app/main.py`)**:
  - `lifespan(app)` calls `configure_logging()` (`app/core/logging.py`) and `Base.metadata.create_all(bind=engine)` (note: Alembic migrations are preferred in production and run on Docker container startup via `alembic upgrade head`).
  - `CORSMiddleware` allows `settings.ALLOWED_ORIGINS` (default `["http://localhost:5173", "http://localhost:3000"]`, `allow_credentials=True`, `allow_methods=["*"]`, `allow_headers=["*"]`).
  - `app.include_router(router)` (`app/api/router.py`) mounts all endpoints under `/api`: `health`, `listings`, `findings`, `reviews`, and `batch`.
  - Global `@app.exception_handler(QCAgentError)` translates any domain `QCAgentError` into HTTP `400 {"detail": exc.message}`.
- **Configuration (`backend/app/core/config.py`)**:
  - `Settings(BaseSettings)` loads `.env` (`env_file=".env"`, `extra="ignore"`).
  - `EFFECTIVE_MODEL` returns `GROQ_MODEL.strip() or AI_MODEL` (default `AI_MODEL="llama-3.3-70b-versatile"`).
  - Limits: `MAX_LISTING_SIZE_BYTES = 500_000`, `MAX_SPEC_SIZE_BYTES = 500_000`, `MAX_BATCH_SIZE = 50`, `LOW_CONFIDENCE_THRESHOLD = 0.70`.
- **Database (`backend/app/core/database.py`)**:
  - `create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=10)`.
  - `get_db()` yields a `SessionLocal()` session and closes it in `finally`.
  - `check_database_connection()` executes `SELECT 1` for `/api/health`.
- **Logging (`backend/app/core/logging.py`)**:
  - `configure_logging()` sets `DEBUG` or `INFO` on root stdout handler, suppresses `uvicorn.access` to `WARNING`, and sets `sqlalchemy.engine` to `INFO` only when `DEBUG=true`.

---

### 2. Request Lifecycle: `POST /api/listings/check`

```mermaid
sequenceDiagram
    participant Client
    participant API as listings.py:check_listing
    participant Ingest as ingestion_service + parser_service
    participant LS as listing_service.run_qc
    participant QC as QCAgent.run
    participant Det as DeterministicValidator
    participant LLM as GroqClient / MockAIClient
    participant Ver as VerificationService
    participant Route as routing_service
    participant DB as PostgreSQL

    Client->>API: multipart (listing_file, spec_file, sku?)
    API->>Ingest: ingest_listing_file + ingest_spec_file
    API->>LS: run_qc(db, listing_text, parsed_listing, spec_sheet, sku)
    LS->>DB: delete existing listing_id (if re-check) & insert Listing(pending/processing)
    LS->>QC: qc_agent.run(parsed_listing, spec_sheet, listing_id)
    QC->>Det: validate() -> rule proto-findings + contradiction_candidates
    QC->>LLM: chat(tools=AGENT_TOOLS, max_steps=6)
    loop Bounded Tool Loop (max 6 steps / 45s / 8k tok)
        LLM-->>QC: tool_calls (get_spec_field / search_policy / get_listing_rules / run_deterministic_checks)
        QC-->>LLM: tool results
    end
    LLM-->>QC: raw JSON (or single-shot fallback on tool error)
    QC->>QC: parse_llm_response() + 1 repair retry (if needed) + _postprocess_llm_findings() + _merge_rule_and_llm()
    LS->>Ver: verify_findings() -> section-scoped quote + evidence checks
    LS->>DB: save Finding rows + update is_verified/verification_notes
    LS->>Route: calculate_listing_status(vr_results, llm_status)
    LS->>DB: update Listing(qc_status, processing_status="completed", llm_status)
    LS-->>Client: 200 ListingCheckResponse
```

Step-by-step breakdown:

1. **Upload & Validation (`app/api/endpoints/listings.py:check_listing`, `app/utils/file_validation.py`, `app/services/ingestion_service.py`)**:
   - Reads `listing_file` and `spec_file` bytes.
   - `validate_listing_file`: enforces `.md`/`.markdown`, non-empty, `<= 500_000` bytes.
   - `validate_spec_file`: enforces `.json`, non-empty, `<= 500_000` bytes.
   - `ingest_listing_file`: decodes UTF-8 (`ParseError` on failure) and calls `listing_parser.parse(text)`.
   - `ingest_spec_file`: decodes UTF-8, `json.loads()`, requires JSON object (`dict`), and checks `REQUIRED_SPEC_FIELDS = ["brand"]` (`SpecSheetError` if missing).
   - `sku` ignores Swagger placeholder values (`""`, `"string"`, `"none"`, `"null"`), falling back to `spec_sheet.get("sku")`.
2. **Markdown Parsing (`app/services/parser_service.py:ListingParser`)**:
   - `_extract_title`: first `# ` H1 line (or first non-empty line).
   - `_split_into_sections`: splits on `^#{2,3}\s+` headings, maps aliases via `SECTION_ALIASES` (e.g., `"about this item"` → `"about_this_item"`, `"specifications"` → `"technical_details"`). Moves lines matching `mrp|price|save|%\s*off|[₹$£€]\s*\d` under H1 into `sections["price"]` and strips `# ` from `sections["title"]`.
   - `_extract_price_info`: extracts `mrp` (including strikethrough `~~₹3,999~~`), `selling_price` (excluding strikethrough), and `claimed_discount_pct` (`(\d+(?:\.\d+)?)\s*%\s*off`).
   - `_extract_bullets`: extracts `^[-*•]\s+` lines.
3. **Persistence Setup (`app/services/listing_service.py:ListingService.run_qc`)**:
   - Generates `listing_id` via `generate_listing_id(sku, listing_text)` (uppercased SKU, or `LST-<sha256[:12]>`).
   - If `listing_id` already exists, deletes the old `Listing` (cascading `findings` and `reviews`) and creates a fresh `Listing` row with `qc_status="pending"`, `processing_status="processing"`.
4. **Deterministic Checks (`app/services/deterministic_validator.py:DeterministicValidator.validate`)**:
   - `_check_title` (**P1**): checks `len(title) > max_chars` (`150`) and `not title.lower().startswith(brand.lower())`. Both emit `policy_violation` (`severity="minor"`, word-bounded `_title_prefix_quote(title)` ≤ 60 chars).
   - `_check_price_discount` (**P7**): computes `floor((mrp - selling_price) / mrp * 100)` (or `ceil`/`round` per `listing_rules.yaml`). Flags `price_numbers` (`major`) if `abs(claimed_pct - actual_pct) >= 1`.
   - `_check_required_fields` (**P8**): checks `required_fields` (`warranty`, `in_the_box`, `country_of_origin`) in sections or table/raw text; emits `missing_info` (`major`).
   - `_check_in_the_box_diff` (**P8/P9**): compares spec `in_the_box` list against listing bullets via `_normalize_box_item` + `_find_best_item_match` (token overlap / `SequenceMatcher >= 0.65`). Missing spec items → `missing_info` (`minor`, P8); extra listing items → `unsupported_claim` (`minor`, P9).
   - `_check_prohibited_claims` (**P2/P3/P6**): matches `prohibited_claims` from `listing_rules.yaml` (fallback: quoted examples in `content_policy.md`) using word-bounded quotes.
   - `_check_waterproof_claim` (**P4**): flags `waterproof` (`critical`) unless `_ip_meets_minimum(water_resistance, "IPX7")`.
   - `_check_anc_claim` (**P5**): flags `Active Noise Cancellation` / `ANC` (`critical`) unless `noise_cancellation.anc` is `True`.
   - `_check_numeric_registry` (`spec_mismatch`, `major`): table-driven `REGISTRY` covering `battery_total_hours`, `battery_single_hours`, `driver_size_mm`, `weight_grams`, `bluetooth_range_m`, `bluetooth_version`, `warranty_years`, `case_capacity_mah`, `battery_life_days`, `max_output_watts`, `processor_boost_ghz`, `display_refresh_hz`, and `battery_cycles`. Excludes fast-charge playback numbers only when preceded by `N min/sec of charg...` or immediately followed by `single charge` / `per <unit>` (`_is_fast_or_single_charge_context`).
   - `_check_boolean_false_flags` (`unsupported_claim`, `major`): collects all `False` leaves in `spec_sheet` (`_collect_false_leaves`), strips `filler_key_words` (`feature`, `support`, `mode`, etc.), matches stemmed keywords in single sentences (ignoring negations), and splits `"X and Y"` coordinated claims.
   - `_check_internal_contradictions` (`internal_inconsistency`, `major`): calls `find_internal_contradiction_candidates()` across sections for `warranty_years`, `ip_rating`, `battery_total_hours` (including compact `40H` vs `32 hours`), `battery_life_days`, `case_capacity_mah`, and `max_output_watts`.
5. **Retrieval (`app/services/retrieval_service.py`)**:
   - `get_spec_field(spec_sheet, path)`: traverses dot-notation strictly (`_lookup_exact`, preserving `False`, `0`, `""`), then tries `SPEC_PATH_ALIASES` (supporting both nested and flat Appendix A schemas).
   - `search_policy(query)` / `get_policy_by_id(pid)` / `get_listing_rules()`: reads `content_policy.md` and `listing_rules.yaml` (`@lru_cache(maxsize=1)`).
6. **LLM Call (`app/agents/groq_client.py`, `app/agents/prompts.py`, `app/agents/qc_agent.py`)**:
   - `qc_agent._run_llm_checks` builds compact sectioned listing text, `_extract_candidate_numbers_by_section`, `contradiction_candidates`, `_filter_spec_for_prompt` (only top-level scalars + listing-relevant nested keys), compacted `P2–P9` policy lines, and 1-line summaries of `det_findings`.
   - `GroqClient.chat()` sends `temperature=0.0`, `max_completion_tokens=1500`, `reasoning_effort="low"`, `response_format={"type": "json_object"}`, `max_retries=0`.
   - On `json_validate_failed` or empty completion, retries once without `response_format`. On `model_not_found`, tries `settings.GROQ_FALLBACK_MODELS`. On `RateLimitError`, daily TPD errors (`"per day"`, `"tpd"`, etc.) raise `GroqClientError` immediately without sleeping; per-minute TPM errors sleep `retry-after` (capped at 65 s) up to `_MAX_RETRIES=2`.
7. **Output Parsing & Repair (`app/agents/output_parser.py`)**:
   - `parse_llm_response()` extracts balanced `{...}` JSON (`_extract_json`), snaps quotes to the claimed section (`snap_quote_to_section`: exact substring first, then `difflib.SequenceMatcher >= 0.60`), populates `evidence` programmatically via `get_spec_field` / `get_policy_by_id` / `target_section` (so the LLM never authors `evidence.value`), and splits `"X and Y"` `unsupported_claim`s (`_split_coordinated_claims`).
   - If any item fails quote snapping, `QCAgent` runs 1 `REPAIR_PROMPT_TEMPLATE` retry.
8. **Post-Processing & Rule+LLM Merge (`qc_agent.py`)**:
   - `_postprocess_llm_findings`: deduplicates overlapping quotes in the same section, reclassifies non-ANC `P5` citations to `unsupported_claim` (`P9`), overrides `category=spec_mismatch` (`0.90`) on numeric spec conflicts, sets `0.65` on `False`/silent `unsupported_claim`, and assigns confidence from the code rubric.
   - `_merge_rule_and_llm`: merges LLM findings overlapping a rule finding in the same `(category, spec_path | policy_id | section+quote)` into `detected_by="llm+rule"`, keeping the rule's verified evidence.
9. **Verification (`app/services/verification_service.py`)**:
   - `verify_one()` checks: (1) `quote_exists_in_text(quote, section_text)` (single-line, word-bounded), (2) every `Evidence` item against `spec_sheet` (`_values_match`), `content_policy.md`, `listing_rules.yaml`, or `listing_raw`, and (3) no non-existent `root.field` spec paths cited in `explanation`.
10. **Routing & Response (`app/services/routing_service.py`, `listing_service.py`)**:
    - `calculate_listing_status(vr_results, llm_status)` assigns `blocked`, `manual_review`, or `ready_to_publish`, saves `Finding` rows, updates `Listing`, and returns `ListingCheckResponse`.

#### Worked Example: `NVB-X2-BLK` (`data/samples/NVB-X2-BLK`)

- **Code-only (`detected_by="rule"`)**:
  - `35% off` vs `30%` (`price_numbers`, `P7`, `pricing.mrp` + `pricing.selling_price`, `conf=1.0`, `verified=True`)
  - `5.4 g` vs `4.5`, `12 mm` vs `10`, `2-year warranty` vs `1 year`, `15 m` vs `10` (`spec_mismatch`, `conf=0.98`, `verified=True`)
  - `Country of Origin` missing & `3 pairs of ear tips (S/M/L)` missing (`missing_info`, `P8`, `conf=1.0`/`0.95`, `verified=True`)
  - `Carry pouch` extra in `in_the_box` (`unsupported_claim`, `P9`, `conf=0.95`, `verified=True`)
  - `Only a few left`, `Limited Time Offer` (`policy_violation`, `P6`, `conf=1.0`, `verified=True`)
- **Merged Code + LLM (`detected_by="llm+rule"`)**:
  - `40 hours` vs `32 hours` (`spec_mismatch`), `Active Noise Cancellation` (`policy_violation`, `P5`, `critical`), `IPX7 Waterproof` (`policy_violation`, `P4`, `critical`), `Doctor recommended` (`P3`, `critical`), `Best earbuds in India` (`P2`), `40 hours` vs `32 hours` (`internal_inconsistency`, `conf=0.95`, `verified=True`).
- **LLM-only (`detected_by="llm"`)**:
  - `Alexa` (`unsupported_claim`, `compatibility.alexa=false` / `P9`, `verified=True`)
  - `Google Assistant` (`unsupported_claim`, `compatibility.google_assistant=false` / `P9`, `verified=True`)
- **Final Routing**: `critical` verified findings (`P3`, `P4`, `P5`) → `qc_status="blocked"`.

---

### 3. How the Agent "Plans and Calls Tools"

- `QCAgent` (`app/agents/qc_agent.py`) runs a **hybrid deterministic + bounded tool-calling agent loop**:
  1. `DeterministicValidator` runs first to catch exact math, rules, numeric specs, boolean-false flags, and cross-section contradictions.
  2. `qc_agent._run_llm_checks()` invokes `client.chat(..., tools=AGENT_TOOLS, tool_executor=_tool_executor, max_steps=6)`.
  3. Inside `GroqClient._run_tool_loop()` (`max_steps=6`, `max_wall_sec=45.0`, `max_tokens=8000`), the model may call `get_spec_field(path)`, `search_policy(query)`, `get_listing_rules()`, and `run_deterministic_checks()`. Each call is logged (`Agent tool step X/6 | tool=... | args=... | result_chars=...`) and recorded in `qc_agent.last_tool_trace`.
  4. If tool calling fails (e.g. `tool_use_failed` or `_RecoverableJSONFailure`), `GroqClient.chat()` falls back automatically to the single-shot JSON path (`_attempt_with_model`), while TPD 429s fail immediately.
  5. `output_parser.py` still resolves verified evidence values programmatically via `get_spec_field` and `get_policy_by_id` so the LLM never fabricates `evidence.value`.

---

### 4. Reviewer Flow

- `PATCH /api/findings/{finding_id}/review` (`app/api/endpoints/reviews.py`) → `review_service.apply_review(db, finding_id, review_data)`.
- Creates an append-only `Review` row (`finding_repository.add_review`) for audit history (`decision`, `comment`, `reviewer`, `created_at`).
- Updates `Finding.review_status` (`approved` or `rejected`).
- Calls `_recalculate_listing_status(db, listing_id)`:
  - Loads all findings for `listing_id`.
  - **Skips findings where `review_status == "rejected"`** (reviewer dismissed the false positive).
  - Keeps `pending` and `approved` findings in `vr_results` and calls `calculate_listing_status(vr_results, llm_status)`.
  - **Important detail**: Approving a `critical` finding confirms the violation, so the listing **remains `blocked`** until the listing is fixed and re-checked (or the critical finding is `rejected` as a false positive).

---

### 5. Batch Processing & SSE

- `POST /api/batch/check` (`app/api/endpoints/batch.py`) validates `BatchCheckRequest` (`1 <= len(products) <= 50`), creates a `BatchJob` row (`status="pending"`), initializes `_batch_progress[batch_id]` in memory, and schedules `batch_service.process_batch_async` via FastAPI `BackgroundTasks`.
- **Concurrency model (`app/services/batch_service.py`)**:
  - Uses `asyncio.Semaphore(4)` (`max_concurrency=4`) and `asyncio.to_thread(_process_one_sync, product, idx)` so each synchronous `listing_service.run_qc()` call runs in a worker thread with its own `SessionLocal()` DB session (`db2`).
  - `asyncio.Lock()` serializes updates to `_batch_progress[batch_id]` and the `BatchJob` row.
- **Failure isolation**: Each product worker catches `Exception`, increments `failed_products` (or `successful_products`), increments `processed_products`, and continues remaining items.
- **Polling, SSE & Recovery**:
  - `GET /api/batch/{batch_id}` reads `BatchJob` from PostgreSQL and computes `progress_percent`.
  - `GET /api/batch/{batch_id}/events` checks `_batch_progress`; if absent (e.g. after restart), it falls back to the `batch_jobs` PostgreSQL table instead of returning 404. `sse_stream()` emits unnamed `data: <json>\n\n` frames every `1.0s` until `completed`, `failed`, or `interrupted`.
  - On startup (`app/main.py:lifespan`), `batch_repository.mark_stale_interrupted(db)` marks any lingering `pending`/`processing` jobs as `interrupted`.
- **Weaknesses**:
  - Multi-worker live SSE still needs Redis Pub/Sub if workers don't share `_batch_progress`.
  - Concurrent Groq calls (`max_concurrency=4`) can hit Groq's `8,000 TPM` free-tier limit simultaneously.

---

### 6. Database Schema, Migrations & Repositories

- **Tables (`backend/app/models/`)**:
  - `listings`: `id` (UUID PK), `listing_id` (unique, indexed), `product_name`, `sku` (indexed), `original_content` (`Text`), `spec_sheet` (`JSON`), `qc_status` (enum), `processing_status` (enum), `llm_status` (`String(16)`), `batch_id` (indexed), `created_at`, `updated_at`. Relationship: `findings` (`cascade="all, delete-orphan"`).
  - `findings`: `id` (UUID PK), `finding_id` (unique, indexed), `listing_id` (FK → `listings.listing_id`, `ON DELETE CASCADE`, indexed), `category` (enum), `severity` (enum), `listing_location` (`JSON`), `evidence` (`JSON`), `explanation`, `suggested_fix`, `confidence_score` (`Float`), `detected_by`, `is_verified` (`Boolean`), `verification_notes`, `review_status` (enum), `created_at`. Relationship: `reviews` (`cascade="all, delete-orphan"`).
  - `reviews`: `id` (UUID PK), `finding_id` (FK → `findings.finding_id`, `ON DELETE CASCADE`, indexed), `decision` (enum `approved`/`rejected`), `comment`, `reviewer`, `created_at`.
  - `batch_jobs`: `id` (UUID PK), `batch_id` (unique, indexed), `total_products`, `processed_products`, `successful_products`, `failed_products`, `status` (enum), `current_product`, `created_at`, `completed_at`, `updated_at`.
- **Alembic (`backend/alembic/versions/`)** (owns the schema; `Base.metadata.create_all` is removed from `main.py` lifespan):
  - `b27859214181_initial_schema.py`: initial 4 tables + PostgreSQL enums.
  - `e815b07f73f6_add_llm_status_to_listings.py`: adds `listings.llm_status` (`server_default='ok'`).
  - `f9c1a2d4b710_add_interrupted_to_batch_status_enum.py`: adds `'interrupted'` to `batch_status_enum` via `autocommit_block()`.
- **Repository Pattern (`app/repositories/`)**: `ListingRepository`, `FindingRepository`, and `BatchRepository` isolate all SQLAlchemy queries from services for testability and clean transaction boundaries.

---

### 7. Error Handling, Validation, Security & Logging

- **Pydantic Validation**: `FindingCreate` enforces `confidence_score` in `[0.0, 1.0]` and non-empty `evidence`; `BatchCheckRequest` enforces `1 <= len(products) <= 50`.
- **Upload Security**: Extension whitelist (`.md`/`.markdown`, `.json`), `500 KB` byte limit, UTF-8 decode check, JSON object check.
- **Secrets & CORS**: Keys loaded from `.env` via `pydantic-settings`; `.gitignore` blocks `.env`; CORS restricted to `settings.ALLOWED_ORIGINS`.

---

### 8. Tests (`backend/tests/`)

- **Isolation (`conftest.py`)**: Creates PostgreSQL schema `test_qc`, binds `test_engine` with `SET search_path TO test_qc`, sets `MOCK_AI=true`, truncates tables after each test, and drops `test_qc` at session end.
- **Coverage (72 tests total)**:
  - `test_health.py` (2), `test_parser.py` (7), `test_retrieval.py` (5), `test_deterministic_validator.py` (5), `test_routing.py` (6), `test_verification.py` (5), `test_agent.py` (3), `test_listings_api.py` (3), `test_findings_api.py` (2), `test_reviews_api.py` (2), `test_batch_api.py` (4: incl. SSE DB fallback & startup `interrupted`), `test_evaluation.py` (1), `test_targeted_fixes.py` (27: incl. P10 policy-as-data, `mtime` reload, bounded tool loop, fabricated `no_verify` ablation, blank/placeholder key fallback).
- **Not covered**: Live Groq end-to-end tests in CI (mocked in pytest), multi-worker SSE concurrency, and frontend automated tests (no Vitest/Playwright suite).

---

### 9. Evaluation Script (`scripts/evaluate_agent.py` & `evaluation_service.py`)

- Loads `data/samples/*`, `data/synthetic/*`, and optionally `data/holdout/*` (`--include-holdout`).
- Supports `--mode full | repair_only | no_verify`, `--pause N`, and `--cache-llm`.
- Matches detected findings against `expected_findings.json` via greedy 1-to-1 `_findings_match()` (same `category` + `evidence_path` / `policy_id` / `quote` overlap).
- Always runs `verification_service.verify_findings()` to measure `fabricated_evidence_rate` accurately; computes per-category P/R, split summaries (`tuned`, `holdout`, `untuned`), latency/1k, and cost/1k.

---

## Part 2 — Frontend Architecture (`frontend/src/`)

### 1. Four-Layer Architecture & Configuration

- **Layers**:
  1. `src/ui/` — Route pages (`Dashboard`, `NewListingQC`, `ListingHistory`, `ListingDetails`, `FindingDetails`, `BatchProcessing`, `NotFound`). No direct Axios calls.
  2. `src/components/` — Presentational components (`common/`, `layout/`, `dashboard/`, `listings/`, `findings/`, `batch/`).
  3. `src/hooks/` — Stateful data/action hooks (`useAsyncData`, `useHealth`, `useListings`, `useListingCheck`, `useListingDetails`, `useFindings`, `useFindingCounts`, `useReview`, `useDashboardStats`, `useBatchJobs`).
  4. `src/services/api/` — HTTP/SSE layer (`apiClient.js`, `listingService.js`, `findingService.js`, `reviewService.js`, `batchService.js`, `healthService.js`).
- **Base URL & Error Normalization (`apiClient.js`)**: Reads `import.meta.env.VITE_API_BASE_URL`, fails fast if missing, normalizes FastAPI `{detail}` string or validation array into `ApiError(message, {status, details, isNetworkError, isTimeout})`.

### 2. Pages & API Calls

- **Dashboard (`/`)**: `useDashboardStats` walks paginated `GET /api/listings?per_page=100` (`maxPages=10`) and fetches `GET /api/listings/{id}/findings` per listing (`useFindingCounts`) because `GET /api/listings` does not include finding counts.
- **New QC Check (`/check`)**: `useListingCheck` → `POST /api/listings/check`.
- **Listing History (`/listings`)**: `useListings` → `GET /api/listings`, `DELETE /api/listings/{id}`.
- **QC Report (`/listings/:listingId`)**: `useListingDetails` → `GET /api/listings/{id}`; `useFindings` → `GET /api/listings/{id}/findings` (only called when filters are active).
- **Finding Details (`/findings/:findingId`)**: `useFinding` → `GET /api/findings/{id}`; `useListingDetails` → `GET /api/listings/{listing_id}`; `useReview` → `PATCH /api/findings/{id}/review`.
- **Batch (`/batch`)**: `useBatchJobs` → `POST /api/batch/check`, `GET /api/batch/{id}`, `EventSource(/api/batch/{id}/events)`.

### 3. Single Check Upload Flow (`NewListingQC.jsx` + `listingService.js`)

- Client validates `.md` and `.json` object (`files.js`), builds `FormData` (`listing_file`, `spec_file`, optional `sku`), and sends `POST /api/listings/check` with `CHECK_TIMEOUT_MS = 300_000` (5 minutes) and an `AbortController` (`Stop waiting` button).
- On success, shows a toast (plus a warning toast if `llm_status === 'failed'`) and navigates to `/listings/${getListingKey(result)}`.

### 4. Quote Highlighting, Filtering & Reviewer Refresh

- **Highlighting (`ListingMarkdownViewer.jsx`)**: `splitListingSections()` splits raw Markdown at `# ` (`title` + `price`) and `## ` headings. `splitAndMark()` wraps exact `quote` matches in `<mark data-quote-highlight>` inside `react-markdown` (or `<pre>` in Raw view) and scrolls the first match into view.
- **Filtering (`ListingDetails.jsx`)**: Selecting any filter enables `useFindings(listingId, { enabled: true })`, sending only non-empty params via `cleanParams()`.
- **Review Refresh (`FindingDetails.jsx` + `useReview.js`)**: After `PATCH /api/findings/{id}/review` succeeds, `onSuccess` silently refreshes both `GET /api/findings/{id}` and `GET /api/listings/{listing_id}` so the recalculated `qc_status` updates immediately.

### 5. Batch Progress & Identifiers

- **Polling + SSE (`useBatchJobs.js`)**: Polls `GET /api/batch/{id}` every `3000 ms` as the source of truth and opens `EventSource` to `/api/batch/{id}/events` as an accelerator—any SSE event triggers an immediate `poll()`. Stops both on terminal status (`completed` / `failed` / `interrupted`) or `404` (when missing from both memory and DB).
- **Business IDs vs UUIDs (`utils/identifiers.js`)**: `getListingKey` uses `listing.listing_id` (e.g. `NVB-X2-BLK`) and `getFindingKey` uses `finding.finding_id` (e.g. `NVB-X2-BLK-F-0001`) because backend URL paths expect business IDs, not internal UUID `id`s.

### 6. Why the UI Never Recomputes `qc_status`

- `qc_status` (`blocked`, `manual_review`, `ready_to_publish`) depends on backend-only invariants (`is_verified`, `LOW_CONFIDENCE_THRESHOLD`, `llm_status`, and server-side review recalculation). Recomputing it in React would risk UI/DB divergence and allow client-side tampering; therefore the UI treats `listing.qc_status` as strictly read-only.

---

## Part 3 — Top 40 Interview Questions & Strong Answers

1. **Why FastAPI over Flask/Django?** Async SSE (`StreamingResponse`), native Pydantic v2 request/response contracts, automatic OpenAPI `/docs`, and `BackgroundTasks` without extra setup.
2. **Why PostgreSQL instead of SQLite/MongoDB?** ACID transactions for `Review` audit trails, JSON columns for flexible `spec_sheet`/`evidence`, and schema isolation (`test_qc`) for integration tests.
3. **Why Groq (`openai/gpt-oss-20b` / `llama-3.3-70b-versatile`)?** Fast inference (~1–4s), `response_format={"type": "json_object"}` + tool calling support, and low cost (`~$0.47 / 1k` listings on `20b` at `$0.17 / $0.36` per 1M tokens).
4. **How does `QCAgent` handle tool calling?** `QCAgent` runs a bounded tool loop (`max_steps=6`, `max_wall_sec=45.0`, `max_tokens=8000`) with `get_spec_field`, `search_policy`, `get_listing_rules`, and `run_deterministic_checks`, falling back to single-shot JSON if tool calling fails; `output_parser.py` still resolves verified evidence values in Python.
5. **How do you prevent the LLM from fabricating evidence?** `SYSTEM_PROMPT` forbids `evidence.value`; `output_parser.py` looks up `spec_sheet` and `content_policy.md` in code; `verification_service.py` independently re-verifies every quote and evidence item (`is_verified=False` if any fails).
6. **How do you handle LLM nondeterminism?** `temperature=0.0`, deterministic Python checks for all math/rules/numeric specs, code-computed confidence scores, and quote snapping (`snap_quote_to_section`).
7. **Why compute `confidence_score` in Python instead of trusting the LLM?** LLMs tend to output `0.90` for everything; computing confidence from evidence type ensures silent-spec `unsupported_claim`s (`0.65`) reliably fall below `0.70` and trigger `manual_review`.
8. **Explain the duplicate-finding rule.** One underlying error yields at most one finding per category; overlapping rule + LLM findings merge into `detected_by="llm+rule"` keeping the rule's verified evidence (`_merge_rule_and_llm`).
9. **Why keep `IPX7 Waterproof` as both `policy_violation` (P4) and `internal_inconsistency`?** P4 flags the prohibited `"waterproof"` claim against `IPX4` in spec; `internal_inconsistency` flags the contradiction between `title` (`IPX7`) and `about_this_item`/`specifications` (`IPX4`). Different categories, both valid.
10. **What happens if Groq fails (`429` TPD, timeout, or invalid JSON)?** TPD 429 fails immediately (`< 5s`), `last_llm_status` becomes `"failed"`, `routing_service` never returns `ready_to_publish` (minimum `manual_review`), and the UI displays an LLM-unavailable warning.
11. **Why `max_retries=0` on the Groq SDK?** The SDK's built-in retries silently sleep 30–40s on TPD 429s; disabling them lets `GroqClient` fail immediately on TPD while still retrying TPM 429s once after `retry-after`.
12. **How do you keep prompt tokens under budget?** `_filter_spec_for_prompt()` sends only top-level scalars + listing-referenced nested keys, `policy_text` is compacted to `P2–P9` summaries, JSON uses `separators=(",", ":")`, and `max_completion_tokens=1500`.
13. **How does `quote_exists_in_text` prevent garbled quotes?** It strips inline Markdown, checks line-by-line (blocking multi-bullet quotes), and enforces `isalnum()` word boundaries at both ends.
14. **How do you avoid false positives on fast-charging (e.g. "10 min = 1.5h") vs real battery errors ("10h with fast charging")?** `_is_fast_or_single_charge_context` checks only if `N min/sec of charg...` *precedes* the number on the same line, or `single charge`/`per <unit>` *immediately* follows it.
15. **How does schema normalization work across flat and nested specs?** `SPEC_PATH_ALIASES` in `retrieval_service.py` maps aliases like `pricing.mrp` ↔ `mrp_inr` and `warranty.duration` ↔ `warranty`, and `_derive_anc_bool` handles descriptive strings like `"ENC for calls only; no ANC"`.
16. **How do you preserve falsy spec values (`False`, `0`, `""`)?** `_lookup_exact()` checks `key not in current` and `current is None` rather than `if not current`, returning `verified=True` for `False`, `0`, and `""`.
17. **How does the generic boolean-false scanner work without hardcoding product features?** `_collect_false_leaves()` finds every `False` leaf, strips container prefixes & filler words (`feature`, `support`, `mode`), stems keywords (`mop` → `mopping`), checks sentence co-occurrence without negation, and splits `"X and Y"` claims.
18. **Why does `Review` have its own table instead of just `Finding.review_status`?** `Review` provides an immutable append-only audit log (who, when, decision, comment) while `Finding.review_status` stores current state.
19. **What happens when a reviewer approves vs rejects a critical finding?** Rejecting removes it from routing consideration (`_recalculate_listing_status`), potentially unblocking the listing; approving confirms it, keeping the listing `blocked`.
20. **Why delete and recreate on re-check of the same `listing_id`?** Ensures idempotent re-runs (`listing_service.py`) without stale findings or duplicate `listing_id` unique-constraint errors.
21. **Why `asyncio.Semaphore(4)` + `asyncio.to_thread` in batch processing?** SQLAlchemy `Session` and `GroqClient` are synchronous; `to_thread` prevents blocking the FastAPI event loop (keeping `/api/health` and SSE responsive) while capping DB/API concurrency at 4.
22. **Why both polling and SSE in `useBatchJobs.js`?** SSE gives instant refresh triggers when connected, while 3s polling on `GET /api/batch/{id}` acts as a resilient source of truth if SSE drops or is buffered by a proxy.
23. **What happens to SSE and batch jobs after a server restart?** `GET /api/batch/{id}/events` falls back to the `batch_jobs` PostgreSQL table, and `main.py` lifespan calls `mark_stale_interrupted()` so lingering `pending`/`processing` jobs transition cleanly to `interrupted`. Moving `_batch_progress` to Redis would add multi-worker live streaming.
24. **How are tests isolated from development data?** `conftest.py` creates `test_qc` schema and sets `search_path TO test_qc` on every test connection, dropping `test_qc` at teardown.
25. **Why `MOCK_AI=true` for pytest?** Deterministic, zero-cost, offline CI without hitting Groq quotas; live Groq accuracy is measured separately via `evaluate_agent.py`.
26. **How does `evaluate_agent.py` match findings to labels?** Greedy 1-to-1 matching (`_findings_match`) requiring matching `category` plus `evidence_path`, `policy_id`, or `quote` overlap (`>= 50%` tokens).
27. **How does `no_verify` ablation measure the verification effect?** `no_verify` passes `skip_verification=True` to `QCAgent` and `output_parser.py`, skipping quote snapping, repair retries, `verification_service`, and routing gates. In the paired cached ablation (identical raw LLM outputs), `no_verify` had `0.047` fabricated-evidence rate (`0.061` tuned) vs `0.012` in `full`.
28. **How does `ListingMarkdownViewer` highlight quotes safely?** It uses `react-markdown` custom element renderers (`splitAndMark`) rather than `dangerouslySetInnerHTML`, preventing XSS from untrusted Markdown.
29. **How are upload limits validated on frontend vs backend?** Both enforce `500_000` bytes (`500 KB`) and `.md` / `.markdown` + `.json` (`frontend/src/utils/constants.js` + `files.js`, and `backend/app/core/config.py` + `file_validation.py`).
30. **Why does `frontend` use business IDs (`listing_id`, `finding_id`) in routes?** Matches backend REST endpoints (`/api/listings/{listing_id}`, `/api/findings/{finding_id}`) and is centralized in `utils/identifiers.js`.
31. **What breaks first at 100,000 listings/day?** (1) Groq free-tier TPM/TPD limits, (2) in-memory `_batch_progress` across multiple workers, (3) `BackgroundTasks` losing jobs on deploy, and (4) frontend `Dashboard` walking paginated `/listings` + N `/findings` calls.
32. **How do you scale to 100k/day?** SQS/Celery workers, Redis for batch progress + policy cache, PgBouncer + partitioned `findings`/`reviews`, dedicated `/api/dashboard` SQL aggregation endpoint, and paid-tier LLM rate-limiting.
33. **How do you detect model/prompt drift in production?** Monitor fabricated-evidence rate (`> 2%`), per-category finding rate shifts, `llm_status="failed"` rate (`> 1%`), and human `rejected / reviewed` ratio (`> 15%`) against a pinned golden set.
34. **Why `pool_pre_ping=True` on SQLAlchemy engine?** Automatically recovers from stale/dropped PostgreSQL connections in Docker or cloud-managed DBs.
35. **Why `P1` title quotes use `_title_prefix_quote` (4–6 words, ≤ 60 chars)?** Previously `title[:80]` cut mid-word, causing `quote_exists_in_text` to fail (`verified=False`); prefixing on word boundaries guarantees `verified=True`.

#### 5 Live Scenario Walkthroughs

36. **Scenario 1 — Add a new policy rule `P10` via YAML/MD only**:
    - Append `**P10 — ...**` to `backend/data/policies/content_policy.md` and (if phrase-based) add terms + `prohibited_policy_map` in `listing_rules.yaml`. `retrieval_service.get_all_policies(exclude_ids={"P1"})` parses all policy blocks dynamically, so both `DeterministicValidator` and `QCAgent` enforce `P10` with **zero code edits** (verified by `test_policy_as_data_p10_and_new_prohibited_phrase`).
37. **Scenario 2 — Add a new product category (e.g., Refrigerators)**:
    - Zero code changes needed for boolean-false features (`frost_free: false`), `in_the_box`, `P1–P9`, and LLM semantic checks. If the category introduces a new numeric unit (e.g. `litres`), add one dict entry to `REGISTRY` in `deterministic_validator.py`.
38. **Scenario 3 — Add a new check category (e.g., `seo_quality`)**:
    - Add enum value to `FindingCategory` (`schemas/finding.py`), SQLAlchemy `SAEnum` (`models/finding.py`) + Alembic migration, `SYSTEM_PROMPT`/`USER_PROMPT_TEMPLATE`, and `CATEGORIES` (`frontend/src/utils/constants.js`).
39. **Scenario 4 — Switch to a different LLM provider (e.g., OpenAI/Anthropic/Ollama)**:
    - Implement a new client class matching `GroqClient.chat(system_prompt, user_prompt) -> str` and `last_usage` dict, and return it from `get_ai_client()` in `groq_client.py`. Zero changes to `QCAgent` or services.
40. **Scenario 5 — Add authentication**:
    - Add FastAPI `Depends(get_current_user)` (JWT/OAuth2) on `router.py`, derive `Review.reviewer` from `current_user.email` instead of request body, and attach `Authorization: Bearer` in `frontend/src/services/api/apiClient.js` request interceptor.

---

## Part 4 — Known Weak Spots to Be Ready to Defend

1. **In-memory `_batch_progress` across multiple workers**: Falls back to PostgreSQL on restart, but multi-worker live SSE still needs Redis Pub/Sub.
2. **Dashboard N+1 API pattern**: `useDashboardStats` + `useFindingCounts` makes `1 + N` requests instead of one aggregated backend `/api/dashboard` endpoint.
3. **No authentication / RBAC**: Open endpoints and self-reported `reviewer` string.
4. **No automated frontend tests**: Only `vite build` and `oxlint` (17 warnings, 0 errors).
