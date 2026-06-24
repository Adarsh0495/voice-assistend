import pytest
from nova.ai.spelling import correct_query_spelling

def test_correct_query_spelling():
    # Bluetooth correction
    assert correct_query_spelling("turn on blutooth") == "turn on bluetooth"
    assert correct_query_spelling("enable blutoot") == "enable bluetooth"
    assert correct_query_spelling("blue tooth on") == "bluetooth on"
    assert correct_query_spelling("turn on BLUTOOTH") == "turn on BLUETOOTH"
    
    # Wi-Fi correction
    assert correct_query_spelling("whifi status") == "wifi status"
    assert correct_query_spelling("wi - fi status") == "wifi status"
    assert correct_query_spelling("connect to wi fi") == "connect to wifi"
    
    # Volume & Mute correction
    assert correct_query_spelling("mute the volum") == "mute the volume"
    assert correct_query_spelling("unmut the volume") == "unmute the volume"
    
    # Brightness correction
    assert correct_query_spelling("increase brighnes") == "increase brightness"
    assert correct_query_spelling("brightnes 80%") == "brightness 80%"
    
    # Power controls correction
    assert correct_query_spelling("rebot the system") == "reboot the system"
    assert correct_query_spelling("shut down system") == "shutdown system"
    
    # Non-keywords must remain unchanged
    assert correct_query_spelling("what is python") == "what is python"
    assert correct_query_spelling("how do I code in rust") == "how do I code in rust"
    assert correct_query_spelling("remember project name") == "remember project name"
