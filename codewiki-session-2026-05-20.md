# CodeWiki — Project Brief & Execution Plan
**Session date:** 2026-05-20

---

## What we are building

**CodeWiki** — a living documentation website that reads your actual codebase and turns it into a searchable, browsable wiki. It auto-updates as the code changes. No PDFs, no manual updates.

### The two real use cases

1. **New joiner onboarding** — instead of spending days reading code, a new team member searches a feature ("auth", "payments") and gets a plain-English explanation of how it works end-to-end.
2. **Bug investigation** — when a client raises a bug, you open the wiki, search the feature, and immediately see the logic + which components, APIs, and tables are involved — instead of manually back-tracing through code.

### The project being documented (yours)
A **trading / fintech app** with three parts:
- **ETL** (background job): fetches market data from Dhan broker API, runs strategy/analysis logic, dumps results to database. Runs on a schedule.
- **Frontend**: Angular
- **Backend**: FastAPI

Code lives in **Azure DevOps** (company-managed, restricted — no Service Hooks, no admin access).

---

## What the wiki delivers

| Feature | Description |
|---|---|
| Component explorer | Pick any Angular component → see which services it injects → which API endpoints those call → which DB tables get touched |
| Feature narratives | AI-generated plain-English explanations of each feature (auth, payments, ETL pipeline, etc.) showing the full end-to-end flow |
| API reference | Every FastAPI endpoint: method, path, auth required, DB usage, request/response models |
| DB schema | All SQLAlchemy models and their table columns |
| Global search | Full-text search across all generated docs |
| Auto-update | Nightly `git pull` + scheduled re-parse of changed files only |
| Manual re-sync | "Re-sync" button on each project card |
| Multi-project | Add any repo URL and the wiki documents it |

---

## Architecture decisions (how we got here)

### Approaches we ruled out

| Approach | Why rejected |
|---|---|
| Azure Service Hooks + webhook listener | Requires Project Admin role and outbound HTTP from Azure — blocked by company IT |
| Local `pre-push` Git hook | Works, but every developer must install it; misses direct branch pushes |

### Final approach: **Clone-on-submit**

User pastes Git URL(s) into the wiki website. The backend server clones the repo, parses it, and generates docs. Zero Azure DevOps permissions needed (just a PAT to authenticate if repo is private — self-service, no IT involvement).

---

## Tech stack

| Layer | Technology | Job | Cost |
|---|---|---|---|
| Frontend | **Next.js** on Vercel | Wiki UI, all pages, search bar, component explorer | Free |
| Light API | Next.js API routes (Vercel) | Form submissions, talks to Railway worker + Supabase | Free |
| Heavy worker | **Python (FastAPI)** on Railway | `git clone/pull`, parsers, APScheduler, AI calls | Free ($5/mo credit) |
| Database | **Supabase** (PostgreSQL) | Stores projects, docs, component graph, sync history; built-in full-text search via `tsvector` | Free (500MB) |
| AI — primary | **Gemini 1.5 Flash** | 1M-token context window, free, generates docs from parsed data | Free (15 req/min) |
| AI — fallback | **Groq** (Llama 3) | Used when Gemini rate-limits; same prompts, same output format | Free |
| Git | Git CLI in Railway container | `clone` once, `pull` on update, `diff` to find changed files | — |

> **Why Supabase instead of MeiliSearch?** Supabase's built-in `pg_tsvector` full-text search is sufficient for this use case and eliminates a separate service.

> **Why not Vercel for the heavy work?** Vercel serverless functions have a 60s timeout on free tier. `git clone` on a large repo can take 2–5 minutes. The clone and parse must happen in a persistent background worker (Railway).

---

## How the pipeline works

### Flow 1 — Adding a project for the first time
```
User pastes 2 repo URLs (Angular frontend + FastAPI backend)
  → Vercel API route saves project to Supabase, triggers Railway worker
  → Railway: git clone both repos to /repos/{project_id}/frontend + /backend
  → Angular parser (regex-based): extracts components, services, HTTP calls, routes
  → FastAPI parser (AST-based): extracts routers, endpoints, Pydantic models, SQLAlchemy tables
  → Both parsers output structured JSON
  → Gemini 1.5 Flash: JSON → human-readable Markdown per file
  → Component graph built: component → service → API → DB table
  → All stored in Supabase
  → Website ready to browse
```

### Flow 2 — Re-sync (manual or scheduled)
```
"Re-sync" button clicked  OR  APScheduler fires at midnight
  → git pull on existing clone
  → git diff to get list of changed files only
  → Re-run parsers on changed files only (not the whole repo)
  → Regenerate docs only for changed files
  → Update component graph
  → Supabase updated → website reflects new state
```

### Flow 3 — User browsing the wiki
```
User searches "authentication"
  → Supabase full-text search returns matching doc pages
  → User clicks "Feature: Authentication"
  → Sees AI-written narrative: how login works, where tokens are stored,
    which Angular component initiates it, which FastAPI endpoint validates it,
    which DB table stores sessions
  → User clicks on PaymentComponent
  → Component Explorer shows:
    - Services injected: [PaymentService]
    - APIs called: [POST /api/pay, GET /api/transactions]
    - DB tables touched: [transactions, users]
```

---

## What parsers extract

### Angular parser (regex-based, `.ts` and `.html` files)
- Component `selector` name
- `@Input()` and `@Output()` properties
- Constructor-injected services (type names)
- `HttpClient` calls: method + URL endpoint
- `router.navigate()` and `routerLink` destinations
- Route definitions: path → component
- Lazy-loaded modules
- `canActivate` guards (which routes are auth-protected)

### FastAPI parser (Python AST, accurate — not regex)
- Router prefix and tags
- Every endpoint: HTTP method, path, function name, auth required, DB usage, response model
- `Depends()` dependencies per endpoint
- Pydantic BaseModel schemas with all field names and types
- SQLAlchemy ORM models: table name, column names, types, primary keys, foreign keys
- Enums

### Component graph (built by cross-referencing both)
```json
{
  "components": {
    "PaymentComponent": {
      "services": ["PaymentService"],
      "api_calls": [{"method": "POST", "endpoint": "/api/pay"}]
    }
  },
  "services": {
    "PaymentService": {
      "api_calls": [{"method": "POST", "endpoint": "/api/pay"}]
    }
  },
  "apis": {
    "POST /api/pay": {
      "fastapi_function": "create_payment",
      "auth_required": true,
      "uses_db": true,
      "db_tables": ["transactions"]
    }
  },
  "tables": {
    "transactions": {
      "class": "Transaction",
      "columns": [...]
    }
  }
}
```

---

## Execution plan — phased (no more blunders)

> **Rule:** Each phase must work completely before starting the next. No combining phases.

### Phase 1 — Skeleton (no AI, no parsers)
**Goal:** Paste URL → see "cloned successfully" on website.
- [ ] Next.js on Vercel: home page + "Add project" form (2 URL inputs + submit)
- [ ] Supabase schema: `projects`, `docs`, `component_graph`, `sync_history`
- [ ] Railway Python worker: `/sync` endpoint that runs `git clone` and returns status
- [ ] Vercel API route: receives form submit → saves to Supabase → calls Railway `/sync`
- [ ] Project list page showing name + sync status

### Phase 2 — FastAPI parser only
**Goal:** Parse a Python backend repo and show raw endpoint data.
- [ ] AST-based FastAPI parser (routers, endpoints, Pydantic, SQLAlchemy)
- [ ] Store parsed JSON in Supabase `docs` table
- [ ] Render "API Docs" page: table of all endpoints with method/path/auth/DB columns
- *No AI yet — just structured data. Proves the pipeline works.*

### Phase 3 — Angular parser
**Goal:** Parse the frontend repo and show raw component data.
- [ ] Regex-based Angular parser (components, services, HTTP calls, routes)
- [ ] Render "Components" list page

### Phase 4 — Component graph
**Goal:** The most valuable page — click a component, see its full chain.
- [ ] Build cross-reference: component → service → API → DB table
- [ ] Component Explorer page (sidebar list + detail panel showing APIs, tables, inputs/outputs)
- *This is the highest-value feature for bug investigation.*

### Phase 5 — AI doc generation
**Goal:** Every component and endpoint has a readable description.
- [ ] Wire Gemini 1.5 Flash with Groq as fallback
- [ ] Generate per-file Markdown: components, services, routers, models
- [ ] Render on detail pages

### Phase 6 — Feature narratives
**Goal:** "How does auth work?" search returns a full explanation.
- [ ] One AI call per project: reads full component graph → identifies major features → writes narratives
- [ ] Features page: list of detected features (Authentication, Payments, User Management, etc.)
- [ ] Feature detail page: end-to-end explanation + all involved components/APIs/tables

### Phase 7 — Search
**Goal:** Type anything, find it.
- [ ] Supabase `tsvector` full-text index on all doc content
- [ ] Global search bar in nav
- [ ] Search results page

### Phase 8 — Auto-update
**Goal:** Wiki stays current without any manual action.
- [ ] APScheduler in Railway: nightly `git pull` + diff + re-parse changed files only
- [ ] Manual "Re-sync" button on project card
- [ ] Sync history log in Supabase

### Phase 9 — ETL parser (your project-specific)
**Goal:** Document the third part of your trading app — the background job.
- [ ] Python parser for ETL scripts: scheduled jobs, data sources, target tables, strategy logic
- [ ] "ETL Pipeline" section in the wiki
- [ ] ETL → DB table graph
- *This is where your trading app's biggest documentation gap lives.*

### Phase 10 — Polish
- [ ] Dark/light theme (Tailwind v4 `@variant dark` fix already identified)
- [ ] Delete project (removes from DB + cloned files on disk)
- [ ] Auth on the wiki if audience grows beyond just you
- [ ] Error handling for failed clones / parse errors

---

## Open decisions (answer before Phase 1 code starts)

1. **Hosting from day one or local first?** — Recommendation: Vercel + Supabase + Railway from day one (same free outcome, no migration pain later). Confirm or push back.
2. **Which repo to test Phase 1 on?** — Recommendation: FastAPI backend first (AST parser is the most reliable piece). Confirm.
3. **Audience size?** — Just you? Me + team? This determines if the wiki itself needs a login.

---

## Key lessons from the previous attempt

- Do not add all features at once. None will work properly.
- Prove each phase end-to-end before building the next layer on top of it.
- The Vercel 60s timeout means cloning and parsing must happen in Railway, not in API routes.
- Tailwind v4 dark mode requires `@variant dark (&:where(.dark, .dark *))` in `globals.css` — without it, `dark:` classes are ignored and only `prefers-color-scheme` works.
- The `* { transition-colors }` global rule causes the entire page to flash on first render — apply it only to interactive elements.
