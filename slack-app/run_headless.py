"""CLI entry point for headless pipeline execution."""

import json
import logging
import sys
from dataclasses import asdict

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

from modules.state_store import StateStore
from modules.llm_client import LLMClient
from modules.salesforce_client import SalesforceClient
from modules.datacloud_client import DataCloudClient
from headless_broker import HeadlessBroker, PipelineConfig


def main():
    brief = sys.argv[1] if len(sys.argv) > 1 else "Win back high-value at-risk customers"

    state = StateStore()

    llm = None
    try:
        llm = LLMClient()
    except Exception:
        pass

    sf = None
    dc = None
    try:
        sf = SalesforceClient()
        sf.connect()
        dc = DataCloudClient(sf)
    except Exception:
        pass

    broker = HeadlessBroker(state=state, llm=llm, sf=sf, dc=dc)
    config = PipelineConfig(brief=brief)
    result = broker.run_pipeline(config)

    print(json.dumps(asdict(result), indent=2, default=str))


if __name__ == "__main__":
    main()
