import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch
from nova.api.main import app

client = TestClient(app)

def test_clear_history_endpoint():
    # Mock the LongTermMemory database layer
    with patch("nova.api.routes.memory.LongTermMemory") as mock_ltm_cls:
        mock_ltm = AsyncMock()
        mock_ltm_cls.return_value = mock_ltm
        
        # Call DELETE /api/memory/history/clear?session_id=chat
        res = client.delete("/api/memory/history/clear?session_id=chat")
        
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "Cleared history" in data["message"]
        
        # Verify clear_history was called on LongTermMemory with the session_id
        mock_ltm.clear_history.assert_called_once_with(session_id="chat")
