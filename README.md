# CV Tailor

Build one detailed professional profile once, paste a job posting, get a CV tailored to its keywords, tone and most-valued experience, plus a **match score** and a **gap report**. Built for the LATAM market (Spanish and English from day one).

**Core promise: it never invents qualifications.** It only selects, orders and rewords facts already in your profile. AI rewrites that add numbers or skills not in the source are rejected automatically (`app/guard.py`).

## Requirements
Python 3.11+ and `make`. No API key needed: with no provider configured the app runs offline in deterministic `mock` mode.

## Hosting
Not a Vercel fit: it is a long-running FastAPI server that keeps the profile on local disk (`CV_DATA_DIR`) and can shell out to `claude`. Run it locally (below), or on any VM/container host (Render, Fly.io, Railway, a VPS) with a persistent volume for `data/`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and `CV_LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` for real LLM output. Set `CV_BASIC_AUTH_PASSWORD`: there is one shared profile and no per-user accounts.

## Quick start
```bash
make install            # creates .venv and installs requirements.txt
cp .env.example .env    # optional: choose an LLM provider (default: auto)
make run                # http://localhost:8000
make test               # pytest
make eval               # keyword match: tailored vs generic CV on 20 postings
```
## LLM providers (no API key required)
Choose with `CV_LLM_PROVIDER` (default `auto`). The active provider is shown in the UI badge and in `GET /api/health` (`provider`, `model`, `mode`).

| value | what it does |
|---|---|
| `auto` | `anthropic` if `ANTHROPIC_API_KEY` is set, else `claude-cli` if `claude --version` works, else `ollama` if `localhost:11434` answers, else `mock` |
| `claude-cli` | runs `claude -p` as a subprocess with your own Claude Code login: no tools, no session, no settings/CLAUDE.md (neutral temp cwd), JSON-only prompt, timeout (`CV_LLM_TIMEOUT`, default 120s), robust JSON extraction. Only the posting text (parsing) or posting keywords + your skills/summary/bullet texts (tailoring) are sent; contact details never are. Optional `CV_CLI_MODEL`. |
| `ollama` | HTTP to `CV_OLLAMA_HOST` (default `http://localhost:11434`), model `CV_OLLAMA_MODEL` (else gemma3:1b / first installed). Small local models mostly produce rewrites the guard rejects; expect near-mock output. |
| `anthropic` | Anthropic SDK with `ANTHROPIC_API_KEY`, model `CV_MODEL` |
| `mock` | deterministic, offline |

Whatever the provider, its output is untrusted: every rewrite passes `app/guard.py` (no new numbers or skills) or is discarded, and any provider error (timeout, bad JSON, not installed) silently falls back to the deterministic result.

**ToS caveat for `claude-cli`:** it uses the owner's own Claude Code login. That is fine for personal use of this tool by its owner. It is NOT appropriate for serving other users in production (it would route their requests through one personal subscription); for a hosted product use the `anthropic` provider with an API key. Anyone who can reach a publicly exposed instance also spends the owner's quota, so keep the password private.

## UI
Amber-phosphor CRT dossier terminal (cassette-futurism): scanlines, blinking cursor, double-line boxed panels, boot-log wizard, 20-segment LED gauges for match score and keyword coverage, requirement gap report as an `[OK]/[WARN]/[FAIL]` diagnostics readout. Plain HTML/CSS/JS, no build. `prefers-reduced-motion` disables flicker, cursor blink and boot reveal; focus outlines are high-contrast. PDF/DOCX exports are untouched (plain ATS layout).

## Public access (personal demo)
`scripts/start-public.sh` runs `scripts/watchdog.sh`, which restarts the app or the tunnel if either dies or the public URL stops answering; the current URL is in `logs/public_url.txt` and changes after a tunnel restart. `stop-public.sh` only kills PIDs it recorded (other cloudflared tunnels on the host are left alone).

`scripts/start-public.sh` starts the app on a free local port plus a `cloudflared` quick tunnel (both detached, logs in `./logs`), prints the `https://*.trycloudflare.com` URL, and generates `CV_BASIC_AUTH_PASSWORD` in `.env` if missing. All routes require HTTP basic auth (user `CV_BASIC_AUTH_USER`, default `cv`). `scripts/stop-public.sh` stops both. Quick-tunnel URLs change on every start and have no uptime guarantee; this is single-user, one shared profile, no rate limiting.

To try it fast: load `eval/sample_profile.json` into the profile (`curl -X PUT localhost:8000/api/profile -H 'content-type: application/json' -d @eval/sample_profile.json`), then paste a posting on the "Job posting" tab.

## Flow
1. **Profile** (guided, ~14 min): about you, experience with measurable achievements, skills, projects, education. Live nudges when an achievement has no number.
2. **Job posting**: paste text; parser extracts requirements (must/nice), keywords, seniority, tone.
3. **Result**: match score, keyword coverage, per-requirement status with your evidence, related experience to cite, and how to close each gap honestly; tailored CV preview; PDF and DOCX download.
4. **Paid tier (stub)**: cover letter and interview prep, enabled with `CV_PAID_TIER=1`.

## Layout
```
app/main.py        FastAPI routes          app/parser.py    posting parser (heuristic + optional LLM)
app/schemas.py     profile/posting/CV      app/scoring.py   match score + gap report
app/tailor.py      tailoring engine        app/guard.py     anti-fabrication checks
app/export.py      PDF + DOCX              app/premium.py   paid-tier stubs
app/onboarding.py  steps, % and lint       app/llm.py       provider layer (claude-cli/ollama/anthropic/mock)
app/text.py        EN/ES skill lexicon     app/locales/     es.json, en.json
app/static/        vanilla JS frontend     eval/            harness stub, 20 postings, sample profile
```

## API
`GET /api/health` · `GET|PUT /api/profile` · `GET /api/onboarding` · `GET /api/i18n/{es|en}` · `POST /api/parse-job` · `POST /api/analyze` (`{posting_text, lang?}` -> posting + match + cv) · `POST /api/export/{pdf|docx}` (`{cv}`) · `POST /api/premium/{cover-letter|interview-prep}` (402 unless `CV_PAID_TIER=1`).

## Config (env or `.env`)
`CV_LLM_PROVIDER` · `ANTHROPIC_API_KEY` · `CV_MODEL` · `CV_CLI_MODEL` · `CV_CLAUDE_BIN` · `CV_OLLAMA_HOST` · `CV_OLLAMA_MODEL` · `CV_LLM_TIMEOUT` · `CV_BASIC_AUTH_USER/PASSWORD` (auth on when password set) · `CV_DATA_DIR` (default `./data`) · `CV_PAID_TIER` (0/1).

## Limits of this scaffold
Single user, JSON-file storage, optional basic auth only, synthetic eval postings, small skill lexicon, paid features are stubs. See `PLAN.md` for the roadmap.
