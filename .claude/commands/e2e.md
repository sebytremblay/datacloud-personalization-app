Deploy to Heroku and run end-to-end validation against the MuleSoft Agent Fabric broker. This skill should be run every time a functionality change is made to the A2A agents.

## Procedure

### Step 1 — Deploy to Heroku

```bash
git subtree push --prefix slack-app heroku main
```

If the subtree push fails due to a non-fast-forward, diagnose the issue (do NOT force-push without asking the user first).

### Step 2 — Wait for the new dyno to come up

Poll Heroku logs until the new dyno is serving requests:

```bash
heroku logs --tail --app sheltered-eyrie-68327
```

Watch for the gunicorn "Booting worker" or "Listening at" line that confirms the new release is live. Timeout after 90 seconds — if the dyno hasn't started by then, check for crash loops in the logs.

### Step 3 — Invoke the MuleSoft Agent Fabric broker

This triggers a full campaign workflow that calls each A2A endpoint in sequence:

```bash
MSG_ID="$(uuidgen | tr '[:upper:]' '[:lower:]')"
curl -sS -X POST \
  "https://ag-actionability-zpdn86.yuxo4g.usa-w2.stgx.cloudhub.io/campaign-orchestration-broker/" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -H "A2A-Version: 0.3.0" \
  --data "{
    \"jsonrpc\": \"2.0\",
    \"id\": \"1\",
    \"method\": \"message/send\",
    \"params\": {
      \"message\": {
        \"kind\": \"message\",
        \"role\": \"user\",
        \"messageId\": \"${MSG_ID}\",
        \"parts\": [
          {
            \"kind\": \"text\",
            \"text\": \"Launch a summer fashion re-engagement campaign targeting high-value millennials.\"
          }
        ],
        \"metadata\": {
          \"skillId\": \"run-campaign-workflow\"
        }
      }
    }
  }"
```

### Step 4 — Observe Heroku logs during broker execution

The broker orchestration takes ~30-60 seconds. Monitor the Heroku log tail from Step 2 for:
- **Success**: All 5 agents respond with valid A2A task objects; broker returns a completed workflow.
- **Failure**: Any A2A endpoint returns an error, the broker returns an error, or a dyno crashes.

If any failure occurs:
1. Parse the error from the Heroku logs and/or the broker response.
2. Identify the root cause in the codebase.
3. Implement a fix.
4. **Go back to Step 1** — redeploy and retry.

### Step 5 — Repeat until clean

Repeat Steps 1-4 until the broker succeeds consistently (clean response, no errors in logs). Only then is the change validated.

## Key context

- Heroku app: `sheltered-eyrie-68327`
- MuleSoft broker URL: `https://ag-actionability-zpdn86.yuxo4g.usa-w2.stgx.cloudhub.io/campaign-orchestration-broker/`
- MuleSoft's A2A 0.3.0 Java parser is extremely strict about schema compliance (see memory file `a2a-mulesoft-fixes.md` for known pitfalls)
- The broker calls all 5 agent A2A endpoints sequentially — a failure in any one blocks the rest
