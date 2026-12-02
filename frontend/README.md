# AI Listing QC: Frontend

React + Vite + Tailwind CSS v4 (JavaScript/JSX) admin dashboard for the AI Product Listing QC Agent.
It talks to the FastAPI backend in `../backend` and never recomputes publishing status: `qc_status`
(`blocked`, `manual_review`, `ready_to_publish`) always comes from the API.

## Requirements

- Node.js 20+
- Backend running at the URL in `VITE_API_BASE_URL` (default `http://127.0.0.1:8000`)

## Setup

```bash
npm install
cp .env.example .env     # PowerShell: Copy-Item .env.example .env
npm run dev              # http://localhost:5173
```

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend base URL, with no trailing path. Must be reachable from the browser. |

Restart the dev server after changing `.env`.

## Scripts

`npm run dev` · `npm run build` · `npm run preview`

## Architecture (four layers)

| Layer | Folder | Rule |
|---|---|---|
| UI (pages) | `src/ui` | Compose components and hooks. No Axios/Fetch. |
| Components | `src/components` | Presentational and reusable. No API calls. |
| Hooks | `src/hooks` | Call services; expose data, loading, error, refresh, actions. |
| Services | `src/services/api` | All HTTP, FormData, query params and SSE. Only place that reads the base URL. |

Shared helpers (labels, formatters, route paths, validation) live in `src/utils`.

## Routes

| Path | Page |
|---|---|
| `/` | Dashboard |
| `/check` | New QC Check (upload `listing.md` + `spec_sheet.json`) |
| `/listings` | Listing History (pagination, delete) |
| `/listings/:listingId` | QC report (findings, filters, original listing, spec sheet) |
| `/findings/:findingId` | Finding details and reviewer actions |
| `/batch` | Batch processing (JSON body, up to 50 products) |

Listing and finding URLs use the business IDs (`listing_id`, `finding_id`, e.g. `RV-MAX-500`,
`RV-MAX-500-F-0001`). The UUID `id` is not accepted by the backend in paths. The mapping lives in
`src/utils/identifiers.js`.

## Backend contract notes

- `POST /api/listings/check`: multipart fields `listing_file`, `spec_file`, optional `sku`. Can take minutes
  (5-minute client timeout).
- `GET /api/listings` returns `{ items, meta }` with no findings count, so counts are loaded per listing.
- `GET /api/batch/{id}/events` (SSE): streams unnamed `data: <json>\n\n` events every 1s until completion with `{ batch_id, total_products, processed_products, successful_products, failed_products, current_product, progress_percent, status, completed }` (falling back to the `batch_jobs` table if not in memory). Polling `GET /api/batch/{id}` remains the fallback source of truth.
- The dashboard has no backend endpoint. Its numbers are derived from the listings it can load, and the page
  states what each figure covers.

## Troubleshooting

- **"Cannot reach the backend…"**: backend not running, wrong `VITE_API_BASE_URL`, or CORS does not allow
  `http://localhost:5173`.
- **Unstyled page**: confirm `tailwindcss` and `@tailwindcss/vite` are v4, `vite.config.js` includes the
  plugin, and `src/index.css` starts with `@import "tailwindcss";`. Remove `tailwind.config.js` and
  `postcss.config.js` if left over from Tailwind v3.
- **Env value ignored**: restart `npm run dev`.