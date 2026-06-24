import os
import subprocess
import psutil
import logging

logger = logging.getLogger("nova.actions.automation")

def open_application(app_name: str) -> str:
    """Launches an application in the background."""
    # Normalize app name to commands
    app_mapping = {
        "chrome": ["google-chrome", "chrome", "google-chrome-stable", "chromium"],
        "crome": ["google-chrome", "chrome", "google-chrome-stable", "chromium"],
        "brave": ["brave-browser", "brave"],
        "eclipse": ["eclipse"],
        "dbeaver": ["dbeaver", "dbeaver-ce"],
        "firefox": ["firefox"],
        "terminal": ["gnome-terminal", "konsole", "xfce4-terminal", "xterm"],
        "postman": ["postman"],
        "vscode": ["code"],
    }
    
    name_lower = app_name.lower()
    commands_to_try = app_mapping.get(name_lower, [name_lower])
    
    # Try to execute each command in the background
    for cmd in commands_to_try:
        try:
            import shutil
            if shutil.which(cmd):
                subprocess.Popen([cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                return f"Successfully opened {app_name}."
        except Exception as e:
            logger.error(f"Error opening application {cmd}: {e}")
            continue
            
    # Fallback to try directly launching
    try:
        subprocess.Popen([app_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"Attempted to open {app_name} directly."
    except Exception as e:
        return f"Failed to open {app_name}: {e}"

def close_application(app_name: str) -> str:
    """Closes applications by matching process names using psutil."""
    terminated_count = 0
    name_lower = app_name.lower()
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            pinfo = proc.info
            pname = pinfo['name']
            if pname and name_lower in pname.lower():
                proc.terminate()
                terminated_count += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
            
    if terminated_count > 0:
        return f"Closed {terminated_count} processes matching '{app_name}'."
    return f"No running processes found matching '{app_name}'."

def minimize_window(app_name: str) -> str:
    """Minimizes the window of a given application using xdotool if available."""
    if not os.getenv("DISPLAY"):
        return "No display detected. Window automation requires an active GUI session."
    
    import shutil
    if shutil.which("xdotool"):
        try:
            # Find window IDs matching class name
            output = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--class", app_name], text=True)
            wids = [w.strip() for w in output.split() if w.strip()]
            for wid in wids:
                subprocess.run(["xdotool", "windowminimize", wid], check=True)
            return f"Minimized windows for {app_name}."
        except subprocess.CalledProcessError:
            # Fallback search by title
            try:
                output = subprocess.check_output(["xdotool", "search", "--onlyvisible", "--name", app_name], text=True)
                wids = [w.strip() for w in output.split() if w.strip()]
                for wid in wids:
                    subprocess.run(["xdotool", "windowminimize", wid], check=True)
                return f"Minimized windows matching title '{app_name}'."
            except subprocess.CalledProcessError:
                return f"No active windows found for class or title '{app_name}'."
    
    # Check PyAutoGUI fallback
    try:
        import pyautogui
        return f"Window minimization requested for '{app_name}' but xdotool is not installed."
    except ImportError:
        return "pyautogui not installed and xdotool is not available."
