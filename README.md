<div align="center">

# Market Tea

**Daily market gossip, but with sources.**

An automated end-of-day Indian equity sector-intelligence agent and dashboard. Every weekday after the NSE close, it ranks 20 sector indices against the Nifty 50, retrieves same-day financial news, explains standout moves with a strict citation guardrail, and publishes a concise digest.

**[Live Demo](https://market-tea.vercel.app)** &nbsp;·&nbsp; **[API Docs](https://market-tea-api.onrender.com/docs)** &nbsp;·&nbsp; **[Architecture](#architecture)** &nbsp;·&nbsp; **[Eval Results](#evaluation-results)** &nbsp;·&nbsp; **[Run Locally](#run-locally)**

![CI](https://github.com/SreeRudhran/Market-Tea/actions/workflows/ci.yml/badge.svg)
![Daily Ingestion](https://github.com/SreeRudhran/Market-Tea/actions/workflows/daily_ingest.yml/badge.svg)
![License: MIT](https://img.shields.io/badge/license-MIT-cc785c)
![Python 3.12](https://img.shields.io/badge/python-3.12-3d3d3a)
![Next.js 14](https://img.shields.io/badge/next.js-14-141413)

</div>

---

## Why Market Tea?

Every trading day, Indian sectors — PSU Banks, Defence, IT, Pharma, Metal, Cement — move sharply in opposite directions. Beginners and mutual-fund SIP investors checking *"which sector led today, and why?"* usually bounce across multiple sites to compare numbers and search headlines separately. Generic chatbots fill that gap with plausible explanations and no verifiable links.

**Market Tea automates the entire flow with zero hallucinated sources:**

1. Collects daily closing data for **25 NSE indices** (5 broad-market + 20 sector/thematic) from official NSE endpoints & archives.
2. Computes daily `% change`, relative strength vs **Nifty 50** (percentage points), market breadth, and standout movers (`|RS| >= 1.00 pp`).
3. Fetches same-day headlines from **Economic Times**, **Mint**, and **Moneycontrol** RSS feeds, deduplicates them, and matches via word-boundary regex against registry keywords.
4. Runs a **6-node LangGraph workflow** with **Gemini (`gemini-3.5-flash-lite`)** (or OpenAI / Anthropic / offline `mock` mode).
5. Enforces a **deterministic citation & numeric guardrail** that strips invented URLs and unverified percentages — returning *"No reliable source found for this move."* instead of guessing.
6. Serves a **warm-editorial Next.js dashboard** (inspired by `DESIGN.md`) with unified **`Today · 1W · 1M · 3M · 6M · 1Y`** filters, sector history charts, backtest, evals, and a copyable WhatsApp/Telegram digest.

---

## Live Production Stack

| Layer | Service | Role |
| --- | --- | --- |
| **Frontend** | [Vercel](https://market-tea.vercel.app) | Next.js 14 (App Router), TypeScript, Tailwind CSS, Recharts |
| **Backend API** | Render (Docker) | FastAPI, Pydantic v2, SQLAlchemy 2.x, LangGraph agent |
| **Database** | Supabase (PostgreSQL) | Stores **252+ real NSE trading days** (`2025-12-11` onward) + daily reports & run telemetry |
| **LLM** | Google Gemini API | `gemini-3.5-flash-lite` via REST (`~$0.0002–$0.0006` / report) |
| **News** | Public Indian RSS | Economic Times, Mint, Moneycontrol (zero API keys) |
| **Automation** | GitHub Actions | Scheduled cron Mon–Fri `16:00 IST` (`10:30 UTC`) writing directly to Supabase |

> **Offline-first demo:** anyone cloning this repository can run the full app locally with **zero API keys** using `DATA_PROVIDER=sample` and `LLM_PROVIDER=mock`.

---

## Screenshots

> Capture these from [market-tea.vercel.app](https://market-tea.vercel.app) and drop them in `docs/` to complete the visual showcase:
>
> - `docs/today.png` — Daily Briefing (masthead, KPI strip, Top 5 vs Bottom 5 chart, ranked table, cited cards)
> - `docs/history.png` — Period performance (`1W · 1M · 3M · 6M · 1Y`) & archive briefing picker
> - `docs/backtest-evals.png` — Sector-rotation backtest equity curve & citation guardrail evals

---

## Architecture

```mermaid
flowchart LR
    Cron["GitHub Actions Cron<br/>(Mon–Fri 16:00 IST)"] --> Pipe["6-Node Agent Workflow<br/>(LangGraph)"]
    NSE["NSE India API &<br/>Daily CSV Archives"] --> Pipe
    RSS["ET / Mint / Moneycontrol<br/>RSS Feeds"] --> Pipe
    Pipe --> Guard["Gemini / Mock LLM +<br/>Citation & Number Guardrail"]
    Guard --> DB[("Supabase PostgreSQL<br/>(SQLite locally)")]
    DB --> API["FastAPI Backend<br/>(Render)"]
    API --> UI["Next.js Dashboard<br/>(Vercel)"]
    Pipe --> TG["Telegram / WhatsApp-ready Digest"]
```

### The 6-Node Agent Pipeline (`backend/app/agent.py`)

`fetch_indices` → `compute_rankings` → `detect_outliers` → `retrieve_news` → `explain_with_citations` → `compose_report`

- **Citation & Numeric Guardrail (`backend/app/guardrail.py`)**:
  - Every citation URL must exist verbatim in the retrieved RSS article set.
  - Every `%` / `pp` number mentioned in the explanation must match computed index figures (within `±0.05` rounding tolerance).
  - Unverified URLs or sentences with mismatched numbers are stripped automatically. If no verified citation remains, the sector is downgraded to `"No reliable source found for this move."` and collapsed into a compact UI note.
- **Graceful Degradation**:
  - If NSE blocks a request, `NSEProvider` falls back to clearly labelled sample data (`is_sample=true`).
  - If Gemini returns a transient `503` or invalid JSON, the provider retries once and falls back to `MockLLMProvider` without crashing the report.

---

## Dashboard Pages

| Route | What it shows |
| --- | --- |
| `/` | Today's briefing: Nifty 50 close, sector coverage (`20/20`), market breadth, Top 5 leading/lagging, unified **`Today · 1W · 1M · 3M · 6M · 1Y`** chart & ranked table, cited explanations, mutual-fund lens, Copy Digest |
| `/history` | Period performance rankings (`1W · 1M · 3M · 6M · 1Y`) + archive selector for any stored trading day |
| `/sectors/[symbol]` | 60-day normalized line chart vs Nifty 50 (base = 100) and recent daily closes |
| `/backtest` | `top3_weekly` sector-rotation simulation (trailing 20-day RS, 10 bps turnover cost) vs Nifty 50 buy-and-hold with explicit caveats |
| `/evals` | Live metrics read from `evals/results.json` with plain-English explanations |
| `/about` | Problem statement, architecture diagram, honest limitations, disclaimer |

---

## Evaluation Results

Measured by `python -m evals.run` on the 10-case fixture (`evals/dataset.json`) in offline `mock` mode (`deterministic-template-v1`):

| Metric | Measured Value |
| --- | --- |
| Ranking exact match | **`100.0%`** |
| Outlier precision | **`97.44%`** |
| Outlier recall | **`100.0%`** |
| Citation validity | **`100.0%`** (`9 / 9` citations) |
| Unsupported claim rate | **`0.0%`** (`0 / 39` explanations) |
| Avg latency / report | **`0.71 ms`** |
| Est. LLM cost / report | **`$0.00`** *(~$0.0002–$0.0006 with `gemini-3.5-flash-lite`)* |

> Re-run `python -m evals.run` with `LLM_PROVIDER=gemini|openai|anthropic` to benchmark live models against this baseline.

---

## Run Locally

### Option A — Manual (zero API keys, offline demo)

```bash
# 1. Backend setup, seed & evals
python -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
python -m backend.app.seed
python -m evals.run

# 2. Start FastAPI backend
uvicorn backend.app.main:app --reload --port 8000

# 3. Start Next.js frontend (new terminal)
cd frontend && npm install && npm run dev
```

Open **http://localhost:3000** (API docs: **http://127.0.0.1:8000/docs**).

### Optional: Backfill 1 Year of Real NSE Archives

```bash
python -m backend.app.backfill_nse --trading-days 252
```

### Option B — Docker Compose (PostgreSQL + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

---

## Environment Variables

Secrets live strictly in `.env` (local), GitHub Actions Secrets (cron), and platform environment dashboards (Render / Vercel) — never in Git.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./market_tea.db` | SQLite locally or Supabase/PostgreSQL URI in production |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed frontend origins |
| `OUTLIER_RS_THRESHOLD` | `1.0` | Percentage-point threshold for `|RS|` standout flagging |
| `DATA_PROVIDER` | `sample` | `sample` or `nse` |
| `ADMIN_TOKEN` | *(empty)* | Optional `X-Admin-Token` guard for `POST /api/reports/run` |
| `LLM_PROVIDER` | `mock` | `mock`, `gemini`, `openai`, or `anthropic` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | *(empty)* / `gemini-3.5-flash-lite` | Google Gemini REST API config |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | *(empty)* / `gpt-4o-mini` | OpenAI config |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | *(empty)* / `claude-3-5-haiku-latest` | Anthropic config |
| `RSS_FEEDS` | *(empty)* | Comma-separated RSS/Atom feed URLs |
| `ENABLE_SCHEDULER` | `false` | Optional local APScheduler (`Mon–Fri 16:00 IST`) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | *(empty)* | Optional Telegram Bot API delivery |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | Backend base URL used by Next.js |

---

## Repository Structure

```text
market-tea/
├── backend/
│   ├── app/
│   │   ├── agent.py          # 6-node LangGraph workflow + sequential fallback
│   │   ├── backfill_nse.py   # Official NSE archive CSV backfill (up to 1Y)
│   │   ├── backtest.py       # Weekly top-3 sector rotation simulation
│   │   ├── core.py           # Pure ranking, RS, outlier, MF lens & digest logic
│   │   ├── guardrail.py      # URL & numeric verification guardrail
│   │   ├── llm.py            # Mock / Gemini / OpenAI / Anthropic providers
│   │   ├── main.py           # FastAPI routes & OpenAPI schema
│   │   ├── messaging.py      # Telegram sender + honest WhatsApp stub
│   │   ├── news.py           # RSS/Atom XML parser + word-boundary matcher
│   │   ├── pipeline.py       # Orchestrates run + DB persistence + telemetry
│   │   ├── providers.py      # SampleDataProvider + NSEProvider with fallback
│   │   └── registry.py       # Single source of truth for 25 NSE indices
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                 # Next.js 14 App Router + Tailwind + Recharts
├── data/                     # Verified sample snapshot + clearly labelled synthetic CSV
├── evals/                    # 10-case fixture, runner, and measured results.json
├── tests/                    # 33 pytest unit & integration tests
├── .github/workflows/        # CI + scheduled weekday 16:00 IST ingestion cron
├── DESIGN.md                 # Warm-editorial design tokens & typography guide
├── render.yaml               # One-click Render Blueprint for FastAPI backend
├── docker-compose.yml
└── .env.example
```

---

## Honest Limitations & Disclaimer

- **NSE availability:** NSE's public endpoints may rate-limit or block cloud IPs; the app degrades gracefully to cached or sample data with a visible badge.
- **Same-day news scope:** `Why sectors moved` and `Mutual-fund category lens` reflect today's session only (RSS feeds do not supply multi-month historical news).
- **Backtest caveats:** Models a flat `10 bps` turnover cost; excludes slippage, taxes, exit loads, and survivorship bias. Past performance does not indicate future returns.
- **Not financial advice:** Market Tea is an educational portfolio project for informational summaries only. No buy, sell, or hold recommendations; mutual-fund lens mappings are index-based, not same-day NAVs.
- **WhatsApp:** `WhatsAppSenderStub` is an intentional stub with TODOs for Meta Cloud API / Twilio — copy-digest works from the dashboard, and Telegram delivery is live when configured.

---

## License

Licensed under the [MIT License](LICENSE).

---

## Resume Highlights

- Built and deployed **Market Tea** (`market-tea.vercel.app`), an automated end-of-day Indian equity sector-intelligence app tracking **25 NSE indices** across **252 real trading days** on **Next.js 14 (Vercel)**, **FastAPI (Render Docker)**, and **PostgreSQL (Supabase)**.
- Engineered a **6-node LangGraph agent** with **Gemini (`gemini-3.5-flash-lite`)**, live Indian financial RSS ingestion (word-boundary regex matching), and a deterministic **citation & numeric guardrail** achieving **`100%` citation validity** and **`0%` unsupported-claim rate** on a 10-case eval suite (`$0.0002–$0.0006` / live report).
- Implemented automated weekday ingestion via **GitHub Actions cron** (`Fallback: False`), **33 pytest unit/integration tests**, graceful provider fallbacks, and a weekly sector-rotation **backtest** with transaction-cost modelling and explicit risk caveats.
