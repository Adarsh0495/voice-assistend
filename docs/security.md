# Nova Security Engine Documentation

Nova incorporates a robust, 3-tier security authorization model to prevent accidental or malicious local desktop commands.

---

## 1. Security Authorization Levels

Every action registered within the system (both core actions and plugin actions) is mapped to one of three security tiers:

| Tier Level | Name | Description | Example Actions |
| --- | --- | --- | --- |
| **LEVEL 1** | **Safe** | Actions that retrieve information, read files, or launch read-only utilities. Executed immediately. | `open_application` (chrome), `read_file`, `find_files`, `get_system_status` |
| **LEVEL 2** | **Protected** | Actions that modify files, kill processes, or execute standard bash commands. Suspends execution and requests voice "yes" or React dashboard confirmation. | `delete_file`, `move_file`, `rename_file`, `kill_process`, `run_terminal_command` |
| **LEVEL 3** | **Critical** | Highly destructive commands that affect system power states or hardware configurations. Requires explicit double-confirmation. | `shutdown_system`, `reboot_system`, `format_drives`, `sudo_command` |

---

## 2. The Confirmation Lifecycle

When a command triggers a Level 2 or 3 action, it undergoes the following lifecycle:

```mermaid
graph TD
    A[User Command Input] --> B[LLM Intent Extraction]
    B --> C{Evaluate Safety Level}
    C -->|Level 1| D[Execute Action Immediately]
    C -->|Level 2 / 3| E[Create PendingAction & Generate unique UUID]
    E --> F[Vocalize Warning Prompt via Piper TTS]
    F --> G[Display Authorization Box in React Dashboard]
    G --> H{User Action}
    H -->|Confirm / Approved| I[Execute Action & Update Log to Success]
    H -->|Deny / Reject / Timeout| J[Discard Action & Log as Cancelled]
```

### Expiration Timeouts
To prevent orphaned processes, pending authorization tokens are configured with a **60-second expiration timeout** (see `PendingAction` in `rules.py`). If the user does not respond within this window, the action is marked as expired and cancelled.
