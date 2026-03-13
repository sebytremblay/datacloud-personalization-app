# slack-app

Main application. Flask web server + Slack Bolt event handler running on a single process.

## Entry Points

- `app.py` — Main entry. Initializes Flask, Slack Bolt (Socket Mode), all 5 agents, A2A blueprint, and web UI routes. Action handlers route Slack button clicks to agent methods.
- `run_headless.py` — CLI for headless pipeline execution (no Slack). Usage: `python run_headless.py "campaign brief text"`
- `a2a.py` — A2A 0.3.0 JSON-RPC 2.0 REST endpoints. Flask Blueprint registered at `/a2a/`. Agent card discovery at `/.well-known/agent.json`.
- `headless_broker.py` — `HeadlessBroker` class driving the full 12-step pipeline without Slack UI. Uses `NullSlackClient` to absorb Slack calls.

## Directory Map

- `agents/` — 5 specialized agent classes (all extend `BaseAgent`)
- `modules/` — Shared infrastructure: LLM, Salesforce, Data Cloud, state store, logging, synthetic data
- `tests/` — pytest test suite
- `data/` — JSON state files persisted by `StateStore` (campaigns, segments, activations, orchestrations, channel_roles, current)
- `templates/` — Jinja2 HTML templates for the Data Cloud web UI
- `static/css/` — Stylesheets for web UI

## Environment

See `.env.example` for all required variables. Key groups:
- `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, `SLACK_SIGNING_SECRET` — Slack credentials
- `CAMPAIGN_CHANNEL_ID`, `APPROVAL_CHANNEL_ID`, `CONTENT_APPROVAL_CHANNEL_ID` — Slack channel IDs
- `SF_*` — Salesforce credentials (access token or username/password)
- `GOOGLE_API_KEY`, `GEMINI_MODEL` — Gemini LLM (default: `gemini-2.5-flash`)
- `APP_URL`, `SECRET_KEY` — Flask config

## Run

```bash
pip install -r requirements.txt
cp .env.example .env  # fill in credentials
python app.py          # Flask on :5001 + Slack Socket Mode
```
