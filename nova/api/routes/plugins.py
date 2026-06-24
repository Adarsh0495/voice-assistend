from fastapi import APIRouter
from nova.plugins.loader import plugin_loader

router = APIRouter(prefix="/plugins", tags=["Plugin Management"])

@router.get("")
def list_plugins():
    """Lists all active plugins and their registration details."""
    return plugin_loader.list_plugins()

@router.post("/reload")
def reload_plugins():
    """Triggers dynamic scans to discover new plugins on-the-fly."""
    plugin_loader.discover_and_load()
    return {
        "success": True,
        "message": "Plugins reloaded successfully",
        "loaded_count": len(plugin_loader.plugins)
    }
