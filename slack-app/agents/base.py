"""
Base class shared by all Slack agents.
"""
from __future__ import annotations

import logging
from slack_sdk import WebClient
from modules.salesforce_client import SalesforceClient
from modules.state_store import StateStore
from modules.llm_client import LLMClient
from modules.datacloud_client import DataCloudClient

logger = logging.getLogger(__name__)


class BaseAgent:
    """Common helpers for every agent."""

    agent_name: str = "Agent"
    agent_emoji: str = "🤖"

    def __init__(
        self,
        slack: WebClient,
        sf: SalesforceClient,
        state: StateStore,
        data_cloud_url: str,
        app_url: str,
        llm: LLMClient | None = None,
        dc: DataCloudClient | None = None,
    ):
        self.slack = slack
        self.sf = sf
        self.state = state
        self.data_cloud_url = data_cloud_url
        self.app_url = app_url
        self.llm = llm
        self.dc = dc

    def post(self, channel: str, text: str = "", blocks: list | None = None, thread_ts: str | None = None):
        """Send a message with optional Block Kit blocks."""
        logger.info("Agent posting to Slack", extra={
            "agent": self.agent_name,
            "channel": channel,
            "text_preview": text[:120] if text else "",
            "has_blocks": bool(blocks),
        })
        kwargs = {"channel": channel, "text": text}
        if blocks:
            kwargs["blocks"] = blocks
        if thread_ts:
            kwargs["thread_ts"] = thread_ts
        return self.slack.chat_postMessage(**kwargs)

    def _button(
        self,
        text: str,
        action_id: str,
        value: str = "",
        style: str | None = None,
        url: str | None = None,
    ) -> dict:
        """Block Kit button. If url is set, Slack opens it on click (one-click navigation)."""
        btn: dict = {
            "type": "button",
            "text": {"type": "plain_text", "text": text, "emoji": True},
            "action_id": action_id,
            "value": value or action_id,
        }
        if style:
            btn["style"] = style
        if url:
            btn["url"] = url
        return btn

    def _section(self, text: str) -> dict:
        return {"type": "section", "text": {"type": "mrkdwn", "text": text}}

    def _divider(self) -> dict:
        return {"type": "divider"}

    def _actions(self, elements: list) -> dict:
        return {"type": "actions", "elements": elements}

    def _header(self, text: str) -> dict:
        return {"type": "header", "text": {"type": "plain_text", "text": text, "emoji": True}}

    def _context(self, text: str) -> dict:
        return {"type": "context", "elements": [{"type": "mrkdwn", "text": text}]}

    def _get_user_name(self, user_id: str) -> str:
        try:
            info = self.slack.users_info(user=user_id)
            return info["user"]["real_name"]
        except Exception:
            return user_id

    def _dc_context(self) -> str:
        """Fetch full Data Cloud + enrichment context for LLM grounding."""
        parts = []
        if self.dc and self.dc.connected:
            try:
                parts.append(self.dc.format_full_grounding_context())
            except Exception as e:
                logger.warning("Failed to fetch DC context: %s", e)
        from modules.synthetic_data import format_population_insights_for_llm
        try:
            parts.append(format_population_insights_for_llm())
        except Exception as e:
            logger.warning("Failed to fetch enrichment context: %s", e)
        return "\n\n".join(parts)
