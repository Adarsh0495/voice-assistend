import pytest
from unittest.mock import patch, MagicMock
from nova.plugins.hardware_plugin import HardwarePlugin

@pytest.mark.asyncio
async def test_get_volume():
    plugin = HardwarePlugin()

    # Mock wpctl output (primary path on PipeWire systems)
    with patch("subprocess.run") as mock_run:
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "Volume: 0.12\n"
        mock_run.return_value = mock_proc

        res = await plugin.execute("get_volume", {})
        assert res["success"] is True
        assert res["volume"] == 12
        assert res["muted"] is False
        assert "12%" in res["output"]

@pytest.mark.asyncio
async def test_set_volume():
    plugin = HardwarePlugin()

    with patch("subprocess.run") as mock_run:
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_run.return_value = mock_proc

        res = await plugin.execute("set_volume", {"volume": 50})
        assert res["success"] is True
        assert "50%" in res["output"]
        # Verify wpctl was called as primary volume controller
        mock_run.assert_any_call(
            ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.50"],
            capture_output=True, text=True, timeout=3
        )

@pytest.mark.asyncio
async def test_mute_volume():
    plugin = HardwarePlugin()

    with patch("subprocess.run") as mock_run:
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_run.return_value = mock_proc

        res = await plugin.execute("mute_volume", {"mute": True})
        assert res["success"] is True
        assert "muted" in res["output"]
        mock_run.assert_any_call(
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"],
            capture_output=True, text=True, timeout=3
        )

        res2 = await plugin.execute("mute_volume", {"mute": False})
        assert res2["success"] is True
        assert "unmuted" in res2["output"]
        mock_run.assert_any_call(
            ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"],
            capture_output=True, text=True, timeout=3
        )

@pytest.mark.asyncio
async def test_get_brightness():
    plugin = HardwarePlugin()
    
    with patch("os.path.exists", return_value=True), \
         patch("os.listdir", return_value=["intel_backlight"]), \
         patch("builtins.open") as mock_open:
        
        # Mock reading brightness (curr=9600, max=19200 => 50%)
        mock_file_curr = MagicMock()
        mock_file_curr.read.return_value = "9600"
        mock_file_max = MagicMock()
        mock_file_max.read.return_value = "19200"
        
        mock_open.return_value.__enter__.side_effect = [mock_file_curr, mock_file_max]
        
        res = await plugin.execute("get_brightness", {})
        assert res["success"] is True
        assert res["brightness"] == 50
        assert "50%" in res["output"]

@pytest.mark.asyncio
async def test_set_brightness():
    plugin = HardwarePlugin()
    
    with patch("subprocess.run") as mock_run:
        # Mock display detection to return eDP-1
        mock_proc_display = MagicMock()
        mock_proc_display.stdout = "eDP-1\n"
        mock_run.return_value = mock_proc_display
        
        res = await plugin.execute("set_brightness", {"brightness": 80})
        assert res["success"] is True
        assert "80%" in res["output"]
        
        # Check xrandr call
        # Since xrandr is called after get_display_name, mock_run was called twice.
        mock_run.assert_any_call(["xrandr", "--output", "eDP-1", "--brightness", "0.80"], check=True, capture_output=True)

@pytest.mark.asyncio
async def test_get_hardware_status():
    plugin = MagicMock()
    plugin = HardwarePlugin()
    
    # Mock battery & temp
    mock_battery = MagicMock()
    mock_battery.percent = 85.5
    mock_battery.power_plugged = True
    mock_battery.secsleft = -2
    
    mock_temps = {
        "coretemp": [
            MagicMock(label="Package id 0", current=65.0)
        ]
    }
    
    with patch("psutil.sensors_battery", return_value=mock_battery), \
         patch("psutil.sensors_temperatures", return_value=mock_temps):
        
        res = await plugin.execute("get_hardware_status", {})
        assert res["success"] is True
        assert res["data"]["battery_percent"] == 85.5
        assert res["data"]["power_plugged"] is True
        assert res["data"]["cpu_temperature"] == 65.0
        assert "Battery: 85.5%" in res["output"]
        assert "CPU Temperature: 65.0°C" in res["output"]

@pytest.mark.asyncio
async def test_reboot_and_shutdown():
    plugin = HardwarePlugin()
    
    with patch("subprocess.run") as mock_run:
        res = await plugin.execute("reboot_system", {})
        assert res["success"] is True
        mock_run.assert_any_call(["systemctl", "reboot"], check=True, capture_output=True)
        
        res2 = await plugin.execute("shutdown_system", {})
        assert res2["success"] is True
        mock_run.assert_any_call(["systemctl", "poweroff"], check=True, capture_output=True)

@pytest.mark.asyncio
async def test_bluetooth_controls():
    plugin = HardwarePlugin()
    
    with patch("subprocess.run") as mock_run:
        # Mock bluetoothctl show output
        mock_proc = MagicMock()
        mock_proc.stdout = "Powered: yes\n"
        mock_run.return_value = mock_proc
        
        # Test get_bluetooth_status
        res = await plugin.execute("get_bluetooth_status", {})
        assert res["success"] is True
        assert res["enabled"] is True
        assert "enabled" in res["output"]
        
        # Test set_bluetooth (disable)
        res_set = await plugin.execute("set_bluetooth", {"enabled": False})
        assert res_set["success"] is True
        mock_run.assert_any_call(["bluetoothctl", "power", "off"], capture_output=True)

@pytest.mark.asyncio
async def test_wifi_controls():
    plugin = HardwarePlugin()
    
    with patch("subprocess.run") as mock_run:
        # Mock nmcli radio wifi output
        mock_proc = MagicMock()
        mock_proc.stdout = "enabled\n"
        mock_run.return_value = mock_proc
        
        # Test get_wifi_status
        res = await plugin.execute("get_wifi_status", {})
        assert res["success"] is True
        assert res["enabled"] is True
        assert "enabled" in res["output"]
        
        # Test set_wifi (disable)
        res_set = await plugin.execute("set_wifi", {"enabled": False})
        assert res_set["success"] is True
        mock_run.assert_any_call(["nmcli", "radio", "wifi", "off"], capture_output=True)
