"""
Thin wrapper around simple-salesforce for Data Cloud operations.
"""

import os
import logging
from simple_salesforce import Salesforce

logger = logging.getLogger(__name__)


class SalesforceClient:
    def __init__(self):
        self.sf = None
        self.instance_url = os.environ.get("SF_INSTANCE_URL", "")

    def connect(self):
        # Method 1: Session-based auth (access token + instance URL)
        access_token = os.environ.get("SF_ACCESS_TOKEN")
        instance_url = os.environ.get("SF_INSTANCE_URL", "")
        if access_token and instance_url:
            try:
                domain = instance_url.replace("https://", "").replace("http://", "").rstrip("/")
                # Strip .lightning.force.com -> .my.salesforce.com
                if ".lightning.force.com" in domain:
                    domain = domain.replace(".lightning.force.com", ".my.salesforce.com")
                self.sf = Salesforce(instance=domain, session_id=access_token)
                self.instance_url = domain
                logger.info("Connected to Salesforce via access token (%s)", domain)
                return
            except Exception as exc:
                logger.warning("Salesforce session-based connect failed: %s", exc)

        # Method 2: Username/password auth
        username = os.environ.get("SF_USERNAME")
        password = os.environ.get("SF_PASSWORD")
        token = os.environ.get("SF_SECURITY_TOKEN", "")
        if username and password and not password.startswith("your-"):
            try:
                self.sf = Salesforce(username=username, password=password, security_token=token)
                self.instance_url = self.sf.sf_instance
                logger.info("Connected to Salesforce as %s (%s)", username, self.instance_url)
            except Exception as exc:
                logger.warning("Salesforce username/password connect failed: %s", exc)

    def is_connected(self):
        return self.sf is not None

    def query(self, soql: str):
        if not self.sf:
            raise RuntimeError("Not connected to Salesforce")
        return self.sf.query(soql)

    def create(self, sobject: str, data: dict):
        if not self.sf:
            raise RuntimeError("Not connected to Salesforce")
        return getattr(self.sf, sobject).create(data)

    def update(self, sobject: str, record_id: str, data: dict):
        if not self.sf:
            raise RuntimeError("Not connected to Salesforce")
        return getattr(self.sf, sobject).update(record_id, data)

    def describe(self, sobject: str):
        if not self.sf:
            raise RuntimeError("Not connected to Salesforce")
        return getattr(self.sf, sobject).describe()
