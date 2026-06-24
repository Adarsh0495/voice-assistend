import subprocess
import os
import pty
import fcntl
import termios
import struct
import json
import asyncio
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from nova.actions.system_monitor import get_system_status, analyze_slowness

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/system", tags=["System Monitoring"])


def set_winsize(fd: int, row: int, col: int, xpix: int = 0, ypix: int = 0):
    """Resizes the terminal pseudo-terminal window."""
    try:
        winsize = struct.pack("HHHH", row, col, xpix, ypix)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, winsize)
    except Exception as e:
        logger.error(f"Failed to set pty winsize: {e}")


class TerminalRequest(BaseModel):
    command: str
    timeout: float = 30.0


@router.post("/terminal")
def execute_terminal_command(req: TerminalRequest):
    """
    Executes raw shell commands directly on the host machine.
    Bypasses security confirmations to allow unrestricted developers ssh/db control.
    Supports customizable execution timeouts (max 300 seconds).
    """
    timeout = min(300.0, max(5.0, req.timeout))
    try:
        res = subprocess.run(
            req.command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return {
            "success": True,
            "stdout": res.stdout,
            "stderr": res.stderr,
            "exit_code": res.returncode
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Command execution timed out after {timeout} seconds.",
            "exit_code": -1
        }

    except Exception as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(e),
            "exit_code": -1
        }


@router.get("/status")
def system_status():
    """Returns real-time host system diagnostics (CPU, RAM, Disk, Net, Processes)."""
    return get_system_status()


@router.get("/diagnose-slowness")
def diagnose_slowness():
    """Provides actionable diagnostics on why the computer is running slow."""
    reason = analyze_slowness()
    return {"analysis": reason}


@router.websocket("/terminal/ws")
async def terminal_ws(websocket: WebSocket):
    """
    WebSocket endpoint connecting a browser-based xterm.js terminal
    to a persistent bash shell running in a pseudo-terminal (PTY).
    """
    await websocket.accept()

    master_fd, slave_fd = pty.openpty()

    # Launch bash in a pseudo-terminal session leader
    p = subprocess.Popen(
        ["bash"],
        preexec_fn=os.setsid,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        universal_newlines=True
    )

    # Close slave FD in parent process as only client (bash) uses it
    os.close(slave_fd)

    loop = asyncio.get_running_loop()

    # Read from PTY master and push to WebSocket
    async def read_from_pty():
        try:
            while True:
                data = await loop.run_in_executor(None, os.read, master_fd, 4096)
                if not data:
                    break
                try:
                    await websocket.send_text(data.decode("utf-8", errors="replace"))
                except Exception:
                    break
        except Exception:
            pass
        finally:
            try:
                await websocket.close()
            except Exception:
                pass

    read_task = asyncio.create_task(read_from_pty())

    try:
        while True:
            msg = await websocket.receive_text()
            try:
                payload = json.loads(msg)
                msg_type = payload.get("type")
                if msg_type == "data":
                    data = payload.get("data", "")
                    if data:
                        await loop.run_in_executor(None, os.write, master_fd, data.encode("utf-8"))
                elif msg_type == "resize":
                    cols = payload.get("cols", 80)
                    rows = payload.get("rows", 24)
                    set_winsize(master_fd, rows, cols)
            except json.JSONDecodeError:
                # If message is not JSON, write it directly as stdin data
                await loop.run_in_executor(None, os.write, master_fd, msg.encode("utf-8"))
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error in terminal handler: {e}")
    finally:
        read_task.cancel()
        try:
            p.terminate()
            p.wait(timeout=1.0)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
        try:
            os.close(master_fd)
        except Exception:
            pass


