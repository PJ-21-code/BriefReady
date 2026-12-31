# BriefReady

BriefReady turns one pasted client request (from email or chat) into a verified review, an editable project brief, a deliverables checklist, and prioritized questions for the client — with no login and no third-party integrations.

## Core Rules

1. Every point is labelled **Confirmed**, **Unclear**, or **Missing**.
2. **No quote, no Confirmed.** Extracted `Confirmed` and `Unclear` items must quote the pasted request word for word. The backend verifies every quote and computes `[start, end]` character offsets; invented or empty quotes are dropped, and vague quotes are downgraded to `Unclear`.
3. Never present assumptions as facts — unknown fields read **"To be confirmed"**.
4. The brief summary and deliverables checklist use only quoted **Confirmed** points.
5. Points confirmed or added by hand in the UI are shown separately as **"Confirmed by user"**.
6. Pasted request text is treated strictly as untrusted data, never as instructions to the model.

## Privacy

- BriefReady keeps your pasted request and edits in React state only (no `localStorage`, no `sessionStorage`).
- The database stores **reference tables** (`vague_terms`, `checklist_items`) and **anonymous counts only** (`review_stats`: timestamp, confirmed/unclear/missing counts, and `ai` or `rules` mode).
- Request text, quotes, briefs, names, and IP addresses are never written to the database, logs, or error responses.
- Rate limiting (`slowapi`, 20 requests/minute per IP on `POST /api/review`) operates in memory only.
- Paste notice reminder: pasted text is sent to the configured AI service (Gemini) when `GEMINI_API_KEY` is set. Remove names, phone numbers, and passwords first.

## Architecture Diagrams

### 1. End-to-End System Architecture

```mermaid
flowchart LR
    U["User (Desktop or Phone)"] --> FE["React + Vite Frontend (Vercel / localhost:5173)"]
    subgraph FrontendState["In-Memory React State Only"]
        S1["1. Paste"] --> S2["2. Review"] --> S3["3. Edit"] --> S4["4. Send"]
    end
    FE --- FrontendState

    FE -- "POST /api/review (JSON text)" --> API["FastAPI Backend (Render / localhost:8000)"]
    subgraph Guardrails["API Guardrails"]
        CORS["CORS (ALLOWED_ORIGINS)"]
        RL["slowapi Rate Limit (20/min, in-memory)"]
        ERR["Sanitized 422 / 500 Errors (no text echo)"]
    end
    API --- Guardrails

    API -- "Structured JSON request" --> AI["Google Gemini API (google-genai / gemini-helium)"]
    AI -- "Extracted items or error" --> PIPE["Quote Checker & Rules Engine"]
    API -- "Read rules & write counts only" --> DB["SQLAlchemy + psycopg (SQLite dev / PostgreSQL Render)"]

    subgraph Tables["Stored Data (No Text, Quotes, or IPs)"]
        T1["vague_terms"]
        T2["checklist_items"]
        T3["review_stats"]
    end
    DB --- Tables
```

### 2. Review Pipeline & Hard Rules (`POST /api/review`)

```mermaid
flowchart TD
    IN["Incoming text (10-5000 chars)"] --> VAL{"ReviewRequest validation"}
    VAL -- "Invalid / blank / too long" --> E422["Return 422 (strip Pydantic input field)"]
    VAL -- "Valid" --> KEY{"GEMINI_API_KEY configured?"}

    KEY -- "No" --> RULES_ONLY["mode = rules (no AI items)"]
    KEY -- "Yes" --> CALL["Call Gemini with client_request data tags & anti-injection system prompt"]

    CALL -- "Timeout / quota / bad JSON" --> RULES_ONLY
    CALL -- "Valid JSON" --> PVAL["Pydantic ExtractionResult validation"]
    PVAL -- "ValidationError" --> RULES_ONLY
    PVAL -- "OK (mode = ai)" --> QC["Quote Checker: verify exact substring & compute start/end"]

    QC -- "Empty or invented quote" --> DROP["DROP item (never keep without real quote)"]
    QC -- "Verified quote" --> VAGUE["Whole-word case-insensitive vague-term match"]
    RULES_ONLY --> VAGUE

    VAGUE --> GUARD["Deadline guard: vague timing words ('quickly', 'ASAP', 'soon', 'fast') cannot cover deadline"]
    GUARD --> DOWN["Downgrade vague 'Confirmed' items to 'Unclear'"]
    DOWN --> CHECK["Checklist coverage (10 seeded items)"]
    CHECK -- "Not covered by verified Confirmed item" --> MISS["Emit Missing: 'To be confirmed'"]
    CHECK -- "Covered" --> QGEN["Build & rank questions (price & deadline first; 'Other' always allowed)"]
    MISS --> QGEN

    QGEN --> STAT["Insert anonymous counts only into review_stats"]
    STAT --> OUT["Return mode, items, questions"]
```

### 3. Request Sequence (AI Mode vs. Rules Fallback)

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend (React)
    participant API as FastAPI (/api/review)
    participant AI as Gemini API
    participant DB as Database (SQLite/Postgres)

    User->>FE: Paste request & click "Review request"
    FE->>API: POST /api/review { text }
    API->>DB: SELECT vague_terms, checklist_items
    DB-->>API: Reference rules

    alt GEMINI_API_KEY set & call succeeds
        API->>AI: generate_content(data tags, schema)
        AI-->>API: Structured JSON items
        API->>API: Verify quotes, match vague terms, check checklist
        Note over API: mode = "ai"
    else No key, timeout, quota, or bad JSON
        API->>API: Match vague terms & missing checklist only
        Note over API: mode = "rules"
    end

    API->>DB: INSERT review_stats (counts + mode only)
    API-->>FE: { mode, items, questions }
    alt mode == "rules"
        FE-->>User: Show "AI extraction was unavailable" banner
    end
    FE-->>User: Display original text beside labelled points
```

### 4. Database Schema (No Personal Data or Request Text)

```mermaid
erDiagram
    vague_terms {
        int id PK
        string term UK "e.g. modern, quickly, ASAP, etc."
        string question "Clarifying multiple-choice prompt"
        json options "Choices (UI/rules always allow Other)"
    }

    checklist_items {
        int id PK
        string key UK "deadline, budget, pages, features..."
        string label "Human-readable name"
        string question "Follow-up question if missing"
        int priority "1 = highest price/deadline impact"
    }

    review_stats {
        int id PK
        datetime created_at "UTC timestamp"
        int confirmed_count
        int unclear_count
        int missing_count
        string mode "ai or rules"
    }
```

### 5. Frontend User Workflow (Session in React State Only)

```mermaid
stateDiagram-v2
    [*] --> Paste
    Paste --> Review : Valid request reviewed
    Review --> Paste : New request
    Review --> Edit : Edit brief & checklist
    Edit --> Review : Back to review
    Edit --> Send : Review questions
    Send --> Edit : Back to edit

    state Review {
        [*] --> Highlight
        Highlight : Click point to highlight quote (start to end)
        Highlight : Filter All / Confirmed / Unclear / Missing / Confirmed by user
    }

    state Edit {
        [*] --> Separate
        Separate : Quoted Confirmed feeds brief & checklist
        Separate : Manual edits labelled Confirmed by user
        Separate : Unknown fields read To be confirmed
    }

    state Send {
        [*] --> Share
        Share : Top 5 questions shown + expand rest
        Share : Copy brief & Copy questions (with fallback)
    }
```

## Project Structure

```text
BriefReady/
  .gitignore
  README.md
  backend/
    .env.example
    requirements.txt
    app/
      main.py, config.py, database.py, models.py, schemas.py, seed.py
      services/ extractor.py, quote_checker.py, rules.py
    scripts/ eval_accuracy.py
    tests/
      sample_requests.json
      test_health.py, test_database.py, test_rules.py, test_review_api.py
  frontend/
    .env.example
    package.json
    index.html
    vite.config.js
    src/
      api.js, App.jsx, styles.css
      components/ PasteScreen.jsx, ReviewScreen.jsx, EditScreen.jsx, SendScreen.jsx, StatusBadge.jsx
      utils/ format.js
```

## Local Setup & Run

### 1. Backend (Python 3.11+, FastAPI, SQLite for dev)

Windows PowerShell:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS / Linux:
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and paste your own `GEMINI_API_KEY` (never commit `backend/.env`):
```env
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-helium
DATABASE_URL=sqlite:///./briefready.db
ALLOWED_ORIGINS=http://localhost:5173
```

Start the API (creates tables and idempotently seeds `vague_terms` and `checklist_items` on startup):
```powershell
uvicorn app.main:app --reload
```
Health check: http://localhost:8000/api/health → `{"status":"ok"}`.

If `GEMINI_API_KEY` is blank, times out, hits quota, or returns invalid JSON, BriefReady automatically falls back to **rules-only mode** (`mode: "rules"`) and displays a notice in the UI.

### 2. Frontend (React + Vite)

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```
*(If PowerShell blocks `npm.ps1`, use `npm.cmd install` and `npm.cmd run dev`.)*

Open http://localhost:5173, click **Load bakery sample**, and click **Review request**.

`frontend/.env.example`:
```env
VITE_API_URL=http://localhost:8000
```
Never put API keys or secrets in any `VITE_` variable.

## Running Tests & Accuracy Evaluation

Unit & API tests (mocked model, isolated temporary SQLite database):
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

Frontend production build:
```powershell
cd frontend
npm run build
```

Live Gemini accuracy report against the 20 requests in `backend/tests/sample_requests.json` (requires `GEMINI_API_KEY` in `backend/.env`; never modifies expected labels):
```powershell
cd backend
.\.venv\Scripts\python.exe scripts\eval_accuracy.py
```

## Deployment (Render + Vercel)

```mermaid
flowchart LR
    Browser["User Browser"] --> Vercel["Vercel (Static Frontend: frontend/dist)"]
    Vercel -- "VITE_API_URL" --> RenderAPI["Render Web Service (FastAPI, free tier, sleeps when idle)"]
    subgraph SameRegion["Same Render Region"]
        RenderAPI -- "Internal DATABASE_URL" --> RenderDB["Render PostgreSQL (free tier, expires after 30 days)"]
    end
    RenderAPI -- "GEMINI_API_KEY" --> Gemini["Google Gemini API (gemini-helium)"]
```

### Backend & PostgreSQL on Render
1. Create a **Render free PostgreSQL** database.
2. Create a **Render Web Service** connected to this repository in the **same region** as the database.
   - Root Directory: `backend`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. In the Render Web Service's **Environment** settings, set (never commit these values):
   - `DATABASE_URL` = the PostgreSQL **Internal Database URL** (BriefReady automatically converts `postgresql://` to `postgresql+psycopg://` and enables `pool_pre_ping`)
   - `GEMINI_API_KEY` = your Google Gemini API key
   - `GEMINI_MODEL` = `gemini-helium`
   - `ALLOWED_ORIGINS` = your Vercel frontend URL (e.g. `https://your-app.vercel.app`)
4. Tables and seed data are created automatically on startup and are safe to re-run on restarts.

### Frontend on Vercel
1. Import this repository into **Vercel** with Root Directory set to `frontend`.
2. Build Command: `npm run build` · Output Directory: `dist`.
3. Set the environment variable:
   - `VITE_API_URL` = your Render backend URL (e.g. `https://your-api.onrender.com`, no trailing slash).
4. After Vercel assigns the production URL, make sure it matches `ALLOWED_ORIGINS` on Render and redeploy the backend if updated.

## Limitations

- **Render free tier:** The free PostgreSQL database **expires 30 days after creation**, and the free backend **sleeps when idle** (the first request after idling can take 30–60 seconds to wake up).
- **Rules-only fallback:** Without a valid Gemini API key (or during timeouts/quota limits), BriefReady detects seeded vague terms and missing checklist items only and labels nothing `Confirmed`.
- **Single-request, in-memory sessions:** No accounts, saved briefs, email/chat integrations, or multi-message threads. Refreshing the browser clears the current session.
- **Input limit:** Requests must be between 10 and 5,000 characters.
- **Live AI accuracy:** `backend/scripts/eval_accuracy.py` has not been run here because no `GEMINI_API_KEY` is configured in the workspace.
- **Concrete-date heuristic:** Checklist coverage checks that vague timing words (`quickly`, `ASAP`, `soon`, `fast`) without concrete date indicators never mark `deadline` as covered; unusual phrasing in dates may still warrant human review.
- **Before committing:** Always run `git status` and confirm `.env`, `.venv/`, `*.db`, `dist/`, and `node_modules/` are not listed.
