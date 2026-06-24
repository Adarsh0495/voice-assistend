import uuid
import time
from typing import Dict, Any, Optional
from nova.config.settings import settings

class PendingAction:
    def __init__(self, action_type: str, parameters: Dict[str, Any], command: str, security_level: int, timeout: float = 60.0):
        self.id = str(uuid.uuid4())
        self.action_type = action_type
        self.parameters = parameters
        self.command = command
        self.security_level = security_level
        self.created_at = time.time()
        self.expires_at = self.created_at + timeout

    def is_expired(self) -> bool:
        return time.time() > self.expires_at

class SecurityManager:
    def __init__(self):
        self.pending_actions: Dict[str, PendingAction] = {}

    def get_required_level(self, action_type: str) -> int:
        return settings.get_security_level(action_type)

    def create_pending_action(self, action_type: str, parameters: Dict[str, Any], command: str, security_level: int) -> PendingAction:
        pending = PendingAction(
            action_type=action_type,
            parameters=parameters,
            command=command,
            security_level=security_level
        )
        self.pending_actions[pending.id] = pending
        return pending

    def get_pending_action(self, action_id: str) -> Optional[PendingAction]:
        pending = self.pending_actions.get(action_id)
        if pending and pending.is_expired():
            self.pending_actions.pop(action_id, None)
            return None
        return pending

    def resolve_action(self, action_id: str, approved: bool) -> Optional[PendingAction]:
        pending = self.pending_actions.pop(action_id, None)
        if not pending:
            return None
        if pending.is_expired():
            return None
        return pending if approved else None

    def clean_expired(self):
        now = time.time()
        expired_ids = [aid for aid, p in self.pending_actions.items() if now > p.expires_at]
        for aid in expired_ids:
            self.pending_actions.pop(aid, None)

    def check_command_safety(self, action_type: str, parameters: Dict[str, Any], command: str) -> Dict[str, Any]:
        """
        Evaluates a command.
        Returns a dict:
        {
          "safe": bool,
          "level": int,
          "pending_id": str or None,
          "message": str
        }
        """
        self.clean_expired()
        level = self.get_required_level(action_type)
        
        if level == 1 or settings.bypass_safety:
            return {
                "safe": True,
                "level": level,
                "pending_id": None,
                "message": "Command is safe to execute."
            }
        
        # Requires confirmation (Level 2 or 3)
        pending = self.create_pending_action(action_type, parameters, command, level)
        level_name = "Protected" if level == 2 else "Critical"
        msg = f"This action is {level_name} and requires confirmation. Do you want to proceed with executing: '{command}'?"
        
        return {
            "safe": False,
            "level": level,
            "pending_id": pending.id,
            "message": msg
        }

security_manager = SecurityManager()
