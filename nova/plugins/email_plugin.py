import logging
from typing import Dict, Any
from nova.plugins.base import BasePlugin

logger = logging.getLogger("nova.plugins.email")

class EmailPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "email"

    @property
    def description(self) -> str:
        return "Handles drafts and sends email mock alerts"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "send_email": {
                "description": "Sends a mock email notification",
                "security_level": 2,
                "parameters": {
                    "to_address": {"type": "str", "required": True, "description": "Recipient email address"},
                    "subject": {"type": "str", "required": True, "description": "Subject of the email"},
                    "body": {"type": "str", "required": True, "description": "Text body of the email"}
                }
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "send_email":
            to_addr = parameters.get("to_address")
            subj = parameters.get("subject")
            body = parameters.get("body")
            
            if not all([to_addr, subj, body]):
                return {"success": False, "output": "", "error": "Missing required parameters: to_address, subject, body"}
            
            log_msg = f"Sending mock email:\nTO: {to_addr}\nSUBJECT: {subj}\nBODY: {body}"
            logger.info(log_msg)
            
            return {"success": True, "output": f"Email successfully dispatched (mocked) to {to_addr}", "error": ""}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported by EmailPlugin."}
