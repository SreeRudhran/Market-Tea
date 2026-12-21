# Market Tea (`market-tea`)

**Daily market gossip, but with sources.**

Market Tea is a full-stack + AI engineering project that, after the Indian stock market closes each trading day, collects NSE broad-market and sector index data, ranks sectors best-to-worst versus the Nifty 50, explains outlier moves using cited same-day news with a strict verification guardrail, and produces a concise daily digest (dashboard + Telegram/WhatsApp-ready text).

---

## Problem

Every trading day, Indian sectors (PSU Banks, Defence, IT, Pharma, Auto, FMCG, etc.) move in very different directions. A beginner or mutual-fund SIP investor trying to answer *"which sector outperformed today, and why?"* has to check multiple websites, compare numbers manually, and search news separately. Generic AI chatbots often fill the gap with plausible-sounding explanations and no verifiable sources.

## Demo

> Screenshots / GIFs placeholder: add your own captures from `http://localhost:3000` after running locally.
>
> - `docs/today-dashboard.png` — Today page (ranked table, bar chart, cited cards, mutual-fund lens)
> - `docs/history-view.png` — History page with date selector
> - `docs/backtest-evals.png` — Backtest equity curve & Evals metrics

## Features

- **Single-source index registry** (`backend/app/registry.py`) covering **25 NSE indices** (5 broad-market + 20 sector/thematic) with mutual-fund category mappings and news keywords.
- **Pluggable data providers** (`SampleDataProvider` + best-effort `NSEProvider` with cookie warm-up, disk cache, rate limiting, and automatic fallback to clearly labelled sample data).
- **Deterministic core engine** computing `% change`, `relative strength vs Nifty 50 (pp)`, rankings (missing values sorted last), outlier detection (`top 3`, `bottom 3`, `|RS| >= 1.0 pp`), mutual-fund category lens, and WhatsApp/Telegram-ready digest text.
- **6-node AI agent workflow** (LangGraph `StateGraph` with identical sequential fallback) + pluggable LLM providers (`mock`, `openai`, `anthropic`).
- **Citation & numeric guardrail** that strips invented URLs and sentences containing unverified percentages, downgrading to `"No reliable source found for this move."` when unsupported.
- **Scheduling & messaging**: APScheduler local cron + GitHub Actions weekday cron (16:00 IST / 10:30 UTC), working Telegram Bot API sender, and honest WhatsApp provider stub with TODOs.
- **Full Next.js dashboard**: Today (`/`), History (`/history`), Sector Detail (`/sectors/[symbol]`), Backtest (`/backtest`), Evals (`/evals`), and About (`/about`), dark-mode friendly, mobile-responsive, zero emojis, no gradients.

## Architecture

```mermaid
flowchart LR
    A["Providers<br/>(NSE / Sample)"] --> B["compute_rankings<br/>& relative strength"]
    B --> C["detect_outliers<br/>(top3 / bottom3 / RS)"]
    C --> D["retrieve_news<br/>(RSS / dedup)"]
    D --> E["explain_with_citations<br/>(LLM + Guardrail)"]
    E --> F["compose_report<br/>(Digest + JSON)"]
    F --> G["SQLite / Postgres"]
    G --> H["FastAPI (/api/*)"]
    H --> I["Next.js Dashboard"]
    F --> J["Telegram / Digest Copy"]
```

## How the Agent Works

Nodes execute in order inside `backend/app/agent.py`:
1. `fetch_indices` — loads daily closes from `SampleDataProvider` or `NSEProvider` (with fallback).
2. `compute_rankings` — calculates `% change` and `relative_strength_pp` vs Nifty 50; places unavailable indices last.
3. `detect_outliers` — flags top 3, bottom 3, and any sector with `|RS| >= 1.0 pp` (configurable).
4. `retrieve_news` — fetches configurable RSS feeds (`RSS_FEEDS`), deduplicates by URL/title, and matches articles via registry keywords.
5. `explain_with_citations` — generates structured JSON (`ExplanationDraft`), validates with Pydantic (retries once on invalid JSON, falls back to mock), then runs the **citation guardrail**:
   - Every citation URL must exist verbatim in the retrieved article set.
   - Every `%` / `pp` number must match computed values (within `±0.05` tolerance).
   - Unverified citations or sentences with wrong numbers are stripped; if no citation remains, the explanation is downgraded to `"No reliable source found for this move."`.
6. `compose_report` — builds the mutual-fund lens, one-line summary, and plain-text digest, logging run latency, tokens, cost, and guardrail pass/fail to `agent_runs`.

## Tech Stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x (`create_all` for MVP) |
| Database | SQLite (default local/demo), PostgreSQL (`DATABASE_URL` in production/Docker) |
| Agent & LLM | LangGraph (with sequential fallback), pluggable `mock` / `openai` / `anthropic` |
| News | Stdlib XML RSS/Atom parser (`RSSNewsProvider`) behind `NewsProvider` interface |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS, Recharts, lucide-react |
| Scheduling | APScheduler (optional local) + GitHub Actions cron (`30 10 * * 1-5` UTC) |
| Tooling | pip + pinned `requirements.txt`, pytest, Ruff, Docker Compose |

## Run Locally in 3 Commands

### Option A: Manual (zero API keys, offline demo)
```bash
# 1. Backend setup + seed + evals
python -m venv .venv && source .venv/bin/activate && pip install -r backend/requirements.txt && python -m backend.app.seed && python -m evals.run

# 2. Start FastAPI backend
uvicorn backend.app.main:app --reload --port 8000

# 3. Start Next.js frontend (in a new terminal)
cd frontend && npm install && npm run dev
```
Open `http://localhost:3000` (API docs: `http://localhost:8000/docs`).

*(On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1`.)*

### Option B: Docker Compose (Postgres + Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./market_tea.db` | SQLAlchemy DB URL (SQLite or PostgreSQL) |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed frontend origins |
| `OUTLIER_RS_THRESHOLD` | `1.0` | Threshold in pp for `|RS|` outlier flagging |
| `DATA_PROVIDER` | `sample` | `sample` or `nse` |
| `ADMIN_TOKEN` | *(empty)* | Optional token protecting `POST /api/reports/run` (`X-Admin-Token`) |
| `LLM_PROVIDER` | `mock` | `mock`, `gemini`, `openai`, or `anthropic` |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | *(empty)* / `gemini-3.5-flash-lite` | Gemini settings when `LLM_PROVIDER=gemini` |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | *(empty)* / `gpt-4o-mini` | OpenAI settings when `LLM_PROVIDER=openai` |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | *(empty)* / `claude-3-5-haiku-latest` | Anthropic settings when `LLM_PROVIDER=anthropic` |
| `RSS_FEEDS` | *(empty)* | Comma-separated RSS/Atom feed URLs |
| `ENABLE_SCHEDULER` | `false` | Enables local APScheduler (Mon–Fri 16:00 IST) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | *(empty)* | Optional Telegram Bot API delivery |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend URL used by the Next.js frontend |

## Data Sources & Limitations

- **`data/sample_2026-12-21.csv`**: contains **only** the 5 verified sample values (Nifty 50 close `25562.55` / `-0.65%`, Nifty India Defence `+1.40%`, Nifty IT `+0.15%`, Nifty PSU Bank `-4.30%`, Nifty Pharma `-1.47%`). All other 20 indices are marked `unavailable`.
- **`data/synthetic_history.csv`**: a **SYNTHETIC** 60-trading-day seeded random walk (`seed=42`). Used purely so charts, history pages, and the backtest render in offline demo mode. Always labelled as synthetic in the UI.
- **`NSEProvider`**: targets NSE's public `/api/allIndices` endpoint. Because NSE uses bot protection and frequently blocks cloud/CI IPs, failures gracefully fall back to `SampleDataProvider` with a visible sample-data badge.
- **News**: RSS feeds are optional (`RSS_FEEDS`). When unconfigured or offline, the agent never invents articles and explicitly states no verified source was found.
- **WhatsApp**: provided as an honest stub (`WhatsAppSenderStub`) with TODOs for Meta WhatsApp Cloud API / Twilio.

## Evaluation Results

Measured by running `python -m evals.run` on the 10-case fixture (`evals/dataset.json`) in `mock` mode (`deterministic-template-v1`):

| Metric | Measured Value |
| --- | --- |
| Ranking exact match | `100.0%` |
| Outlier precision | `97.44%` |
| Outlier recall | `100.0%` |
| Citation validity | `100.0%` (9 / 9 citations) |
| Unsupported claim rate | `0.0%` (0 / 39 explanations) |
| Avg latency per case | `0.71 ms` |
| Est. LLM cost per report | `$0.00` |

> Re-run `python -m evals.run` after switching `LLM_PROVIDER` to `openai` or `anthropic` to measure real-model accuracy, latency, and cost.

## Backtest Summary & Caveats

The `top3_weekly` simulation rebalances every 5 trading days into the top-3 sectors by trailing 20-day relative strength vs Nifty 50 (equal weight), applying a flat 10 bps turnover cost. It runs on the **synthetic 60-day dataset** by default and is explicitly labelled in the UI. Past performance is not indicative of future results; taxes, slippage, and survivorship bias are not fully modelled.

## Project Structure

```text
market-tea/
  backend/      FastAPI app, registry, providers, core logic, agent, backtest, scheduler
  frontend/     Next.js (App Router) dashboard + Recharts visualizations
  data/         Verified sample snapshot + clearly labelled synthetic history
  evals/        Hand-labelled fixture + runner + measured results.json
  tests/        32 pytest tests across core, API, providers, guardrail, backtest & evals
  .github/      CI workflow + scheduled weekday ingestion workflow
  docker-compose.yml
  .env.example
  README.md
  LICENSE
```

## Roadmap

- Add Alembic migrations if the schema evolves beyond MVP.
- Add real historical NSE bhavcopy/index archive ingestion for non-synthetic backtests.
- Implement `WhatsAppSender` via Meta WhatsApp Cloud API.
- Add live LLM eval benchmarks comparing `gpt-4o-mini` vs `claude-3-5-haiku-latest`.

## Disclaimer & License

Market Tea is an educational portfolio project for informational summaries only. **Not financial advice.** No buy, sell, or hold recommendations; mutual-fund lens mappings are index-based, not same-day NAVs.

Licensed under the [MIT License](LICENSE).

---

## Resume Bullets (fill in your own real metrics where bracketed)

- Built **Market Tea**, an end-of-day Indian sector-intelligence pipeline and Next.js dashboard tracking 25 NSE indices with relative-strength ranking, outlier detection, and automated Telegram/digest generation.
- Engineered a 6-node **LangGraph** explanation agent with a deterministic **citation & numeric verification guardrail** that achieved `[X]%` citation validity and `[Y]%` unsupported-claim rate on a 10-case evaluation suite (0% hallucinations in mock mode).
- Designed pluggable data (`NSE` with graceful fallback + offline sample), news (RSS/Atom), and LLM (`mock`/`OpenAI`/`Anthropic`) provider interfaces backed by FastAPI, SQLAlchemy 2.x (SQLite/PostgreSQL), Docker Compose, and GitHub Actions CI/cron.
