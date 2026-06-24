# Nova API Reference

Nova hosts a FastAPI server exposing HTTP REST endpoints for the dashboard, plugins, and voice integrations.

---

## 1. Assistant Core Enpoints

### Query Assistant
Executes a user command. Resolves intent, checks safety tiers, and processes actions.
- **Endpoint**: `POST /api/assistant/query`
- **Request Body**:
  ```json
  {
    "text": "Nova delete file /home/user/test.txt",
    "session_id": "default"
  }
  ```
- **Response (Pending Confirmation - Level 2/3)**:
  ```json
  {
    "status": "pending_confirmation",
    "pending_id": "8b5f6390-349b-449e-8c34-eb1ef6a7be7c",
    "action": "delete_file",
    "parameters": {
      "path": "/home/user/test.txt"
    },
    "response": "This action is Protected and requires confirmation. Do you want to proceed with executing: 'Nova delete file /home/user/test.txt'?",
    "thought": "User requests deletion of a file. File deletion is Level 2 and requires approval."
  }
  ```
- **Response (Safe Action executed immediately)**:
  ```json
  {
    "status": "executed",
    "action": "open_application",
    "parameters": {
      "app_name": "chrome"
    },
    "result": {
      "success": true,
      "output": "Successfully opened chrome."
    },
    "response": "I am opening Google Chrome for you now.",
    "thought": "User wants to open Chrome. This is Level 1, launching browser."
  }
  ```

### Confirm Pending Action
Approves or cancels a suspended Level 2/3 action.
- **Endpoint**: `POST /api/assistant/confirm`
- **Request Body**:
  ```json
  {
    "pending_id": "8b5f6390-349b-449e-8c34-eb1ef6a7be7c",
    "approved": true
  }
  ```
- **Response**:
  ```json
  {
    "status": "executed",
    "response": "Action confirmed. Execution succeeded.",
    "result": {
      "success": true,
      "output": "Deleted file at /home/user/test.txt"
    }
  }
  ```

### Stop Speech Playback
Interrupts vocal audio output.
- **Endpoint**: `POST /api/assistant/stop-speech`
- **Response**:
  ```json
  {
    "success": true,
    "message": "Speech interrupted"
  }
  ```

---

## 2. System Monitoring Endpoints

### Get System Health
- **Endpoint**: `GET /api/system/status`
- **Response**:
  ```json
  {
    "cpu": {
      "percent": 15.4,
      "cores": 8
    },
    "ram": {
      "total_gb": 15.45,
      "used_gb": 4.88,
      "percent": 31.6
    },
    "disk": {
      "total_gb": 465.12,
      "used_gb": 128.45,
      "percent": 27.6
    },
    "network": {
      "bytes_sent": 104523,
      "bytes_recv": 582312,
      "mb_sent": 0.1,
      "mb_recv": 0.56
    },
    "top_cpu_processes": [
      {
        "pid": 34912,
        "name": "chrome",
        "cpu_percent": 12.5,
        "memory_percent": 2.4
      }
    ],
    "top_mem_processes": [
      {
        "pid": 1205,
        "name": "postgres",
        "cpu_percent": 0.2,
        "memory_percent": 4.5
      }
    ]
  }
  ```

---

## 3. Memory & Preferences Endpoints

### Set Long-term Preferences
- **Endpoint**: `POST /api/memory/set`
- **Request**:
  ```json
  {
    "key": "project_path",
    "value": "/home/user/projects/resQ"
  }
  ```

### Get Conversation History
- **Endpoint**: `GET /api/memory/history?limit=10`
