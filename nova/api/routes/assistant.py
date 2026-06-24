from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any
import os
import asyncio
from nova.database.connection import get_db
from nova.memory.long_term import LongTermMemory
from nova.ai.orchestrator import orchestrator
from nova.security.rules import security_manager
from nova.voice.tts import tts_engine
from nova.voice.stt import stt_engine
from nova.config.settings import settings
from nova.actions import automation, filesystem, terminal, system_monitor
from nova.plugins.loader import plugin_loader

router = APIRouter(prefix="/assistant", tags=["Assistant Core"])

class QueryRequest(BaseModel):
    text: str
    session_id: str = "default"

class ConfirmRequest(BaseModel):
    pending_id: str
    approved: bool

async def execute_action_by_name(action: str, parameters: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
    """Helper to route and execute core or plugin actions."""
    try:
        if action == "open_application":
            app = parameters.get("app_name")
            out = automation.open_application(app)
            return {"success": True, "output": out}
            
        elif action == "close_application":
            app = parameters.get("app_name")
            out = automation.close_application(app)
            return {"success": True, "output": out}
            
        elif action == "minimize_window":
            app = parameters.get("app_name")
            out = automation.minimize_window(app)
            return {"success": True, "output": out}
            
        elif action == "get_system_status":
            out = system_monitor.get_system_status()
            return {"success": True, "output": out}
            
        elif action == "analyze_slowness":
            out = system_monitor.analyze_slowness()
            return {"success": True, "output": out}
            
        elif action == "remember_path":
            name = parameters.get("name")
            path = parameters.get("path")
            ltm = LongTermMemory(db)
            key = f"project_{name.lower().replace(' ', '_')}"
            await ltm.set_memory(key, path)
            return {"success": True, "output": f"Remembered path for '{name}' as '{path}'."}
            
        elif action == "open_project":
            name = parameters.get("name")
            ltm = LongTermMemory(db)
            key = f"project_{name.lower().replace(' ', '_')}"
            path = await ltm.get_memory(key)
            if path:
                out = automation.open_application(f"code {path}")
                return {"success": True, "output": f"Opening project '{name}' at '{path}'. {out}"}
            else:
                return {"success": False, "error": f"Project path for '{name}' was not found. Please ask me to remember it first."}

        all_plugin_actions = plugin_loader.get_all_actions()
        if action in all_plugin_actions:
            res = await plugin_loader.execute_action(action, parameters)
            return res

        return {"success": False, "error": f"Action '{action}' is not registered."}
    except Exception as e:
        return {"success": False, "error": str(e)}

@router.post("/query")
async def query_assistant(req: QueryRequest, db: AsyncSession = Depends(get_db)):
    """Receives user query, parses intent, evaluates security, executes or queues confirmation."""
    ltm = LongTermMemory(db)
    
    # 1. Log user message
    await ltm.add_message(speaker="user", text=req.text, session_id=req.session_id)
    
    # Check if there is an active pending confirmation in the security manager
    security_manager.clean_expired()
    if security_manager.pending_actions:
        pending_list = list(security_manager.pending_actions.values())
        pending_list.sort(key=lambda x: x.created_at, reverse=True)
        pending = pending_list[0]
        
        text_clean = req.text.strip().lower().rstrip('.!?')
        confirm_words = {"yes", "confirm", "approve", "do it", "y", "sure", "ok", "okay", "yes please", "yes, confirm action", "proceed"}
        cancel_words = {"no", "cancel", "deny", "reject", "dont", "don't", "no, cancel action", "stop"}
        
        words = text_clean.split()
        is_confirm = False
        is_cancel = False
        
        if words:
            first_word = words[0].rstrip(',.!?')
            if first_word in confirm_words or text_clean in confirm_words:
                is_confirm = True
            elif first_word in cancel_words or text_clean in cancel_words:
                is_cancel = True
                
        if is_confirm:
            res = await execute_action_by_name(pending.action_type, pending.parameters, db)
            status = "executed" if res.get("success") else "failed"
            response_text = f"Action confirmed. Execution {'succeeded' if res.get('success') else 'failed'}."
            
            security_manager.pending_actions.pop(pending.id, None)
            
            await ltm.add_message(speaker="assistant", text=response_text, session_id=req.session_id)
            await db.commit()
            
            tts_engine.speak(response_text)
            
            return {
                "status": status,
                "response": response_text,
                "result": res,
                "action": pending.action_type,
                "parameters": pending.parameters
            }
            
        elif is_cancel:
            response_text = "Action cancelled."
            security_manager.pending_actions.pop(pending.id, None)
            
            await ltm.add_message(speaker="assistant", text=response_text, session_id=req.session_id)
            await db.commit()
            
            tts_engine.speak(response_text)
            
            return {
                "status": "cancelled",
                "response": response_text,
                "action": pending.action_type,
                "parameters": pending.parameters
            }

    # 2. Get recent history to send to LLM
    history = await ltm.get_history(limit=4, session_id=req.session_id)

    # 3. Parse with LLM — use streaming callback so TTS fires as soon as the
    #    spoken 'response' field is extracted, before full JSON is done.
    spoke_lock = asyncio.Lock()
    spoke_flag = {"done": False}

    def on_speak_ready(text: str):
        """Called by orchestrator the moment the spoken response text is ready."""
        if not text or spoke_flag["done"]:
            return
        spoke_flag["done"] = True
        # Only speak now if there is no pending action needing safety check.
        # (If action is unsafe, we'll replace this with the safety message.)
        tts_engine.speak(text)

    parsed = await orchestrator.parse_command(req.text, history[:-1], on_speak_ready=on_speak_ready)
    action = parsed.get("action")
    params = parsed.get("parameters") or {}
    thought = parsed.get("thought", "")
    tts_response = parsed.get("response", "")

    # 4. Evaluate Safety & Execute
    if action:
        safety = security_manager.check_command_safety(action, params, req.text)

        # Log command attempt
        cmd_log = await ltm.log_command(
            command=req.text,
            action_type=action,
            permission_level=safety["level"],
            status="pending" if not safety["safe"] else "approved"
        )
        await db.commit()

        if not safety["safe"]:
            # Level 2/3: interrupt any early TTS and speak safety prompt instead
            tts_engine.interrupt()
            tts_engine.speak(safety["message"])
            await ltm.add_message(speaker="assistant", text=safety["message"], session_id=req.session_id)
            await db.commit()

            return {
                "status": "pending_confirmation",
                "pending_id": safety["pending_id"],
                "action": action,
                "parameters": params,
                "response": safety["message"],
                "thought": thought
            }
        else:
            # Level 1 safe — execute action (TTS already started via callback)
            res = await execute_action_by_name(action, params, db)

            if res.get("success"):
                await ltm.update_command_status(cmd_log.id, "executed")
                exec_output = res.get("output")

                # Actions that always require synthesising a natural-language answer
                SYNTHESIZE_ACTIONS = {"search_web", "find_files", "search_in_files"}

                # Responses considered "useless" — trigger re-synthesis for any action
                _BAD = {"done.", "done", "okay.", "okay", "ok.", "ok", "", ".",
                        "sure.", "sure", "alright.", "alright"}

                if action in SYNTHESIZE_ACTIONS:
                    # Interrupt any early pre-execution TTS (e.g. "I will search the web...")
                    tts_engine.interrupt()
                    exec_output_str = exec_output if isinstance(exec_output, str) else str(exec_output)
                    verbal_res = await orchestrator.synthesize_answer(req.text, action, exec_output_str)
                    tts_engine.speak(verbal_res)

                elif tts_response.strip().rstrip(".").lower() in _BAD:
                    # LLM gave a useless canned reply — synthesize from the actual execution output
                    tts_engine.interrupt()
                    exec_output_str = exec_output if isinstance(exec_output, str) else str(exec_output)
                    verbal_res = await orchestrator.synthesize_answer(req.text, action, exec_output_str)
                    tts_engine.speak(verbal_res)

                else:
                    # Normal action response — append short output if concise
                    if isinstance(exec_output, str) and len(exec_output) < 150:
                        verbal_res = f"{tts_response}. {exec_output}"
                        if spoke_flag["done"]:
                            tts_engine.speak(exec_output)
                    else:
                        verbal_res = tts_response
            else:
                await ltm.update_command_status(cmd_log.id, "failed")
                verbal_res = f"Sorry, that failed. {res.get('error', '')}"
                tts_engine.interrupt()
                tts_engine.speak(verbal_res)

            await ltm.add_message(speaker="assistant", text=verbal_res, session_id=req.session_id)
            await db.commit()

            return {
                "status": "executed" if res.get("success") else "failed",
                "action": action,
                "parameters": params,
                "result": res,
                "response": verbal_res,
                "thought": thought
            }
    else:
        # Conversational response — TTS already queued via on_speak_ready callback
        if not spoke_flag["done"]:
            tts_engine.speak(tts_response)
        await ltm.add_message(speaker="assistant", text=tts_response, session_id=req.session_id)
        await db.commit()
        return {
            "status": "conversational",
            "action": None,
            "parameters": {},
            "response": tts_response,
            "thought": thought
        }

@router.post("/confirm")
async def confirm_action(req: ConfirmRequest, db: AsyncSession = Depends(get_db)):
    """Handles verification for Level 2 & 3 commands (approved or denied)."""
    ltm = LongTermMemory(db)
    pending = security_manager.resolve_action(req.pending_id, req.approved)
    
    if not pending:
        raise HTTPException(status_code=400, detail="Action not found, expired, or rejected.")
        
    if req.approved:
        res = await execute_action_by_name(pending.action_type, pending.parameters, db)
        status = "executed" if res.get("success") else "failed"
        response_text = f"Action confirmed. Execution {'succeeded' if res.get('success') else 'failed'}."
        
        await ltm.add_message(speaker="user", text="Yes, confirm action.", session_id="default")
        await ltm.add_message(speaker="assistant", text=response_text, session_id="default")
        await db.commit()
        
        tts_engine.speak(response_text)
        
        return {
            "status": status,
            "response": response_text,
            "result": res
        }
    else:
        response_text = "Action cancelled."
        await ltm.add_message(speaker="user", text="No, cancel action.", session_id="default")
        await ltm.add_message(speaker="assistant", text=response_text, session_id="default")
        await db.commit()
        
        tts_engine.speak(response_text)
        
        return {
            "status": "cancelled",
            "response": response_text
        }

@router.get("/status")
def get_status():
    """Returns the assistant current status."""
    security_manager.clean_expired()
    pending = None
    if security_manager.pending_actions:
        pending_list = list(security_manager.pending_actions.values())
        pending_list.sort(key=lambda x: x.created_at, reverse=True)
        pending = pending_list[0]

    return {
        "status": "online",
        "pending_actions_count": len(security_manager.pending_actions),
        "microphone": "enabled" if os.getenv("NOVA_MIC_ENABLED", "1") == "1" else "disabled",
        "is_speaking": tts_engine.is_speaking(),
        "pending_action": {
            "pending_id": pending.id,
            "action": pending.action_type,
            "parameters": pending.parameters,
            "response": f"This action is {'Protected' if pending.security_level == 2 else 'Critical'} and requires confirmation. Do you want to proceed with executing: '{pending.command}'?",
            "security_level": pending.security_level
        } if pending else None
    }

@router.post("/stop-speech")
def stop_speech():
    """Stops assistant TTS speech output immediately."""
    tts_engine.interrupt()
    return {"success": True, "message": "Speech interrupted"}

@router.post("/listen")
async def listen_and_process(db: AsyncSession = Depends(get_db)):
    """
    Manually triggers microphone recording on the host using VAD (Voice Activity Detection)
    to auto-stop when the user goes silent, transcribes, and returns the assistant's response.
    """
    try:
        import pyaudio
        import wave
        import struct
        import math
        from pathlib import Path
        
        # 1. Stop any active speech
        tts_engine.interrupt()
        
        # 2. VAD-based recording settings
        channels = 1
        rate = 16000
        chunk_size = 1024
        max_duration = 8.0          # hard cap (seconds)
        silence_threshold = 500     # RMS energy below this = silence
        silence_timeout = 0.8       # seconds of silence after speech to auto-stop
        min_speech_duration = 0.4   # minimum seconds of speech before we consider stopping
        
        p = pyaudio.PyAudio()
        stream = p.open(
            format=pyaudio.paInt16,
            channels=channels,
            rate=rate,
            input=True,
            frames_per_buffer=chunk_size
        )
        
        frames = []
        silent_chunks = 0
        speech_started = False
        speech_chunks = 0
        max_chunks = int(rate / chunk_size * max_duration)
        silence_chunks_limit = int(silence_timeout * rate / chunk_size)
        min_speech_chunks = int(min_speech_duration * rate / chunk_size)
        
        def rms(data):
            """Calculate RMS energy of audio chunk."""
            shorts = struct.unpack("%dh" % (len(data) // 2), data)
            return math.sqrt(sum(s * s for s in shorts) / len(shorts)) if shorts else 0

        for _ in range(max_chunks):
            chunk = stream.read(chunk_size, exception_on_overflow=False)
            frames.append(chunk)
            energy = rms(chunk)
            
            if energy > silence_threshold:
                speech_started = True
                speech_chunks += 1
                silent_chunks = 0
            elif speech_started:
                silent_chunks += 1
                # Stop after enough silence AND we have captured enough speech
                if silent_chunks >= silence_chunks_limit and speech_chunks >= min_speech_chunks:
                    break
            
        stream.stop_stream()
        stream.close()
        p.terminate()
        
        # 3. Save to WAV
        logs_dir = Path(settings.log_file_path).parent
        temp_wav_path = str(logs_dir / "temp_manual_command.wav")
        os.makedirs(os.path.dirname(temp_wav_path), exist_ok=True)
        
        wf = wave.open(temp_wav_path, 'wb')
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(rate)
        wf.writeframes(b''.join(frames))
        wf.close()
        
        # 4. Transcribe
        transcribed_text = stt_engine.transcribe(temp_wav_path)
        
        if not transcribed_text.strip():
            err_msg = "I didn't hear anything."
            tts_engine.speak(err_msg)
            return {
                "status": "empty",
                "response": err_msg,
                "transcription": ""
            }
            
        # 5. Run the assistant command
        req = QueryRequest(text=transcribed_text, session_id="default")
        res = await query_assistant(req, db=db)
        res["transcription"] = transcribed_text
        return res
        
    except Exception as e:
        import logging
        logging.getLogger("nova.api.assistant").error(f"Error in manual listen endpoint: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
