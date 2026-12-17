# CV Tailor - Project Plan

**Idea:** build one detailed professional profile once; paste a job posting; get a CV tailored to its keywords, tone and most-valued experience, plus a match score and a gap report. Target market: LATAM (Spanish first-class, English equal, from day one).

## Principles
1. **Never invent.** The engine selects, orders and rewords REAL profile facts. Every AI rewrite passes `app/guard.py` (no new numbers, no new skills/technologies) or is discarded.
2. **Works with no API key.** `CV_LLM_PROVIDER=auto|claude-cli|ollama|anthropic|mock` (`app/llm.py`). Mock is deterministic and offline; claude-cli (owner's own login, personal use only, not for serving users) / ollama / anthropic upgrade wording and parsing. The guard applies to every provider and any provider error falls back to deterministic output. Hosted product => `anthropic` provider.
3. **ATS first.** Single column, real text, standard headings, no tables/images.
4. **Bilingual by construction.** One locale file per language drives UI, CV headings and gap advice.

## Tech stack (pragmatic)
| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.11, FastAPI, Pydantic v2 | typed schemas = the profile contract; fast to iterate |
| LLM | provider layer: claude-cli, ollama, Anthropic SDK (`CV_MODEL`), mock | JSON-out prompts + deterministic guardrails |
| Export | reportlab (PDF), python-docx (DOCX) | no system deps, ATS-friendly output |
| Frontend | Static HTML + vanilla JS (no build) | zero toolchain for MVP; swap for Next.js when UX needs it |
| Storage | single-user JSON file (`data/profile.json`) | MVP; move to SQLite/Postgres + auth with accounts |
| i18n | `app/locales/{es,en}.json` | single source for UI + backend strings |
| Tests/eval | pytest, `eval/run_eval.py` | regression + keyword-match benchmark |

## MVP feature list (status in this scaffold)
- [x] Structured profile: basics, experience, measurable achievements, skills, projects, education
- [x] Guided onboarding wizard with time budget (14 min total), completeness %, achievement lint (flags missing metrics)
- [x] Job parser: requirements (must/nice), keywords (EN/ES lexicon), seniority signals, tone; optional Claude refinement
- [x] Tailoring engine: relevance ranking of bullets/skills/projects, safe summary, optional Claude rewrite + guardrails
- [x] Match score + gap report: missing requirements, related experience to cite, how to close (honestly)
- [x] ATS PDF + DOCX export
- [x] ES/EN UI and CV output (output language independent of posting language)
- [x] Eval harness stub (20 synthetic postings; tailored vs generic keyword match; fabrication check)
- [x] Paid-tier stubs: cover letter, interview prep (gated by `CV_PAID_TIER=1`)
- [x] Pluggable LLM providers + basic auth + public tunnel scripts (personal demo)
- [ ] Import profile from existing CV/LinkedIn text (biggest onboarding accelerator)
- [ ] Accounts, billing, multi-profile, saved applications

## Roadmap
**Week 1 - Foundations (this scaffold).** Schemas, parser, scoring, tailoring, exports, bilingual UI, tests, eval stub. Exit: end-to-end flow on sample profile.
**Week 2 - Onboarding quality.** Time 5 real users through onboarding (<15 min target); add CV/LinkedIn paste import via Claude (structured extraction, user confirms every field); achievement coach (LLM suggests metric questions, never fills numbers).
**Week 3 - Parser + tailoring quality.** Collect 50+ real LATAM postings (anonymized); grow lexicon (regional terms, e.g. "ventas", "contabilidad", "SAP", "Odoo"); LLM parser eval vs heuristic; tune summary/tone; guardrail red-team (prompt injection in postings, "add Kubernetes" attacks).
**Week 4 - Eval + exports polish.** Real eval set replaces synthetic (target: +25pp keyword match vs generic, 0 fabrication); ATS testing with Jobscan-style checkers and real portals (Workday, Greenhouse, Computrabajo, LinkedIn); templates (1-page vs 2-page), accent/font QA.
**Week 5 - Persistence + auth.** SQLite/Postgres, accounts (email/Google), multiple tailored CVs per profile, application tracker, privacy (delete-my-data, PII not logged).
**Week 6 - Paid tier.** Real cover letter + interview prep with Claude (grounded in profile, same guardrails), Stripe/MercadoPago, LATAM pricing, usage limits, landing page ES/EN.
**Week 7-8 - Beta.** 20-50 beta users in MX/CO/AR/CL/PE; funnel metrics (onboarding completion, time to first CV, download rate); fix top issues; decide on Next.js rewrite of the UI if retention warrants.

## Risks and mitigations
- **Hallucinated qualifications** -> deterministic guard + eval fabrication counter (CI fails on >0).
- **Onboarding fatigue** -> import-from-CV, time budget, progressive profile (only 5 steps, 14 min).
- **Parser brittleness on messy postings** -> heuristics + LLM, test corpus, user can edit requirements (planned).
- **ATS variance** -> conservative layout, real-portal tests.
- **PII** -> single-user local storage now; encryption at rest, no content logging when hosted.
