# agents

All agents extend `BaseAgent` (in `base.py`), which provides Slack Block Kit helpers (`_button`, `_section`, `_header`, `_actions`, `_context`, `_divider`), a `post()` method for Slack messages, and `_dc_context()` for LLM grounding from Data Cloud + synthetic data.

## Agent Files

| File | Class | Slack Channel | Purpose |
|---|---|---|---|
| `marketing_strategy.py` | `MarketingStrategyAgent` | `#campaign-room` | Receives campaign briefs, asks follow-ups, creates campaigns, finds matching segments via `_find_matching_segments()`, hands off to Segmentation |
| `segmentation_activation.py` | `SegmentationActivationAgent` | `#campaign-room` | Recommends segment rules via `_recommend_rules()`, generates segment names, manages inspect/analyse/save/activate workflow |
| `approval.py` | `ApprovalAgent` | `#seg-approval` | Validates segments against briefs via `_llm_validate()`, facilitates approve/reject with Marketing Manager |
| `content_approval.py` | `ContentApprovalAgent` | `#content-review` | Consent analysis via `_llm_consent()`, content generation via `_generate_content_for_contact()`, content approval flow |
| `orchestration_strategy.py` | `OrchestrationStrategyAgent` | `#campaign-room` | Parses strategy prompts into multi-channel journey flows via `_parse_strategy()` |

## Conventions

- Each agent has a `handle_message()` for Slack events and specific `handle_*()` methods for button actions
- LLM calls use `self.llm.generate_json_with_context()` or `self.llm.generate_with_context()` with system prompts defined as module-level constants (e.g., `FIND_SEGMENTS_SYSTEM`)
- All LLM calls have hardcoded fallback responses when LLM is unavailable
- State mutations go through `self.state` (`StateStore`)
