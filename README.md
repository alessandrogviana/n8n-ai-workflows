# n8n AI workflows

[![CI](https://github.com/alessandrogviana/n8n-ai-workflows/actions/workflows/ci.yml/badge.svg)](https://github.com/alessandrogviana/n8n-ai-workflows/actions/workflows/ci.yml)

Three n8n workflows for an online store in which the AI suggests and code decides. A wrong, invented
or missing AI answer never stops the work: it goes to a person or is left out. Tests call the real
workflows, including with a broken AI.

![The message triage workflow](docs/triage.png)

This is a demonstration. Larkfield Outfitters, its messages and its sales are invented, and no
message is ever sent to anyone.

## Run it

You need Docker. No key is needed.

```bash
docker compose run --rm import   # imports the workflows and turns them on
docker compose up -d --wait
```

Wait a few seconds for n8n to register the webhooks, then send a message:

```bash
curl -X POST http://localhost:5680/webhook/triage \
  -H "Content-Type: application/json" \
  -d '{"message_id": "m-1", "text": "I want to return my boots"}'
```

The answer is `{"queue":"return","reason":"accepted"}`. In Windows PowerShell:

```powershell
Invoke-RestMethod http://localhost:5680/webhook/triage -Method Post -ContentType application/json `
  -Body '{"message_id": "m-1", "text": "I want to return my boots"}'
```

- http://localhost:8803/state shows everything that the workflows wrote.
- http://localhost:8803/docs lets you break the AI: `PUT /ai/mode` with `not_json`, `down` and others.
- http://localhost:5680 opens n8n. It asks you to create an account, which stays on your computer.

Without a key, fixed rules answer in place of the AI. They show the flow, not the quality of a real
model. To use one, copy `.env.example` to `.env`, fill in any API that follows the OpenAI format and
run `docker compose up -d` again.

## The workflows

### 1. Message triage

`POST /webhook/triage` puts a customer message in a queue: order, return, product or other.

| Check, in code | Why | If it fails |
|---|---|---|
| The message has an id and up to 2,000 characters | A bad request should not cost an AI call | Refused with 400 |
| The AI answered | A customer must not wait for a service that is down | Human review |
| The answer is JSON with exactly two fields | An extra field means the AI did something else | Human review |
| The category is on the list | An invented queue is one that nobody reads | Human review |
| The words that the AI quotes are in the message | Invented words mean that the choice has no basis | Human review |

The reason is saved with the message. The same message sent twice creates one task.

### 2. Weekly summary

![The weekly summary workflow](docs/weekly-summary.png)

Runs every Monday at 8:00 UTC, or with `POST /webhook/weekly-summary`. Code calculates every figure.
The AI writes only a comment, which is dropped if it has a number that is not in the figures: a
manager would trust an invented one as much as a real one. The report goes out either way.

### 3. Error alert

![The error alert workflow](docs/error-alert.png)

The other workflows name this one in their settings, so n8n runs it when one of them fails. The alert
says which workflow and step failed and why, without the customer's message. `POST /webhook/fail`
calls a small [workflow that always fails](workflows/4-fail-on-purpose.json), to see it working.

![The workflow that fails on purpose](docs/fail-on-purpose.png)

## How it is built

```mermaid
flowchart LR
    C[Customer message] --> N[n8n workflows]
    T[Every Monday] --> N
    N -->|asks| G[AI in the store API]
    G -->|suggests| N
    N -->|checked result| S[Queues, reports and alerts]
```

| Path | What it is |
|---|---|
| `workflows/` | The workflows, in the format that n8n imports and exports |
| `import.sh` | Imports them and turns them on |
| `store_api/main.py` | Simulated store: sales, queues, reports and alerts |
| `store_api/ai.py` | The AI: a real model, fixed answers or a failure on request |
| `tests/test_flows.py` | Calls the webhooks and looks at what was written |

The model's key stays in the store API. n8n never holds it, so the exported files have no credentials.

## What is not covered

- **A wrong category in the right format.** The AI can quote real words and still choose badly. The
  checks find broken answers, not bad judgement.
- **Words without numbers.** "Sales fell", in a week when they rose, passes the comment check. So does
  a right number in the wrong place.
- **A real model.** The tests use fixed answers and say nothing about how often one is right.
- **Login.** The webhooks accept anyone who can reach them. Here that is only your own computer.
- **An alert when the alert fails.** It is tried three times, then the failure is only in n8n's log.
- **Storage.** The simulated store keeps everything in memory.

## Development

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                           # files and simulated store, without Docker
pytest -m flows                  # the workflows, with everything running; clears the store data
```

After a change in the n8n editor, download the workflow, replace its file in `workflows/` and run
`pytest`. It fails if the file has credentials, an e-mail address or an outside address.

## License

MIT
