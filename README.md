# Smart Study Guide

Turns a markdown or text note into a short study guide, then waits for you to approve it.

Teams and teachers often have raw notes that a new person cannot learn from. A single model prompt can invent facts, miss the reader's level, and save the result with nobody checking it. This app drafts only from the uploaded notes and does not keep the guide until a person approves it.

![Sign-in screen](docs/sign-in.png)

![Guide workspace with an approved draft](docs/workspace.png)

## How it works

```mermaid
flowchart TD
  upload[Upload a note] --> filter[Keep sections that match the topic]
  filter --> crew["CrewAI crew: outliner, writer, code specialist, editor"]
  crew --> evaluator[Compare the draft with those sections]
  evaluator -->|"fail, fewer than 2 automatic retries"| crew
  evaluator -->|"pass, or the retry cap is reached"| pause[Save a checkpoint and pause]
  pause --> review[Person reads the draft]
  review -->|send feedback| crew
  review -->|approve| download[Download the markdown]
```

The crew runs four roles in order: outline, draft, code check, then edit. Each visit receives the current draft, the filtered notes, and the latest critique. The raw file and older drafts stay in the database.

## Design decisions

### The pause lives in LangGraph

Approve and feedback are HTTP calls that happen minutes after drafting starts. LangGraph stops the run with an interrupt and writes a SQLite checkpoint, so those calls resume the same thread. A CrewAI kickoff runs until it finishes. Putting the wait inside the crew would leave no durable run for the API to resume.

### Automatic revisions stop after two

A failed check sends the draft back to the crew. That can happen twice. Then the draft goes to the person even if the check still fails. Each loop is four writing calls plus one check. An open-ended loop can stall the job and spend the API key. Two retries are enough to fix a clear miss. After that, a person should decide.

### Human feedback has its own budget

A person's note does not increment the automatic retry count. They can still request a change after the two automatic loops are used up. The machine cap exists so the evaluator cannot loop forever. Counting a human request against that cap would block the review the cap is supposed to hand off to. A person can request up to five revisions. Further feedback is refused until they approve or start a new job.

### Each user only sees their own rows

The JWT subject is the user id. Document and job queries include that id. A missing row and another user's row both return 404, so a guessed id does not reveal that a record exists. Uploaded files are stored in a directory named with that user id. List endpoints are filtered the same way, not only the detail routes.

## Quickstart

You need [uv](https://docs.astral.sh/uv/) and Python 3.12. `uv sync` uses the pinned 3.12 interpreter.

```bash
git clone https://github.com/Arjunsilwal/smart-study-guide.git
cd smart-study-guide
uv sync
cp .env.example .env
```

Open `.env` and set `GOOGLE_API_KEY` to a key from [Google AI Studio](https://aistudio.google.com/apikey). Leave `GEMINI_MODEL` as `gemini-3.5-flash-lite`. That is the fast general model. `gemini-4-hydrogen` is higher quality, but it often stalls under load and the job then fails after two minutes. Do not commit `.env`.

Without a key, accounts, uploads, and tests still run. Starting a guide marks that job `Failed` with `GOOGLE_API_KEY is not set`.

```bash
uv run pytest
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Create an account, upload `samples/multi_topic_notes.md`, and generate a guide with the topic `git branching` and the audience Beginner. The first draft usually takes about a minute. When the status is Reviewing, send feedback or approve it. After approval, wait until the status is Approved, then download the markdown.

The API console is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Testing

```bash
uv run pytest
```

Fourteen tests run without calling Gemini. They cover topic filtering, the two-loop cap, user isolation, graph compilation, the home page, a retry when the model returns a busy response, and the review pause: feedback resumes the same run, then approval ends it. There is no CI workflow, so nothing runs on push except what you run locally.

## Tech stack

| Piece | Choice | Why |
| --- | --- | --- |
| API and page | FastAPI | One process serves the browser app and the JSON API. |
| Accounts | JWT and bcrypt | Passwords are hashed. Later requests send a bearer token. |
| Records | SQLite and SQLAlchemy | Users, notes, jobs, and drafts stay in one local file. |
| Writing | CrewAI | Four roles run in a fixed order inside one step. |
| Control flow | LangGraph | The retry edge and the pause sit outside the crew. |
| Paused runs | SQLite checkpointer | Approve and feedback resume the same run. |
| Model | Gemini Interactions API | `gemini-3.5-flash-lite` answers quickly enough for four writing calls plus a check. |
| Install | uv, Python 3.12 | The AI libraries in this project are pinned to 3.12. |

## Limitations

- The topic filter scores markdown headings by shared words, then keeps at most 8,000 characters. It is not semantic search. A note with no headings, or a topic that does not share words with the sections, can select the wrong slice.
- Generation runs inside the API process, and only one job runs at a time. Stopping the server while a draft is in progress leaves that job unfinished. A review that already paused can resume from `checkpoints.sqlite`.
- Accounts are a local access token kept in the browser for 60 minutes. There is no refresh token, password reset, or hosted file store. SQLite and the `storage/` folder are the whole deployment.
- A finished guide needs a Gemini key and a model that answers. A long overload still fails the job after retries. The tests never call the model, and this repo has no CI.
