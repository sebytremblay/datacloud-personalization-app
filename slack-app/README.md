# Multi-Agent Marketing Platform — Slack App

A Slack-integrated multi-agent system for orchestrating marketing campaigns on Salesforce Data Cloud.

## Architecture

The app uses five specialised AI agents that communicate across Slack channels:

| Agent | Slack Channel | Role |
|---|---|---|
| **Marketing Strategy Agent** | `#campaign-room` | Receives campaign briefs, asks follow-up questions, creates campaigns, hands off to Segmentation |
| **Segmentation & Activation Agent** | `#campaign-room` | Finds matching segments, creates new segments with rules, manages inspection/analytics/save |
| **Segment Approval Agent** | `#seg-approval` | Validates segments against campaign brief, facilitates approve/reject by Marketing Manager |
| **Content Approval Agent** | `#content-review` | Manages consent, content enrichment, personalised content generation, approve/reject by Content Specialist |
| **Orchestration Strategy Agent** | `#campaign-room` | Generates multi-channel journey flows from natural language strategy prompts |

## Workflow

```
Campaign Brief (Slack)
  → Marketing Strategy Agent creates campaign + asks questions
  → Segmentation Agent recommends/creates segments
    → Segment saved as Draft
    → Sent to Approval channel
      → Approval Agent validates → Marketing Manager approves
    → Segment becomes Active
  → Activate → Consent → Content → Content Approval channel
    → Content Approval Agent validates → Content Specialist approves
  → Orchestration Agent generates journey flow
    → Campaign Manager approves flow
  → Activation goes live!
```

## Data Cloud Web UI

The app includes a web interface that mirrors Salesforce Data Cloud screens:

- **Campaign Creation** — Rules builder with agent chat panel
- **Segment Builder** — Inclusion/exclusion rules, preview, pie chart analytics
- **Segment View** — Status badge, audit trail, approve/activate buttons
- **Activation** — Consent management, content enrichment, content preview
- **Orchestration** — Visual journey flow with decision splits, dispatches, event triggers

## Setup

1. **Clone and install:**
   ```bash
   cd slack-app
   pip install -r requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp .env.example .env
   # Fill in Slack, Salesforce, and Anthropic credentials
   # Create 3 Slack channels: #campaign-room, #seg-approval, #content-review
   # In .env set CAMPAIGN_CHANNEL_ID, APPROVAL_CHANNEL_ID, CONTENT_APPROVAL_CHANNEL_ID to each channel's ID
   ```

3. **Create Slack App** at [api.slack.com/apps](https://api.slack.com/apps):
   - Bot scopes: `chat:write`, `channels:read`, `channels:join`, `users:read`
   - **Socket Mode** (recommended for local dev): Enable in Settings → Socket Mode; create an app-level token with `connections:write` and set `SLACK_APP_TOKEN` in `.env`.
   - **Event Subscriptions** → Subscribe to bot events: `app_mention`, `message.channels`, `message.im` (required for #campaign-room and DMs).
   - If not using Socket Mode: set Interactivity and Event Request URLs to `https://your-url/slack/interactions` and `https://your-url/slack/events`.

4. **Run:**
   ```bash
   python app.py
   ```
   App runs Flask on `http://localhost:5001` (or `PORT`) and Slack over Socket Mode in a background thread. Open `http://localhost:5001/health` to confirm config.

### Bot not responding in #campaign-room?

- **Check terminal logs** when you post in #campaign-room. You should see either `Slack app_mention received` (when you @mention the app) or `Slack message received` (for any message). If you see nothing, events are not reaching the app.
- **Slack app config:** Socket Mode ON; Bot events include `app_mention` and `message.channels`; app added to #campaign-room (channel → Integrations → Add apps).
- **Env:** `SLACK_APP_TOKEN` (xapp-...) and `SLACK_BOT_TOKEN` (xoxb-...) set; `CAMPAIGN_CHANNEL_ID` = the ID of #campaign-room (right‑click channel → View channel details → copy ID).
- **Try:** Post `@YourBotName please help me win back high value customers` in #campaign-room and watch the app terminal for logs and errors.

## Key Files

```
app.py                          # Flask + Slack Bolt main app
agents/
  base.py                       # BaseAgent with Slack Block Kit helpers
  marketing_strategy.py         # Campaign brief → questions → handoff
  segmentation_activation.py    # Segment CRUD, inspect, analyse, approve flow
  approval.py                   # Segment approval workflow
  content_approval.py           # Consent, content enrichment, approval
  orchestration_strategy.py     # Journey flow generation & approval
modules/
  salesforce_client.py          # Salesforce Data Cloud connector
  state_store.py                # Campaign/segment/activation/orchestration state
templates/
  shared/base.html              # Layout template (topbar, sidebar)
  campaign/create.html          # Campaign + segment rules builder
  segment/create.html           # Segment builder with analytics
  segment/view.html             # Segment detail + audit trail
  activation/view.html          # Activation overview
  activation/consent.html       # Consent management
  activation/content.html       # Content enrichment + preview
  orchestration/view.html       # Journey flow visualisation
```

## Slack Interaction Patterns

All agent interactions use Slack Block Kit with:
- **Buttons** for actions (Approve, Reject, View, Inspect, Analyse, Save, Activate)
- **Sections** for rich text with markdown
- **Context** blocks for metadata (IDs, links)
- **Headers** for step transitions
- **Navigation links** that open the Data Cloud web UI in browser

Each button click routes through `app.py` action handlers to the appropriate agent method.
