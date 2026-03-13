# templates

Jinja2 HTML templates for the Data Cloud web UI. All templates extend `shared/base.html`.

## Layout

- `shared/base.html` — Base layout with topbar (S&A branding), sidebar navigation, and content area
- `shared/dashboard.html` — Home dashboard
- `shared/prd.html` — PRD display page
- `shared/activation_agent.html` — Activation agent chat panel

## Feature Templates

| Directory | Templates | Purpose |
|---|---|---|
| `campaign/` | `create.html` | Campaign creation with rules builder and agent chat side panel |
| `segment/` | `create.html`, `view.html` | Segment builder (inclusion/exclusion rules, pie chart analytics, overlap) and segment detail view (status badge, audit trail, approve/activate buttons) |
| `activation/` | `view.html`, `consent.html`, `content.html` | Activation overview, consent management, content enrichment with personalized content preview |
| `orchestration/` | `view.html` | Visual journey flow with decision splits, dispatches, event triggers |

## Conventions

- Templates receive data from Flask routes in `app.py`
- Agent interactions on these pages post back to Flask endpoints, which delegate to agent methods
- CSS lives in `static/css/style.css`
