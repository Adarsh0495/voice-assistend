# Nova Plugin Development Guide

Nova features a modular, auto-discoverable plugin system. Subclasses of `BasePlugin` placed in the `nova/plugins/` directory are loaded dynamically at runtime.

---

## 1. Plugin Base Architecture

Every plugin must inherit from `BasePlugin` ([base.py](file:///home/adarsh/Desktop/voice-assistend/nova/plugins/base.py)) and implement the following properties and methods:

- `name` (property): The string identifier (e.g. `weather`).
- `description` (property): A brief summary of what the plugin does.
- `get_actions()`: Declares the action schema, parameters (arguments), and security validation levels.
- `execute()`: An async method containing the execution logic for each action.

---

## 2. Example: Weather Plugin (`nova/plugins/weather_plugin.py`)

Create a new file named `weather_plugin.py` under the `nova/plugins/` directory:

```python
import httpx
from typing import Dict, Any
from nova.plugins.base import BasePlugin

class WeatherPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "weather"

    @property
    def description(self) -> str:
        return "Fetches real-time weather details for any city"

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "get_weather": {
                "description": "Retrieves the current temperature and conditions for a city",
                "security_level": 1, # Safe (Level 1)
                "parameters": {
                    "city": {
                        "type": "str", 
                        "required": True, 
                        "description": "Name of the target city"
                    }
                }
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "get_weather":
            city = parameters.get("city")
            if not city:
                return {"success": False, "output": "", "error": "City parameter is required"}
            
            try:
                # Fetch details using an API
                async with httpx.AsyncClient() as client:
                    response = await client.get(f"https://wttr.in/{city}?format=3")
                    if response.status_code == 200:
                        weather_data = response.text.strip()
                        return {"success": True, "output": weather_data, "error": ""}
                    else:
                        return {"success": False, "output": "", "error": f"API returned status {response.status_code}"}
            except Exception as e:
                return {"success": False, "output": "", "error": str(e)}

        return {"success": False, "output": "", "error": f"Action '{action_name}' not supported."}
```

---

## 3. Reloading Plugins
When you add a new plugin file:
1. Restart the FastAPI server, OR
2. Call the reload API:
   ```bash
   curl -X POST http://localhost:8000/api/plugins/reload
   ```
3. Open the **Plugin Manager** tab in the React Dashboard to confirm your plugin shows up in the dynamic grid list.
