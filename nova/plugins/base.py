from abc import ABC, abstractmethod
from typing import Dict, Any

class BasePlugin(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """The identifier of the plugin (e.g. 'git')."""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Brief description of what the plugin does."""
        pass

    @abstractmethod
    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        """
        Returns a dictionary of supported actions.
        Format:
        {
            "action_name": {
                "description": "...",
                "security_level": 1, 2, or 3,
                "parameters": {
                    "param_name": {"type": "str", "required": True, "description": "..."}
                }
            }
        }
        """
        pass

    @abstractmethod
    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes the given action with the provided parameters.
        Returns a dictionary:
        {"success": bool, "output": str, "error": str}
        """
        pass
