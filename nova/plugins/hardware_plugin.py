from typing import Dict, Any
from nova.plugins.base import BasePlugin
import subprocess
import re
import psutil
import logging
import asyncio

logger = logging.getLogger("nova.plugins.hardware")

class HardwarePlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "hardware"

    @property
    def description(self) -> str:
        return "Controls system hardware parameters like volume, brightness, battery, Bluetooth, Wi-Fi, and power state."

    def get_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "get_volume": {
                "description": "Retrieves the current master audio volume percentage and mute status",
                "security_level": 1,
                "parameters": {}
            },
            "set_volume": {
                "description": "Sets the system master audio volume percentage",
                "security_level": 1,
                "parameters": {
                    "volume": {"type": "int", "required": True, "description": "The volume percentage to set (0 to 100)"}
                }
            },
            "mute_volume": {
                "description": "Mutes or unmutes the master audio",
                "security_level": 1,
                "parameters": {
                    "mute": {"type": "bool", "required": True, "description": "True to mute, False to unmute"}
                }
            },
            "get_brightness": {
                "description": "Retrieves the current display brightness percentage",
                "security_level": 1,
                "parameters": {}
            },
            "set_brightness": {
                "description": "Sets the display screen brightness percentage",
                "security_level": 1,
                "parameters": {
                    "brightness": {"type": "int", "required": True, "description": "The brightness percentage to set (10 to 100)"}
                }
            },
            "get_hardware_status": {
                "description": "Retrieves hardware telemetry (battery percentage, power plugged state, and CPU package temperature)",
                "security_level": 1,
                "parameters": {}
            },
            "get_bluetooth_status": {
                "description": "Retrieves whether Bluetooth is currently powered on or off",
                "security_level": 1,
                "parameters": {}
            },
            "set_bluetooth": {
                "description": "Turns Bluetooth on or off",
                "security_level": 1,
                "parameters": {
                    "enabled": {"type": "bool", "required": True, "description": "True to turn on, False to turn off"}
                }
            },
            "get_wifi_status": {
                "description": "Retrieves whether Wi-Fi is currently enabled or disabled",
                "security_level": 1,
                "parameters": {}
            },
            "set_wifi": {
                "description": "Turns Wi-Fi on or off",
                "security_level": 1,
                "parameters": {
                    "enabled": {"type": "bool", "required": True, "description": "True to turn on, False to turn off"}
                }
            },
            "reboot_system": {
                "description": "Reboots the host computer system",
                "security_level": 3,
                "parameters": {}
            },
            "shutdown_system": {
                "description": "Powers off the host computer system",
                "security_level": 3,
                "parameters": {}
            }
        }

    async def execute(self, action_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        if action_name == "get_volume":
            volume, muted = self._get_volume_info()
            return {"success": True, "output": f"Current system volume is {volume}% ({'muted' if muted else 'unmuted'}).", "volume": volume, "muted": muted}
            
        elif action_name == "set_volume":
            vol = parameters.get("volume")
            if vol is None:
                return {"success": False, "error": "Volume parameter is required."}
            try:
                vol = int(vol)
            except ValueError:
                return {"success": False, "error": "Volume must be an integer."}
            vol = max(0, min(100, vol))
            success, err = self._set_volume_pct(vol)
            if success:
                return {"success": True, "output": f"System volume set to {vol}%."}
            return {"success": False, "error": f"Failed to set volume: {err}"}
            
        elif action_name == "mute_volume":
            mute = parameters.get("mute")
            if mute is None:
                return {"success": False, "error": "Mute parameter is required."}
            if isinstance(mute, str):
                mute = mute.lower() in ("true", "1", "yes")
            success, err = self._set_mute_state(mute)
            if success:
                return {"success": True, "output": f"System volume {'muted' if mute else 'unmuted'}."}
            return {"success": False, "error": f"Failed to modify mute state: {err}"}
            
        elif action_name == "get_brightness":
            brightness = self._get_brightness_pct()
            return {"success": True, "output": f"Current screen brightness is {brightness}%.", "brightness": brightness}
            
        elif action_name == "set_brightness":
            brightness = parameters.get("brightness")
            if brightness is None:
                return {"success": False, "error": "Brightness parameter is required."}
            try:
                brightness = int(brightness)
            except ValueError:
                return {"success": False, "error": "Brightness must be an integer."}
            brightness = max(10, min(100, brightness))
            success, err = self._set_brightness_pct(brightness)
            if success:
                return {"success": True, "output": f"Screen brightness set to {brightness}%."}
            return {"success": False, "error": f"Failed to set brightness: {err}"}
            
        elif action_name == "get_hardware_status":
            status = self._get_hardware_status_info()
            return {"success": True, "output": status["summary"], "data": status}

        elif action_name == "get_bluetooth_status":
            enabled = self._get_bluetooth_enabled()
            return {"success": True, "output": f"Bluetooth is currently {'enabled' if enabled else 'disabled'}.", "enabled": enabled}

        elif action_name == "set_bluetooth":
            enabled = parameters.get("enabled")
            if enabled is None:
                return {"success": False, "error": "Enabled parameter is required."}
            if isinstance(enabled, str):
                enabled = enabled.lower() in ("true", "1", "yes", "on")
            success, err = await self._set_bluetooth_state(enabled)
            if success:
                return {"success": True, "output": f"Bluetooth has been turned {'on' if enabled else 'off'}."}
            return {"success": False, "error": f"Failed to set Bluetooth state: {err}"}

        elif action_name == "get_wifi_status":
            enabled = self._get_wifi_enabled()
            return {"success": True, "output": f"Wi-Fi is currently {'enabled' if enabled else 'disabled'}.", "enabled": enabled}

        elif action_name == "set_wifi":
            enabled = parameters.get("enabled")
            if enabled is None:
                return {"success": False, "error": "Enabled parameter is required."}
            if isinstance(enabled, str):
                enabled = enabled.lower() in ("true", "1", "yes", "on")
            success, err = await self._set_wifi_state(enabled)
            if success:
                return {"success": True, "output": f"Wi-Fi has been turned {'on' if enabled else 'off'}."}
            return {"success": False, "error": f"Failed to set Wi-Fi state: {err}"}
            
        elif action_name == "reboot_system":
            success, err = self._reboot()
            if success:
                return {"success": True, "output": "Reboot command initiated."}
            return {"success": False, "error": f"Failed to initiate reboot: {err}"}
            
        elif action_name == "shutdown_system":
            success, err = self._shutdown()
            if success:
                return {"success": True, "output": "Shutdown command initiated."}
            return {"success": False, "error": f"Failed to initiate shutdown: {err}"}
            
        return {"success": False, "error": f"Action '{action_name}' not supported by HardwarePlugin."}

    def _get_volume_info(self):
        # --- PipeWire / WirePlumber (wpctl) ---
        try:
            res = subprocess.run(
                ["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode == 0 and res.stdout.strip():
                # Output: "Volume: 0.70" or "Volume: 0.50 [MUTED]"
                parts = res.stdout.strip().split()
                volume = round(float(parts[1]) * 100)
                muted = "[MUTED]" in res.stdout.upper()
                return volume, muted
        except Exception as e:
            logger.debug(f"wpctl get-volume failed (trying amixer): {e}")

        # --- Fallback: ALSA amixer ---
        try:
            res = subprocess.run(["amixer", "sget", "Master"], capture_output=True, text=True, check=True)
            out = res.stdout
            percent_match = re.search(r"\[(\d+)%\]", out)
            mute_match = re.search(r"\[(on|off)\]", out)
            volume = int(percent_match.group(1)) if percent_match else 0
            muted = (mute_match.group(1) == "off") if mute_match else False
            return volume, muted
        except Exception as e:
            logger.error(f"Error getting volume info: {e}")
            return 0, False

    def _set_volume_pct(self, volume: int):
        # --- PipeWire / WirePlumber (wpctl) ---
        try:
            res = subprocess.run(
                ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{volume / 100:.2f}"],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode == 0:
                # Also unmute when setting volume
                subprocess.run(
                    ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"],
                    capture_output=True, timeout=3
                )
                return True, ""
        except Exception as e:
            logger.debug(f"wpctl set-volume failed (trying amixer): {e}")

        # --- Fallback: ALSA amixer ---
        try:
            subprocess.run(["amixer", "sset", "Master", f"{volume}%", "unmute"], check=True, capture_output=True)
            return True, ""
        except Exception as e:
            logger.error(f"Error setting volume: {e}")
            return False, str(e)

    def _set_mute_state(self, mute: bool):
        # --- PipeWire / WirePlumber (wpctl) ---
        try:
            res = subprocess.run(
                ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if mute else "0"],
                capture_output=True, text=True, timeout=3
            )
            if res.returncode == 0:
                return True, ""
        except Exception as e:
            logger.debug(f"wpctl set-mute failed (trying amixer): {e}")

        # --- Fallback: ALSA amixer ---
        try:
            cmd = "mute" if mute else "unmute"
            subprocess.run(["amixer", "sset", "Master", cmd], check=True, capture_output=True)
            return True, ""
        except Exception as e:
            logger.error(f"Error setting mute state: {e}")
            return False, str(e)

    def _get_display_name(self):
        try:
            res = subprocess.run("xrandr | grep ' connected' | cut -f1 -d' '", shell=True, capture_output=True, text=True, check=True)
            display = res.stdout.strip().split("\n")[0]
            return display if display else "eDP-1"
        except Exception:
            return "eDP-1"

    def _get_brightness_pct(self) -> int:
        try:
            import os
            base_path = "/sys/class/backlight"
            if os.path.exists(base_path) and os.listdir(base_path):
                device = os.listdir(base_path)[0]
                with open(f"{base_path}/{device}/brightness", "r") as f:
                    curr = int(f.read().strip())
                with open(f"{base_path}/{device}/max_brightness", "r") as f:
                    mx = int(f.read().strip())
                if mx > 0:
                    return int((curr / mx) * 100)
        except Exception:
            pass
        
        try:
            res = subprocess.run("xrandr --verbose | grep -i brightness", shell=True, capture_output=True, text=True)
            match = re.search(r"Brightness:\s*([\d.]+)", res.stdout)
            if match:
                return int(float(match.group(1)) * 100)
        except Exception:
            pass
        return 100

    def _set_brightness_pct(self, brightness: int):
        display = self._get_display_name()
        val = brightness / 100.0
        try:
            subprocess.run(["xrandr", "--output", display, "--brightness", f"{val:.2f}"], check=True, capture_output=True)
            return True, ""
        except Exception as e:
            logger.error(f"Error setting brightness: {e}")
            return False, str(e)

    def _get_hardware_status_info(self) -> Dict[str, Any]:
        battery_pct = None
        plugged = None
        secs_left = None
        try:
            battery = psutil.sensors_battery()
            if battery:
                battery_pct = round(battery.percent, 1)
                plugged = battery.power_plugged
                secs_left = battery.secsleft
        except Exception:
            pass

        cpu_temp = None
        try:
            temps = psutil.sensors_temperatures()
            if "coretemp" in temps:
                for t in temps["coretemp"]:
                    if t.label == "Package id 0":
                        cpu_temp = t.current
                        break
                if cpu_temp is None:
                    cpu_temp = sum(t.current for t in temps["coretemp"]) / len(temps["coretemp"])
            elif temps:
                first_sensor = list(temps.values())[0]
                if first_sensor:
                    cpu_temp = sum(t.current for t in first_sensor) / len(first_sensor)
        except Exception:
            pass

        summary_parts = []
        if battery_pct is not None:
            power_state = "plugged in" if plugged else "discharging"
            summary_parts.append(f"Battery: {battery_pct}% ({power_state})")
        if cpu_temp is not None:
            summary_parts.append(f"CPU Temperature: {cpu_temp}°C")
            
        summary = ", ".join(summary_parts) if summary_parts else "No hardware telemetry available."
        
        return {
            "battery_percent": battery_pct,
            "power_plugged": plugged,
            "battery_seconds_left": secs_left,
            "cpu_temperature": cpu_temp,
            "summary": summary
        }

    def _get_bluetooth_enabled(self) -> bool:
        try:
            res = subprocess.run(["bluetoothctl", "show"], capture_output=True, text=True, timeout=3)
            return "Powered: yes" in res.stdout
        except Exception:
            try:
                res = subprocess.run("rfkill list bluetooth", shell=True, capture_output=True, text=True)
                return "Soft blocked: no" in res.stdout
            except Exception:
                return False

    async def _set_bluetooth_state(self, enabled: bool):
        try:
            if enabled:
                # 1. Ensure systemd service is active (starts in background if stopped)
                srv_check = subprocess.run(["systemctl", "is-active", "bluetooth"], capture_output=True, text=True)
                if "active" not in srv_check.stdout:
                    subprocess.run(["systemctl", "start", "bluetooth"], capture_output=True)
                    await asyncio.sleep(0.5)

                # 2. Unblock RFKill
                subprocess.run("rfkill unblock bluetooth", shell=True, capture_output=True)
                
                # 3. Wait for DBus and device state to settle (prevents busy lockups)
                await asyncio.sleep(1.0)
                
                # 4. Turn controller power state to on
                res = subprocess.run(["bluetoothctl", "power", "on"], capture_output=True, text=True)
                if "succeeded" not in res.stdout and "PowerState: on" not in res.stdout:
                    # Final safety fallback check
                    status = subprocess.run(["bluetoothctl", "show"], capture_output=True, text=True)
                    if "Powered: yes" not in status.stdout:
                        return False, f"bluetoothctl failed: {res.stderr or res.stdout}"
            else:
                subprocess.run(["bluetoothctl", "power", "off"], capture_output=True)
                subprocess.run("rfkill block bluetooth", shell=True, capture_output=True)
            return True, ""
        except Exception as e:
            logger.error(f"Error changing bluetooth state: {e}")
            return False, str(e)

    def _get_wifi_enabled(self) -> bool:
        try:
            res = subprocess.run(["nmcli", "radio", "wifi"], capture_output=True, text=True, timeout=3)
            return "enabled" in res.stdout.lower()
        except Exception:
            try:
                res = subprocess.run("rfkill list wifi", shell=True, capture_output=True, text=True)
                return "Soft blocked: no" in res.stdout
            except Exception:
                return False

    async def _set_wifi_state(self, enabled: bool):
        try:
            if enabled:
                subprocess.run("rfkill unblock wifi", shell=True, capture_output=True)
                await asyncio.sleep(0.5)
                subprocess.run(["nmcli", "radio", "wifi", "on"], capture_output=True)
            else:
                subprocess.run(["nmcli", "radio", "wifi", "off"], capture_output=True)
                subprocess.run("rfkill block wifi", shell=True, capture_output=True)
            return True, ""
        except Exception as e:
            logger.error(f"Error changing wifi state: {e}")
            return False, str(e)

    def _reboot(self):
        try:
            subprocess.run(["systemctl", "reboot"], check=True, capture_output=True)
            return True, ""
        except Exception:
            try:
                subprocess.run(["reboot"], check=True, capture_output=True)
                return True, ""
            except Exception as e:
                logger.error(f"Error rebooting: {e}")
                return False, str(e)

    def _shutdown(self):
        try:
            subprocess.run(["systemctl", "poweroff"], check=True, capture_output=True)
            return True, ""
        except Exception:
            try:
                subprocess.run(["shutdown", "now"], check=True, capture_output=True)
                return True, ""
            except Exception as e:
                logger.error(f"Error shutting down: {e}")
                return False, str(e)
