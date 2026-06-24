from unittest.mock import patch, PropertyMock
import time
from nova.config.settings import settings
from nova.security.rules import SecurityManager, PendingAction

def test_pending_action_expiration():
    pending = PendingAction("delete_file", {"path": "test"}, "delete test", 2, timeout=0.1)
    assert not pending.is_expired()
    time.sleep(0.15)
    assert pending.is_expired()

def test_security_levels():
    manager = SecurityManager()
    
    with patch("nova.config.settings.Settings.bypass_safety", new_callable=PropertyMock) as mock_bypass:
        mock_bypass.return_value = False
        
        # Safe actions (Level 1)
        res_l1 = manager.check_command_safety("open_application", {"app_name": "chrome"}, "open Chrome")
        assert res_l1["safe"] is True
        assert res_l1["level"] == 1
        assert res_l1["pending_id"] is None
        
        # Protected actions (Level 2)
        res_l2 = manager.check_command_safety("delete_file", {"path": "test"}, "delete test")
        assert res_l2["safe"] is False
        assert res_l2["level"] == 2
        assert res_l2["pending_id"] is not None
        
        pending_id = res_l2["pending_id"]
        pending = manager.get_pending_action(pending_id)
        assert pending is not None
        assert pending.action_type == "delete_file"
        
        # Resolve approved
        resolved = manager.resolve_action(pending_id, approved=True)
        assert resolved is not None
        assert resolved.action_type == "delete_file"
        assert manager.get_pending_action(pending_id) is None
        
        # Resolve denied
        res_l2_denied = manager.check_command_safety("delete_file", {"path": "test2"}, "delete test2")
        pending_id_denied = res_l2_denied["pending_id"]
        resolved_denied = manager.resolve_action(pending_id_denied, approved=False)
        assert resolved_denied is None
        assert manager.get_pending_action(pending_id_denied) is None

def test_bypass_safety():
    manager = SecurityManager()
    
    # Under bypass_safety, Level 2 action should be marked safe
    with patch("nova.config.settings.Settings.bypass_safety", new_callable=PropertyMock) as mock_bypass:
        mock_bypass.return_value = True
        res_after = manager.check_command_safety("delete_file", {"path": "test"}, "delete test")
        assert res_after["safe"] is True
        assert res_after["level"] == 2
        assert res_after["pending_id"] is None
