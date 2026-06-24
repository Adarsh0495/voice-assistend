import os
import importlib.util
import logging
from typing import Dict, Any, List
from nova.plugins.base import BasePlugin

logger = logging.getLogger("nova.plugins.loader")

class PluginLoader:
    def __init__(self, plugins_dir: str = None):
        if not plugins_dir:
            plugins_dir = os.path.dirname(__file__)
        self.plugins_dir = plugins_dir
        self.plugins: Dict[str, BasePlugin] = {}

    def discover_and_load(self):
        """Scans the plugins directory and imports any subclasses of BasePlugin."""
        self.plugins.clear()
        
        if not os.path.exists(self.plugins_dir):
            logger.warning(f"Plugin directory {self.plugins_dir} does not exist.")
            return

        for file in os.listdir(self.plugins_dir):
            if file.endswith("_plugin.py") and file != "base.py" and not file.startswith("__"):
                plugin_name = file[:-3] # Remove .py
                module_path = os.path.join(self.plugins_dir, file)
                
                try:
                    spec = importlib.util.spec_from_file_location(plugin_name, module_path)
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(module)
                        
                        # Find all classes that inherit from BasePlugin
                        for attr_name in dir(module):
                            attr = getattr(module, attr_name)
                            if (isinstance(attr, type) and 
                                issubclass(attr, BasePlugin) and 
                                attr is not BasePlugin):
                                
                                # Instantiate the plugin
                                plugin_instance = attr()
                                self.plugins[plugin_instance.name] = plugin_instance
                                logger.info(f"Loaded plugin: {plugin_instance.name} ({plugin_instance.description})")
                except Exception as e:
                    logger.error(f"Failed to load plugin from {module_path}: {e}")

    def get_plugin(self, name: str) -> BasePlugin:
        return self.plugins.get(name)

    def list_plugins(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": p.name,
                "description": p.description,
                "actions": p.get_actions()
            }
            for p in self.plugins.values()
        ]

    def get_all_actions(self) -> Dict[str, Dict[str, Any]]:
        """Consolidates actions from all loaded plugins."""
        all_actions = {}
        for plugin in self.plugins.values():
            for action_name, action_info in plugin.get_actions().items():
                all_actions[action_name] = {
                    **action_info,
                    "plugin_name": plugin.name
                }
        return all_actions

    async def execute_action(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Resolves which plugin handles the action and executes it."""
        for plugin in self.plugins.values():
            if action_name in plugin.get_actions():
                try:
                    return await plugin.execute(action_name, parameters)
                except Exception as e:
                    return {"success": False, "output": "", "error": f"Error executing plugin action: {str(e)}"}
        return {"success": False, "output": "", "error": f"Action '{action_name}' not found in any loaded plugins."}

# Instantiate global plugin loader
plugin_loader = PluginLoader()
plugin_loader.discover_and_load()
