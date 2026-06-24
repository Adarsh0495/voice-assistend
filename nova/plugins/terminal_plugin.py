from typing import Dict, Any
from nova.plugins.base import BasePlugin
from nova.actions.terminal import execute_command

class TerminalPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "terminal"

    @property
    def description(self) -> str:
        return "Executes shell commands and manages builds"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "run_terminal_command": {
                "description": "Executes a shell command in a designated directory",
                "security_level": 2,
                "parameters": {
                    "command": {"type": "str", "required": True, "description": "The command string to execute"},
                    "cwd": {"type": "str", "required": False, "description": "Working directory path"}
                }
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "run_terminal_command":
            cmd = parameters.get("command")
            cwd = parameters.get("cwd")
            
            if not cmd:
                return {"success": False, "output": "", "error": "Command parameter is required"}
            
            res = execute_command(cmd, cwd=cwd)
            if res["success"]:
                return {"success": True, "output": res["stdout"] or "Command executed successfully.", "error": ""}
            else:
                err_msg = res["error_analysis"] or res["stderr"] or "Command exited with error."
                return {"success": False, "output": res["stdout"], "error": err_msg}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported by TerminalPlugin."}
