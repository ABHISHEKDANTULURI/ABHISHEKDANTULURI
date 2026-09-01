# USAJOBS Auto-Apply Assistant

A self-hosted app that automates the *tedious* parts of applying to federal
jobs on [USAJOBS](https://www.usajobs.gov/) -- searching, scoring postings
against your profile, and drafting tailored resume/cover-letter material --
while leaving the final submission to you.

## Why it doesn't fully auto-submit

USAJOBS listings don't accept applications directly. "Apply" routes you to
an agency-specific system (most often USA Staffing), which requires a
login, document uploads, and a legal certification that everything you
submitted is true (18 U.S.C. § 1001 makes false statements on a federal
application a crime). Fully automating that submission would mean logging
into government systems as a bot, is against most agencies' terms of use,
and risks submitting something wrong to your own application on your
behalf without your final review. So this tool automates everything up to
that point and then hands you a ready-to-submit package.

## What it does

1. **Search** -- calls the official [USAJOBS Search API](https://developer.usajobs.gov/)
   using your saved keywords, locations, occupational series, and grade range.
2. **Score** -- ranks every result 0-100 against your profile (keyword/skill
   overlap, location, series, grade) with a plain-English breakdown of why.
3. **Draft** -- for postings above your auto-queue threshold, generates a
   tailored resume highlights section and cover letter, built only from the
   facts in your own resume text (never invented). Set `ANTHROPIC_API_KEY`
   to have Claude do the tailoring instead of the built-in template.
4. **Track** -- a kanban-style board (Matched → Queued → Documents ready →
   Applied → Interview → Offer/Rejected) so you know exactly where every
   application stands. Marking something "Applied" is a manual action you
   take after you've actually submitted it on USAJOBS.
5. **Refresh automatically** -- a background scheduler re-runs your saved
   searches every `SEARCH_INTERVAL_HOURS` (default 6) so new postings show
   up without you lifting a finger.

## Setup

```bash
cd usajobs-auto-apply
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Get a free USAJOBS API key at <https://developer.usajobs.gov/apirequest/>
(instant, just needs your email) and put it and your email in `.env`:

```
USAJOBS_API_KEY=your-key
USAJOBS_USER_AGENT=you@example.com
```

Optionally add `ANTHROPIC_API_KEY` for LLM-tailored drafts (`pip install
anthropic` if you enable this).

Run it:

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000> and fill in your profile (keywords, skills,
locations, resume text). Click **Search USAJOBS now** to run your first
search, then switch to the **Applications** tab to see matches, draft
documents, and move cards through the pipeline as you actually apply.

## Project layout

```
app/
  main.py              FastAPI app, mounts the dashboard, starts the scheduler
  models.py            SQLAlchemy models: Profile, Job, Application
  usajobs_client.py    Thin wrapper around the official USAJOBS Search API
  matching.py          Explainable 0-100 scoring of Job against Profile
  documents.py         Resume-summary / cover-letter drafting (template or Claude)
  search_service.py    Shared search -> cache -> score -> auto-queue pipeline
  scheduler.py         APScheduler background refresh job
  routers/             profile / jobs / applications REST endpoints
static/                Vanilla HTML/CSS/JS dashboard (no build step)
tests/                 pytest unit tests for matching + the USAJOBS client
```

## Tests

```bash
pytest
```

## API

Interactive docs are served at `/docs` once the app is running. Key
endpoints:

- `POST /api/profiles` -- create your profile
- `POST /api/profiles/{id}/search` -- run USAJOBS search now, cache + score + auto-queue
- `GET /api/profiles/{id}/applications` -- list tracked applications
- `POST /api/applications/{id}/generate-documents` -- (re)draft resume/cover letter
- `PATCH /api/applications/{id}` -- update status (queued, applied, interview, ...)

## Notes / limitations

- Single-machine, SQLite-backed. Fine for personal use; not built for
  multi-tenant deployment.
- USAJOBS API field names are versioned by the government and can change;
  `usajobs_client.py` parses defensively (`.get()` everywhere) so a missing
  field degrades gracefully instead of crashing a search.
- The scorer is a transparent heuristic, not ML -- tune
  `auto_queue_threshold` per profile if it's too aggressive or too quiet.
