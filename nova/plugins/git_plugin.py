import subprocess
import os
from typing import Dict, Any
from nova.plugins.base import BasePlugin

class GitPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "git"

    @property
    def description(self) -> str:
        return "Executes Git commands on local repositories"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "git_status": {
                "description": "Runs git status in the repository folder",
                "security_level": 1,
                "parameters": {
                    "repo_path": {"type": "str", "required": True, "description": "Local path of the git repository"}
                }
            },
            "git_commit": {
                "description": "Stages changes and commits them to git",
                "security_level": 2,
                "parameters": {
                    "repo_path": {"type": "str", "required": True, "description": "Local path of the git repository"},
                    "message": {"type": "str", "required": True, "description": "The commit message"}
                }
            },
            "git_push": {
                "description": "Pushes local commits to the remote branch",
                "security_level": 2,
                "parameters": {
                    "repo_path": {"type": "str", "required": True, "description": "Local path of the git repository"},
                    "remote": {"type": "str", "required": False, "description": "Remote name (defaults to origin)"},
                    "branch": {"type": "str", "required": False, "description": "Branch name (defaults to current branch)"}
                }
            },
            "git_clone": {
                "description": "Clones a remote git repository",
                "security_level": 2,
                "parameters": {
                    "url": {"type": "str", "required": True, "description": "Remote Git URL"},
                    "target_dir": {"type": "str", "required": True, "description": "Local destination directory"}
                }
            }
        }

    async def _run_git_cmd(self, args: list[str], cwd: str) -> Dict[str, Any]:
        try:
            res = subprocess.run(
                ["git"] + args,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=30
            )
            if res.returncode == 0:
                return {"success": True, "output": res.stdout or "Command finished with empty output.", "error": ""}
            else:
                return {"success": False, "output": res.stdout, "error": res.stderr or "Git execution returned non-zero code."}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "git_status":
            repo_path = parameters.get("repo_path")
            if not repo_path:
                return {"success": False, "output": "", "error": "repo_path is required"}
            return await self._run_git_cmd(["status"], repo_path)
            
        elif action_name == "git_commit":
            repo_path = parameters.get("repo_path")
            msg = parameters.get("message")
            if not repo_path or not msg:
                return {"success": False, "output": "", "error": "repo_path and message are required"}
            
            stage_res = await self._run_git_cmd(["add", "."], repo_path)
            if not stage_res["success"]:
                return stage_res
                
            return await self._run_git_cmd(["commit", "-m", msg], repo_path)
            
        elif action_name == "git_push":
            repo_path = parameters.get("repo_path")
            remote = parameters.get("remote", "origin")
            branch = parameters.get("branch", "")
            
            if not repo_path:
                return {"success": False, "output": "", "error": "repo_path is required"}
                
            args = ["push", remote]
            if branch:
                args.append(branch)
                
            return await self._run_git_cmd(args, repo_path)
            
        elif action_name == "git_clone":
            url = parameters.get("url")
            target = parameters.get("target_dir")
            if not url or not target:
                return {"success": False, "output": "", "error": "url and target_dir are required"}
            
            parent = os.path.dirname(target) or "."
            repo_name = os.path.basename(target)
            
            try:
                os.makedirs(parent, exist_ok=True)
                res = subprocess.run(
                    ["git", "clone", url, repo_name],
                    cwd=parent,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=90
                )
                if res.returncode == 0:
                    return {"success": True, "output": f"Cloned repository {url} to {target}", "error": ""}
                else:
                    return {"success": False, "output": res.stdout, "error": res.stderr}
            except Exception as e:
                return {"success": False, "output": "", "error": str(e)}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported by GitPlugin."}
