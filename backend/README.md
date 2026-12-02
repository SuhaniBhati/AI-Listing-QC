# AI Product Listing QC Agent — Backend

## 1. Project Overview

The **AI Product Listing QC Agent** is a quality-control backend for e-commerce marketplaces. Before a product listing is published, it checks AI-generated Markdown listings against:

1. **Seller-provided product specifications** (`spec_sheet.json`)
2. **Marketplace content policies** (`data/policies/content_policy.md`)
3. **Machine-readable listing rules** (`data/policies/listing_rules.yaml`)

It detects factual mismatches, unsupported claims, numerical/pricing errors, internal contradictions, missing required fields, and policy violations—generating structured, evidence-backed findings with independent verification and conservative human-in-the-loop routing.

---

## 2. Backend Architecture

The backend follows a layered, modular FastAPI architecture:

- **API Layer (`app/api/`)**: HTTP endpoints, request/response validation, SSE streaming.
- **Service Layer (`app/services/`)**: Ingestion, Markdown parsing, retrieval, deterministic validation, evidence verification, conservative routing, batch orchestration, and evaluation.
- **Agent Layer (`app/agents/`)**: `QCAgent` orchestrating deterministic + Groq LLM checks, prompt templates, structured output parsing, and `MockAIClient`.
- **Repository Layer (`app/repositories/`)**: SQLAlchemy CRUD operations for `Listing`, `Finding`, `Review`, and `BatchJob`.
- **Core (`app/core/`)**: `pydantic-settings` configuration, SQLAlchemy session management, centralized exceptions, and logging.

---

## 3. Folder Structure

```text
backend/
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── router.py
│   │   └── endpoints/
│   │       ├── health.py
│   │       ├── listings.py
│   │       ├── findings.py
│   │       ├── reviews.py
│   │       └── batch.py
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── exceptions.py
│   │   └── logging.py
│   ├── models/
│   │   ├── listing.py
│   │   ├── finding.py
│   │   ├── review.py
│   │   └── batch_job.py
│   ├── schemas/
│   │   ├── common.py
│   │   ├── listing.py
│   │   ├── finding.py
│   │   ├── review.py
│   │   └── batch.py
│   ├── agents/
│   │   ├── qc_agent.py
│   │   ├── prompts.py
│   │   ├── groq_client.py
│   │   ├── tools.py
│   │   └── output_parser.py
│   ├── services/
│   │   ├── ingestion_service.py
│   │   ├── parser_service.py
│   │   ├── retrieval_service.py
│   │   ├── deterministic_validator.py
│   │   ├── verification_service.py
│   │   ├── routing_service.py
│   │   ├── listing_service.py
│   │   ├── review_service.py
│   │   ├── batch_service.py
│   │   └── evaluation_service.py
│   ├── repositories/
│   │   ├── listing_repository.py
│   │   ├── finding_repository.py
│   │   └── batch_repository.py
│   └── utils/
│       ├── file_validation.py
│       ├── text_utils.py
│       └── id_generator.py
├── data/
│   ├── policies/
│   │   ├── content_policy.md
│   │   └── listing_rules.yaml
│   ├── samples/NVB-X2-BLK/
│   └── synthetic/product_01..05/
├── scripts/
│   ├── seed_database.py
│   └── evaluate_agent.py
├── tests/
│   ├── conftest.py
│   └── test_*.py
├── alembic.ini
├── Dockerfile
├── .env.example
├── requirements.txt
└── README.md
```

---

## 4. Technologies Used

- **Python 3.12.4** & **FastAPI**
- **PostgreSQL 16**, **SQLAlchemy 2**, **psycopg3**, **Alembic**
- **Groq Python SDK** (`llama-3.3-70b-versatile`)
- **Pydantic v2** & **pydantic-settings**
- **PyYAML** & **Markdown**
- **pytest** & **httpx**

---

## 5. Environment Setup

Ensure PostgreSQL 16 is running (e.g., via `docker compose up -d db` from the project root) and the `backend\venv` virtual environment exists.

---

## 6. Installation Commands (Windows PowerShell)

```powershell
cd backend
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 7. Environment Variables

Copy `.env.example` to `.env` and configure:

| Variable | Description | Default |
|---|---|---|
| `GROQ_API_KEY` | Groq API key (optional when `MOCK_AI=true`) | `""` |
| `DATABASE_URL` | PostgreSQL SQLAlchemy URL | — |
| `AI_MODEL` | Groq model identifier | `llama-3.3-70b-versatile` |
| `MOCK_AI` | Run deterministic mock AI without Groq API | `false` |
| `DEBUG` | Enable debug logging | `false` |

---

## 8. Database Configuration

- **Local Windows development**: `DATABASE_URL=postgresql+psycopg://postgres:<password>@localhost:5432/listing_qc`
- **Docker Compose**: `DATABASE_URL=postgresql+psycopg://postgres:<password>@db:5432/listing_qc`

---

## 9. Running Migrations

```powershell
cd backend
.\venv\Scripts\alembic.exe upgrade head
```

Optional: seed the sample Nuvo Buds X2 product:

```powershell
.\venv\Scripts\python.exe scripts\seed_database.py
```

---

## 10. Starting the FastAPI Server

```powershell
cd backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000
```

To start in mock AI mode without a Groq key:

```powershell
$env:MOCK_AI="true"
uvicorn app.main:app --reload --port 8000
```

---

## 11. Swagger Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## 12. API Endpoint Descriptions

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Application & PostgreSQL health check |
| `POST` | `/api/listings/check` | Upload `listing.md` + `spec_sheet.json` and run full QC |
| `GET` | `/api/listings` | Paginated listing history |
| `GET` | `/api/listings/{listing_id}` | Full listing details and findings |
| `DELETE` | `/api/listings/{listing_id}` | Delete listing and cascaded findings/reviews |
| `GET` | `/api/findings/{finding_id}` | Get a single finding |
| `GET` | `/api/listings/{listing_id}/findings` | List findings for a listing with filters |
| `PATCH` | `/api/findings/{finding_id}/review` | Approve/reject a finding and recalculate listing status |
| `POST` | `/api/batch/check` | Submit up to 50 products for background QC |
| `GET` | `/api/batch/{batch_id}` | Poll batch job status and progress |
| `GET` | `/api/batch/{batch_id}/events` | Live Server-Sent Events (SSE) progress stream |

---

## 13. Groq Integration

`app/agents/groq_client.py` wraps the `groq` SDK with 60s timeouts, rate-limit retries, JSON response formatting (`response_format={"type": "json_object"}`), and strict Pydantic validation in `output_parser.py`.

---

## 14. Mock AI Mode (Test Double)

Setting `MOCK_AI=true` switches `get_ai_client()` to `MockAIClient`, a deterministic test double for unit/CI tests without external API calls. Mock mode metrics are **not** a performance claim; all headline accuracy/latency numbers come from live Groq runs (`MOCK_AI=false`, model `openai/gpt-oss-120b`).

---

## 15. QC Agent Workflow & Duplicate-Finding Rule

1. **Ingest & Parse**: Validate file extensions/sizes/JSON; parse Markdown into canonical sections and extract prices/bullets.
2. **Deterministic Validation**: Run Python checks for title length/brand prefix, floor-rounded discount %, required fields, `in_the_box` list diff, prohibited terms (superlatives, medical, scarcity), waterproof IP threshold, ANC spec flag, numeric spec mismatches, and cross-section contradiction candidates.
3. **LLM Semantic Checks**: Provide the LLM with sectioned listing text, pre-extracted numbers/contradiction candidates, full spec JSON, P1–P9 policies, and already-detected code findings so it focuses on semantic checks (`unsupported_claim`, `internal_inconsistency`, paraphrased `policy_violation`), emitting one finding per distinct claim.
4. **Duplicate-Finding Rule**: One underlying error may yield **at most one finding per category** (e.g., `IPX7` in title vs `IPX4` in spec/table produces one `policy_violation` under P4 plus one `internal_inconsistency`, never a redundant `spec_mismatch`). Overlapping rule + LLM hits in the same category/attribute merge into `detected_by="llm+rule"` keeping the rule's verified evidence.
5. **Verification & Routing**: Independently verify every finding's quote (section-scoped, word-bounded, single-line) and evidence, then assign `blocked`, `manual_review`, or `ready_to_publish`. If `llm_status == "failed"`, listings never route to `ready_to_publish` (at minimum `manual_review`).
6. **Code-Computed Confidence Rubric**:
   - `1.00`: Deterministic rule/policy/math violation
   - `0.95`: `internal_inconsistency` confirmed by both code and LLM (`llm+rule`)
   - `0.90`: Exact quote + contradicting `spec_sheet` field (`false` or differing value), or verified `policy_violation`
   - `0.85`: Code-only or LLM-only `internal_inconsistency`
   - `0.75`: Generic boolean-false rule match (when LLM is unavailable)
   - `0.65`: `unsupported_claim` where spec sheet is silent on the feature (`< 0.70` triggers `manual_review`)

---

## 16. Retrieval and Verification Approach

- **Retrieval (`retrieval_service.py`)**: Dot-notation JSON lookup (`get_spec_field`) and dynamic keyword search (`search_policy`) over `content_policy.md` and `listing_rules.yaml`.
- **Verification (`verification_service.py`)**: Verifies that quoted listing text exists in the raw listing, spec paths exist and match cited values, and policy IDs exist. Unverified findings are flagged (`is_verified=False`) and prevent a clean pass.

---

## 17. Routing Rules

1. Any **critical verified** finding -> `blocked`
2. Any **major verified** finding, **confidence < 0.70**, or **unverified** finding -> `manual_review`
3. Otherwise -> `ready_to_publish`

---

## 18. Running Tests

Tests run against an isolated PostgreSQL schema (`test_qc`) so development data in `public` is untouched:

```powershell
cd backend
.\venv\Scripts\pytest.exe -v
```

---

## 19. Running the Evaluation Script

```powershell
cd backend
$env:MOCK_AI="true"
.\venv\Scripts\python.exe scripts\evaluate_agent.py
```

---

## 20. Synthetic Dataset Structure

- `data/samples/NVB-X2-BLK/`: Nuvo Buds X2 sample product with 16 planted errors.
- `data/synthetic/product_01/` – `product_05/`: Power bank, smartwatch, Bluetooth speaker, laptop, and a clean-pass insulated water bottle (`product_05`), each with `spec_sheet.json`, `listing.md`, and `expected_findings.json`.

---

## 21. Cost, Latency & Drift Monitoring

- **Extrapolation Method**:
  - Measured across 8 sample/synthetic listings (mean of 3 live Groq `openai/gpt-oss-120b` runs), summing `prompt_tokens` + `completion_tokens` from Groq API usage metadata and wall-clock time per listing.
  - `Cost per 1,000 listings = ((total_prompt_tokens / 1e6 * $0.59) + (total_completion_tokens / 1e6 * $0.79)) / 8 * 1000`
  - `Latency per 1,000 listings = (total_wall_seconds / 8) * 1000` (single-threaded sequential baseline; 4x concurrent batch is ~4x faster).
- **Drift Detection**:
  - Track weekly **fabricated-evidence rate** (`unverified_findings / total_findings`; alert if `> 0.02`), **per-category finding rate**, **LLM JSON parse-error rate**, and **reviewer rejection rate** (`rejected / reviewed` from the `reviews` table) against a pinned golden set (`NVB-X2-BLK-appendix` + `product_05` clean pass).

---

## 22. Known Limitations and Trade-offs

- **In-memory batch progress**: Batch SSE progress uses an in-memory dictionary (`_batch_progress`) alongside PostgreSQL `batch_jobs`, avoiding Redis/Celery complexity for a local prototype (not shared across multiple worker processes).
- **Mock AI scope**: `MOCK_AI=true` uses deterministic pattern matching for demonstration/testing and has lower recall on unseen semantic contradictions than live `llama-3.3-70b-versatile`.
- **Evaluation matching**: `evaluate_agent.py` uses category-level multiset matching against `expected_findings.json`.
