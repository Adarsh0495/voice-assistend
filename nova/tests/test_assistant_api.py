import pytest
from unittest.mock import AsyncMock, patch
from nova.api.routes.assistant import query_assistant, QueryRequest
from nova.security.rules import security_manager

@pytest.mark.asyncio
async def test_query_assistant_confirm_and_cancel():
    # Clear any leftover pending actions
    security_manager.pending_actions.clear()

    # 1. Create a pending action manually
    pending = security_manager.create_pending_action(
        action_type="open_application",
        parameters={"app_name": "chrome"},
        command="open chrome",
        security_level=2
    )
    assert pending.id in security_manager.pending_actions
    
    # Mock database and long term memory
    mock_db = AsyncMock()
    
    # We mock LongTermMemory and execute_action_by_name
    with patch("nova.api.routes.assistant.LongTermMemory") as mock_ltm_cls, \
         patch("nova.api.routes.assistant.execute_action_by_name") as mock_execute:
         
        mock_ltm = AsyncMock()
        mock_ltm_cls.return_value = mock_ltm
        mock_execute.return_value = {"success": True, "output": "Opened chrome"}
        
        # Test positive confirmation query
        req = QueryRequest(text="yes, confirm action", session_id="test_session")
        res = await query_assistant(req, db=mock_db)
        
        assert res["status"] == "executed"
        assert "confirmed" in res["response"]
        assert pending.id not in security_manager.pending_actions
        mock_execute.assert_called_once_with("open_application", {"app_name": "chrome"}, mock_db)
        mock_ltm.add_message.assert_any_call(speaker="user", text="yes, confirm action", session_id="test_session")
        mock_ltm.add_message.assert_any_call(speaker="assistant", text=res["response"], session_id="test_session")

    # 2. Test cancellation
    pending2 = security_manager.create_pending_action(
        action_type="open_application",
        parameters={"app_name": "firefox"},
        command="open firefox",
        security_level=2
    )
    assert pending2.id in security_manager.pending_actions
    
    with patch("nova.api.routes.assistant.LongTermMemory") as mock_ltm_cls, \
         patch("nova.api.routes.assistant.execute_action_by_name") as mock_execute:
         
        mock_ltm = AsyncMock()
        mock_ltm_cls.return_value = mock_ltm
        
        req = QueryRequest(text="no, cancel please", session_id="test_session")
        res = await query_assistant(req, db=mock_db)
        
        assert res["status"] == "cancelled"
        assert "cancelled" in res["response"]
        assert pending2.id not in security_manager.pending_actions
        mock_execute.assert_not_called()
        mock_ltm.add_message.assert_any_call(speaker="user", text="no, cancel please", session_id="test_session")
        mock_ltm.add_message.assert_any_call(speaker="assistant", text=res["response"], session_id="test_session")
