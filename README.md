# Smart Study Guide

A small backend that turns messy technical notes into a study guide. You upload a markdown or text file, choose a topic and an audience, and a writing team drafts a guide that stays inside those notes. A separate check compares the draft with the source. If the check fails, the draft is revised automatically, at most twice. The guide then waits for you to approve it or send feedback.

## How it looks

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) after setup. The first screen is the account page.

![Sign-in screen](docs/sign-in.png)

After you upload a note and open a finished guide, the workspace shows your files, the job status, the critique, and the draft.

![Guide workspace with an approved draft](docs/workspace.png)

## Setup

Python 3.12 is required. This project is pinned to 3.12 because current CrewAI and LangGraph releases do not reliably support newer Python versions.

```bash
cd ~/Desktop/smart-study-guide
uv sync
cp .env.example .env
```

Open `.env` and set `GOOGLE_API_KEY` to a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). Leave the key out of git. `.env` is ignored. `.env.example` lists every setting:

- `GOOGLE_API_KEY` — Gemini key used by the writing team and the evaluator
- `GEMINI_MODEL` — defaults to `gemini-4-hydrogen`. Calls go to Google's Interactions API at `https://generativelanguage.googleapis.com/v1beta/interactions`, which is the quickstart for current AI Studio keys. The key is sent as the `x-goog-api-key` header and is never written to the repo. A temporary overload is retried a few times before the job is marked Failed.
- `JWT_SECRET` — long random string used to sign login tokens
- `DATABASE_URL` — defaults to a local SQLite file, `sqlite:///./app.db`
- `CHECKPOINT_PATH` — SQLite file where a paused review can be resumed
- `STORAGE_DIR` — where uploaded notes are stored

Start the API:

```bash
uv run uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) for the browser app. From there you can create an account, upload notes, start a guide, read the draft, send feedback, approve it, and download the markdown. The API console remains at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Demo

The sample file `samples/multi_topic_notes.md` mixes Python functions, Git branching, and HTTP status codes. The filter should keep only the topic you ask for.

```bash
BASE=http://127.0.0.1:8000

curl -s -X POST $BASE/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"ada@example.com","password":"password123"}'

TOKEN=$(curl -s -X POST $BASE/auth/login \
  -d 'username=ada@example.com&password=password123' | python -c 'import sys, json; print(json.load(sys.stdin)["access_token"])')

DOC=$(curl -s -X POST $BASE/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@samples/multi_topic_notes.md;type=text/markdown")
DOC_ID=$(python -c 'import json,sys; print(json.loads(sys.argv[1])["id"])' "$DOC")

JOB=$(curl -s -X POST $BASE/jobs \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d "{\"document_id\":$DOC_ID,\"topic\":\"git branching\",\"audience\":\"beginner\"}")
JOB_ID=$(python -c 'import json,sys; print(json.loads(sys.argv[1])["id"])' "$JOB")
```

Poll `GET /jobs/$JOB_ID` until `status` is `Reviewing`. The body includes `curated_context` (only the matching notes), `revision_count`, and `revisions` with each draft and critique. The first generation runs four writing steps plus a check, so it can take a few minutes. This local app runs one generation at a time.

If the checker already asked for changes, `revision_count` will be greater than 0. Either way, send one piece of feedback so a human revision is part of the demo:

```bash
curl -s -X POST $BASE/jobs/$JOB_ID/feedback \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"feedback":"Add a short warning about merge conflicts using only the notes."}'
```

Poll until `status` is `Reviewing` again, then approve. Approval saves the guide in the background, so poll until `status` is `Approved` before downloading:

```bash
curl -s -X POST $BASE/jobs/$JOB_ID/approve -H "Authorization: Bearer $TOKEN"

# Poll GET /jobs/$JOB_ID until status is Approved, then:
curl -s -X GET $BASE/jobs/$JOB_ID/download -H "Authorization: Bearer $TOKEN" -o git-branching-guide.md
```

Another account cannot list, fetch, or generate from your notes. A missing or someone else's id returns 404.

Audience values are `beginner` and `junior_developer`. Job statuses are `Pending`, `Drafting`, `Reviewing`, `Approved`, and `Failed`.

## Why CrewAI and LangGraph are split

CrewAI is the writing team. The four agents still run in order inside one step. Their model calls go through `app/services/gemini.py`, which posts to the Interactions API as `gemini-4-hydrogen`. CrewAI keeps the roles and the handoff. The client matches the Interactions quickstart from AI Studio.

1. **Technical Outliner** builds a 3-to-4 section outline for the audience.
2. **Technical Writer** drafts the guide from that outline and the curated notes.
3. **Code and Syntax Specialist** checks code fences and drops examples the notes do not support.
4. **Editorial and Style Reviewer** adjusts tone and markdown for the audience.

Each visit receives only the current draft, the curated snippets, and the latest critique. The raw file and older drafts stay in the database.

LangGraph is the control system around that team:

- A typed state tracks the topic, audience, curated context, draft, critique, revision count, and approval status.
- An evaluator node compares the draft with the curated notes.
- A conditional edge sends a failed draft back to the team. After two automatic retries, the loop stops and a person decides.
- The review step pauses with a checkpoint. `POST /jobs/{id}/approve` and `POST /jobs/{id}/feedback` resume that same run. Feedback is not counted as one of the two automatic retries. A person can request up to five revisions.

CrewAI is a good fit for role-to-role writing. LangGraph is a good fit for a hard retry cap and a pause that an HTTP request can resume later. Putting the pause inside the crew would make that guarantee harder to keep.

## Tests

These tests do not call Gemini:

```bash
uv run pytest
```

They cover topic filtering, the two-loop cap, user isolation, and that the workflow graph compiles.

## Project layout

- `app/static` — browser app for accounts, notes, and review
- `app/api` — register, login, uploads, and jobs
- `app/db` — SQLAlchemy models and the SQLite session
- `app/core` — settings, password hashing, and JWT checks
- `app/services/context.py` — heading filter that keeps snippets for one topic
- `app/agents/crew.py` — the four Gemini agents
- `app/services/gemini.py` — Interactions API client used by the writing team and the evaluator
- `app/graph` — state, evaluator routing, checkpoint, and human interrupt
- `samples/multi_topic_notes.md` — notes used in the demo
