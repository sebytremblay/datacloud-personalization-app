# tests

pytest test suite. Run from `slack-app/`: `pytest tests/`

## Files

| File | What it tests |
|---|---|
| `test_a2a.py` | A2A protocol endpoints (agent card, JSON-RPC 2.0 task lifecycle, per-agent cards). Uses Flask test client with mocked agents/state. |
| `test_agent_hitl.py` | Human-in-the-loop agent workflows (approval, content approval, orchestration). Mocks Slack interactions. |
| `test_headless_broker.py` | `HeadlessBroker.run_pipeline()` end-to-end. Verifies 12-step pipeline produces correct state transitions. |
| `test_llm_client.py` | `LLMClient` methods — JSON parsing, context enrichment, graceful fallback when API unavailable. |
| `test_logging_config.py` | `JSONFormatter` output structure, `CorrelationFilter` behavior, `RequestLogger` timing. |

## Conventions

- All external dependencies (Slack, Salesforce, Gemini) are mocked via `unittest.mock.MagicMock`
- Fixtures use `@pytest.fixture`; Flask test client created via `app.test_client()`
- No live API calls in tests
