# Multi-Agent Campaign Orchestration Platform

Marketing automation platform with 5 AI agents orchestrating campaign workflows across Slack and a Salesforce Data Cloud web UI. Uses A2A protocol (0.3.0) for inter-agent communication and Google Gemini for LLM intelligence.

## Directory Map

- `slack-app/` — **All application code lives here.** Flask + Slack Bolt app, agents, modules, tests, web UI templates.
- `salesforce-metadata/` — Salesforce org metadata (Visualforce page, CSP trusted site, custom tab). SFDX project deploying to `sftutor` org.
- `PRD.md` — Product requirements document. Describes the 5-agent workflow, 3 human roles, and Slack/Data Cloud dual-surface design.
- `process-flowchart.mmd` / `process-flowchart.html` — Mermaid architecture diagram.

## Key Concepts

- **5 agents**: Marketing Strategy, Segmentation & Activation, Segment Approval, Content Approval, Orchestration Strategy
- **3 Slack channels**: `#campaign-room`, `#seg-approval`, `#content-review`
- **3 human roles**: Campaign Manager, Marketing Manager, Content Specialist
- **Dual surface**: Every action in Slack reflects in the Data Cloud web UI and vice versa
- **A2A endpoints**: JSON-RPC 2.0 REST API at `/a2a/<agent-id>` with agent card discovery at `/.well-known/agent.json`. Each agent is a standalone stateless capability invocable by external orchestrators (e.g., MuleSoft Agent Fabric).

## Stack

- Python 3.12, Flask, Slack Bolt, simple-salesforce, google-genai (Gemini)
- Tests: pytest with unittest.mock
- Deploy: Heroku (Procfile + gunicorn)
