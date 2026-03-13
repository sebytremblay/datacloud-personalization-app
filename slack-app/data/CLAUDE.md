# data

JSON files persisted by `StateStore` (`modules/state_store.py`). These are runtime state, not source-of-truth config.

## Files

| File | Contents |
|---|---|
| `campaigns.json` | Campaign objects keyed by ID (brief, status, audit_trail) |
| `segments.json` | Segment objects (rules, member_count, status, evaluated_members, audit_trail) |
| `activations.json` | Activation objects (consent, content, orchestration, audit_trail) |
| `orchestrations.json` | Orchestration flow objects keyed by activation_id (steps, strategy_prompt) |
| `channel_roles.json` | Slack channel ID to role mapping |
| `current.json` | Current-pointer state (active campaign_id, segment_id, activation_id) |

These files are written automatically at runtime. Do not manually edit unless resetting demo state.
