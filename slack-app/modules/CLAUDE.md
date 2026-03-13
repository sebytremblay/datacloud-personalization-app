# modules

Shared infrastructure used by all agents and entry points.

## Files

| File | Class/Function | Purpose |
|---|---|---|
| `llm_client.py` | `LLMClient` | Wraps Google Gemini API (`google-genai`). Methods: `generate()`, `generate_json()`, `generate_with_context()`, `generate_json_with_context()`. All methods return `None` on failure (graceful degradation). Model configured via `GEMINI_MODEL` env var (default: `gemini-2.5-flash`). |
| `salesforce_client.py` | `SalesforceClient` | Thin wrapper around `simple-salesforce`. Supports access-token or username/password auth. Methods: `connect()`, `query()`, `create()`, `update()`, `describe()`. |
| `datacloud_client.py` | `DataCloudClient` | Queries Salesforce Data Cloud SQL API via REST. In-memory cache (5 min TTL). Covers Standard DMOs (`ssot__Individual__dlm`, etc.), Engagement DMOs, and Calculated Insight Objects (CIOs). Key methods: `get_population_stats()`, `get_segment_population_count()`, `sample_individuals()`, `format_full_grounding_context()`. Converts segment rules to SQL WHERE clauses via `_rules_to_where()`. |
| `state_store.py` | `StateStore` | In-memory + file-backed (JSON in `data/`) state for campaigns, segments, activations, orchestrations, channel roles, and current pointers. |
| `synthetic_data.py` | (module-level functions) | Deterministic enrichment data engine (seeded by hashing individual_id). Generates clickstream, psychographic insights, brand/product/channel affinity, and AI-powered insights. Used for demo grounding when Data Cloud is unavailable. |
| `logging_config.py` | `configure_logging()`, `RequestLogger` | Structured JSON logging to stdout. `CorrelationFilter` injects per-request correlation IDs. `RequestLogger` is Flask middleware for request/response timing. |
