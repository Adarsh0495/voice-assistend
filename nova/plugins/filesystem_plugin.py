from typing import Dict, Any
from nova.plugins.base import BasePlugin
from nova.actions import filesystem

class FilesystemPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "filesystem"

    @property
    def description(self) -> str:
        return "File search, listing, and storage utilities"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "find_files": {
                "description": "Finds files by extension in a folder",
                "security_level": 1,
                "parameters": {
                    "directory": {"type": "str", "required": True, "description": "Folder to search"},
                    "extension": {"type": "str", "required": True, "description": "File suffix to match (e.g. '.java')"}
                }
            },
            "search_in_files": {
                "description": "Searches for matching text strings inside files",
                "security_level": 1,
                "parameters": {
                    "directory": {"type": "str", "required": True, "description": "Folder to search in"},
                    "query": {"type": "str", "required": True, "description": "Text to look for"}
                }
            },
            "show_largest_files": {
                "description": "Lists the largest files in a directory",
                "security_level": 1,
                "parameters": {
                    "directory": {"type": "str", "required": True, "description": "Folder to inspect"},
                    "limit": {"type": "int", "required": False, "description": "Max files to return"}
                }
            },
            "create_file": {
                "description": "Creates a file",
                "security_level": 1,
                "parameters": {
                    "file_path": {"type": "str", "required": True, "description": "Absolute path of the file to create"},
                    "content": {"type": "str", "required": False, "description": "Initial text content"}
                }
            },
            "create_folder": {
                "description": "Creates a folder",
                "security_level": 1,
                "parameters": {
                    "folder_path": {"type": "str", "required": True, "description": "Folder path to create"}
                }
            },
            "delete_file": {
                "description": "Deletes a file or directory",
                "security_level": 2,
                "parameters": {
                    "path": {"type": "str", "required": True, "description": "Path to delete"}
                }
            },
            "move_file": {
                "description": "Moves a file or folder",
                "security_level": 2,
                "parameters": {
                    "src": {"type": "str", "required": True, "description": "Source path"},
                    "dst": {"type": "str", "required": True, "description": "Destination path"}
                }
            },
            "rename_file": {
                "description": "Renames a file or folder",
                "security_level": 2,
                "parameters": {
                    "src": {"type": "str", "required": True, "description": "Original path"},
                    "new_name": {"type": "str", "required": True, "description": "New filename"}
                }
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if action_name == "find_files":
                directory = parameters.get("directory")
                extension = parameters.get("extension", "")
                res = filesystem.find_files(directory, extension)
                return {"success": True, "output": "\n".join(res) if res else "No matching files found.", "error": ""}
                
            elif action_name == "search_in_files":
                directory = parameters.get("directory")
                query = parameters.get("query")
                res = filesystem.search_in_files(directory, query)
                output_lines = [f"{r['file']}:L{r['line']}: {r['content']}" for r in res]
                return {"success": True, "output": "\n".join(output_lines) if output_lines else "No matching strings found.", "error": ""}
                
            elif action_name == "show_largest_files":
                directory = parameters.get("directory")
                limit = int(parameters.get("limit", 10))
                res = filesystem.show_largest_files(directory, limit)
                output_lines = [f"{r['file']} ({round(r['size_bytes'] / (1024 * 1024), 2)} MB)" for r in res]
                return {"success": True, "output": "\n".join(output_lines) if output_lines else "No files found.", "error": ""}
                
            elif action_name == "create_file":
                file_path = parameters.get("file_path")
                content = parameters.get("content", "")
                res = filesystem.create_file(file_path, content)
                return {"success": True, "output": res, "error": ""}
                
            elif action_name == "create_folder":
                folder_path = parameters.get("folder_path")
                res = filesystem.create_folder(folder_path)
                return {"success": True, "output": res, "error": ""}
                
            elif action_name == "delete_file":
                path = parameters.get("path")
                res = filesystem.delete_file_or_folder(path)
                return {"success": True, "output": res, "error": ""}
                
            elif action_name == "move_file":
                src = parameters.get("src")
                dst = parameters.get("dst")
                res = filesystem.move_path(src, dst)
                return {"success": True, "output": res, "error": ""}
                
            elif action_name == "rename_file":
                src = parameters.get("src")
                new_name = parameters.get("new_name")
                res = filesystem.rename_path(src, new_name)
                return {"success": True, "output": res, "error": ""}
                
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported by FilesystemPlugin."}
