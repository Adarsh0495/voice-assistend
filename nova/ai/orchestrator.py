import httpx
import json
import re
import logging
import asyncio
from typing import Dict, Any, Optional, Callable, AsyncIterator
from nova.config.settings import settings
from nova.plugins.loader import plugin_loader
from nova.ai.search import search_ddg, fetch_url_content
from nova.ai.spelling import correct_query_spelling

logger = logging.getLogger("nova.ai.orchestrator")


class LLMOrchestrator:
    def __init__(self):
        self.ollama_url = settings.ollama_url
        self.model = settings.ollama_model

    def get_core_actions(self) -> Dict[str, Dict[str, Any]]:
        return {
            "open_application": {
                "description": "Opens an application by name (e.g. Chrome, Eclipse, Firefox, VSCode)",
                "security_level": 1,
                "parameters": {
                    "app_name": {"type": "str", "required": True, "description": "The name of the app to launch"}
                }
            },
            "close_application": {
                "description": "Closes an application by process name",
                "security_level": 2,
                "parameters": {
                    "app_name": {"type": "str", "required": True, "description": "The name of the process/application to terminate"}
                }
            },
            "minimize_window": {
                "description": "Minimizes windows for an application",
                "security_level": 1,
                "parameters": {
                    "app_name": {"type": "str", "required": True, "description": "Application name to minimize"}
                }
            },
            "get_system_status": {
                "description": "Gets current CPU, RAM, Disk and Network usage stats",
                "security_level": 1,
                "parameters": {}
            },
            "analyze_slowness": {
                "description": "Diagnoses system metrics to determine why the computer is running slowly",
                "security_level": 1,
                "parameters": {}
            },
            "remember_path": {
                "description": "Remembers a custom named path or directory in the long term memory (e.g. project path)",
                "security_level": 1,
                "parameters": {
                    "name": {"type": "str", "required": True, "description": "Label for the path, e.g. 'resQ backend' or 'my project'"},
                    "path": {"type": "str", "required": True, "description": "The absolute directory path"}
                }
            },
            "open_project": {
                "description": "Retrieves the saved project path and opens it (defaults to opening in VS Code or Terminal)",
                "security_level": 1,
                "parameters": {
                    "name": {"type": "str", "required": True, "description": "Label of the project/path, e.g. 'resQ backend' or 'my project'"}
                }
            }
        }

    def get_all_schemas(self) -> Dict[str, Dict[str, Any]]:
        schemas = self.get_core_actions()
        plugin_actions = plugin_loader.get_all_actions()
        for name, info in plugin_actions.items():
            schemas[name] = info
        return schemas

    async def warm_up(self):
        """Pre-warms the Ollama model so the first real request is fast."""
        try:
            async with httpx.AsyncClient(trust_env=False) as client:
                await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": [{"role": "user", "content": "hi"}],
                        "stream": False,
                        "format": "json"
                    },
                    timeout=60.0
                )
            logger.info(f"Ollama model '{self.model}' warmed up successfully.")
        except Exception as e:
            logger.warning(f"Ollama warm-up failed (non-critical): {e}")

    def _heuristic_match(self, inp: str) -> Optional[Dict[str, Any]]:
        """
        Fast-path heuristic interceptor — returns a result instantly without
        calling Ollama for common unambiguous commands.
        """
        # Strip leading wake words / punctuation
        for wake in ["nova", "hey nova", "jarvis", "friday"]:
            if inp.startswith(wake):
                inp = inp[len(wake):].strip(" ,:!")

        # Normalize common contractions and punctuation
        inp_norm = inp.replace("whats", "what is").replace("who's", "who is").replace("how's", "how is").strip("?.! ")

        # Greetings & chit-chat heuristics
        greetings = {"hi", "hello", "hey", "greetings", "yo", "hi there", "hello there"}
        if inp_norm in greetings:
            persona = settings.assistant_personality
            if persona == "Playful / Flirtatious":
                resp = "Hello there, handsome. How can I help you today? ;)"
            elif persona == "Casual":
                resp = "Hey! What's up? How can I help you today?"
            else:
                resp = "Hello. I am Nova, your local AI assistant. How may I assist you?"
            return {"action": None, "parameters": {}, "thought": "heuristic:greeting", "response": resp}

        if inp_norm in {"how are you", "how are you doing", "how's it going"}:
            persona = settings.assistant_personality
            if persona == "Playful / Flirtatious":
                resp = "I'm doing amazing, especially now that you're talking to me. How are you?"
            elif persona == "Casual":
                resp = "I'm doing great! How's your day going?"
            else:
                resp = "I am functioning within normal parameters. How can I help you?"
            return {"action": None, "parameters": {}, "thought": "heuristic:status_query", "response": resp}

        if inp_norm in {"who are you", "what is your name", "whats your name", "what your name",
                        "your name", "tell me your name"}:
            return {"action": None, "parameters": {}, "thought": "heuristic:identity",
                    "response": "I am Nova, your local AI assistant. I can answer questions, run commands, and help you with your Linux desktop."}

        # open <app>
        if inp.startswith("open "):
            app = inp[5:].strip()
            if app and app not in ["my project", "project"]:
                return {"action": "open_application", "parameters": {"app_name": app},
                        "thought": "heuristic:open", "response": f"Opening {app}."}

        # close <app>
        if inp.startswith("close "):
            app = inp[6:].strip()
            if app:
                return {"action": "close_application", "parameters": {"app_name": app},
                        "thought": "heuristic:close", "response": f"Closing {app}."}

        # minimize <app>
        if inp.startswith("minimize "):
            app = inp[9:].strip()
            if app:
                return {"action": "minimize_window", "parameters": {"app_name": app},
                        "thought": "heuristic:minimize", "response": f"Minimizing {app}."}

        # system status
        STATUS_PHRASES = {"system status", "show status", "cpu usage", "show cpu", "ram usage",
                          "disk usage", "show system status", "memory usage"}
        if inp in STATUS_PHRASES or any(inp.startswith(p) for p in STATUS_PHRASES):
            return {"action": "get_system_status", "parameters": {},
                    "thought": "heuristic:status", "response": "Checking system status now."}

        # slowness
        if "slow" in inp and "slowly" not in inp:
            return {"action": "analyze_slowness", "parameters": {},
                    "thought": "heuristic:slow", "response": "Running slowness diagnostics."}

        # Bluetooth heuristics
        if "bluetooth" in inp:
            if any(w in inp for w in ["on", "enable", "activate", "start", "open"]):
                return {"action": "set_bluetooth", "parameters": {"enabled": True},
                        "thought": "heuristic:bluetooth_on", "response": "Turning on Bluetooth."}
            elif any(w in inp for w in ["off", "disable", "deactivate", "stop", "close"]):
                return {"action": "set_bluetooth", "parameters": {"enabled": False},
                        "thought": "heuristic:bluetooth_off", "response": "Turning off Bluetooth."}
            elif any(w in inp for w in ["status", "state", "check", "info", "is"]):
                return {"action": "get_bluetooth_status", "parameters": {},
                        "thought": "heuristic:bluetooth_status", "response": "Checking Bluetooth status."}

        # Wi-Fi heuristics
        if "wifi" in inp:
            if any(w in inp for w in ["on", "enable", "activate", "start", "open"]):
                return {"action": "set_wifi", "parameters": {"enabled": True},
                        "thought": "heuristic:wifi_on", "response": "Turning on Wi-Fi."}
            elif any(w in inp for w in ["off", "disable", "deactivate", "stop", "close"]):
                return {"action": "set_wifi", "parameters": {"enabled": False},
                        "thought": "heuristic:wifi_off", "response": "Turning off Wi-Fi."}
            elif any(w in inp for w in ["status", "state", "check", "info", "is"]):
                return {"action": "get_wifi_status", "parameters": {},
                        "thought": "heuristic:wifi_status", "response": "Checking Wi-Fi status."}

        # Volume heuristics  ── handle before LLM so they respond instantly
        if any(w in inp for w in ["volume", "sound", "audio", "speaker"]):
            # Extract explicit number: "set volume to 70", "volume 50", "sound 80%"
            num_m = re.search(r"\b(\d{1,3})\s*%?\b", inp)
            if num_m and any(w in inp for w in ["set", "to", "at", "put", "change", "make", "volume", "sound"]):
                vol = max(0, min(100, int(num_m.group(1))))
                return {"action": "set_volume", "parameters": {"volume": vol},
                        "thought": "heuristic:set_volume", "response": f"Setting volume to {vol} percent."}
            # Increase
            if any(w in inp for w in ["up", "increase", "louder", "raise", "higher", "more", "boost", "turn up", "max"]):
                return {"action": "set_volume", "parameters": {"volume": 90},
                        "thought": "heuristic:volume_up", "response": "Increasing volume."}
            # Decrease
            if any(w in inp for w in ["down", "decrease", "quieter", "lower", "less", "reduce", "turn down", "soft"]):
                return {"action": "set_volume", "parameters": {"volume": 30},
                        "thought": "heuristic:volume_down", "response": "Decreasing volume."}
            # Mute
            if any(w in inp for w in ["mute", "silence", "silent", "quiet", "off", "zero"]):
                return {"action": "mute_volume", "parameters": {"mute": True},
                        "thought": "heuristic:mute", "response": "Muting the audio."}
            # Unmute
            if any(w in inp for w in ["unmute", "unsilence", "on", "resume", "restore"]):
                return {"action": "mute_volume", "parameters": {"mute": False},
                        "thought": "heuristic:unmute", "response": "Unmuting the audio."}
            # Get status
            if any(w in inp for w in ["status", "check", "what", "current", "how", "level", "percent", "get"]):
                return {"action": "get_volume", "parameters": {},
                        "thought": "heuristic:get_volume", "response": "Checking current volume level."}

        # shutdown / reboot
        if inp in ("shutdown", "shut down", "power off", "turn off"):
            return {"action": "run_terminal_command", "parameters": {"command": "shutdown now"},
                    "thought": "heuristic:shutdown", "response": "Initiating system shutdown."}
        if inp in ("reboot", "restart"):
            return {"action": "run_terminal_command", "parameters": {"command": "reboot"},
                    "thought": "heuristic:reboot", "response": "Rebooting the system."}

        # play <song> on youtube
        if "play " in inp and "on youtube" in inp:
            song = inp.replace("play ", "").replace("on youtube", "").replace("  ", " ").strip()
            return {"action": "play_youtube", "parameters": {"search_query": song},
                    "thought": "heuristic:play_youtube", "response": f"Playing {song} on YouTube."}
        if inp.startswith("play youtube "):
            song = inp[13:].strip()
            return {"action": "play_youtube", "parameters": {"search_query": song},
                    "thought": "heuristic:play_youtube", "response": f"Playing {song} on YouTube."}

        # remember path
        m = re.match(r"remember (?:my )?(?:project )?path (?:is )?(/.+)", inp)
        if m:
            path = m.group(1).strip()
            return {"action": "remember_path", "parameters": {"name": "my project", "path": path},
                    "thought": "heuristic:remember", "response": f"Saved project path as {path}."}

        return None

    async def _stream_ollama(self, messages: list) -> AsyncIterator[str]:
        """Streams raw token strings from Ollama /api/chat (stream=True)."""
        async with httpx.AsyncClient(trust_env=False) as client:
            async with client.stream(
                "POST",
                f"{self.ollama_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": True,
                    "format": "json"
                },
                timeout=120.0
            ) as resp:
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            yield token
                    except Exception:
                        continue

    async def parse_command(
        self,
        user_input: str,
        conversation_history: list = None,
        on_speak_ready: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """
        Parses a user command.

        1. Tries a heuristic fast-path first (zero LLM latency).
        2. Falls back to streaming Ollama — the moment the spoken 'response'
           field is fully received, calls on_speak_ready(text) so TTS can start
           immediately while the rest of the JSON keeps streaming.

        Args:
            user_input: Raw transcribed text.
            conversation_history: Recent message history.
            on_speak_ready: Optional callback invoked as soon as the spoken
                            response text is available (before full JSON is done).
        """
        user_input_corrected = correct_query_spelling(user_input)
        inp = user_input_corrected.lower().strip()

        # ── Fast-path heuristic ────────────────────────────────────────────
        heuristic = self._heuristic_match(inp)
        if heuristic:
            logger.info(f"Heuristic match: {heuristic['thought']}")
            if on_speak_ready:
                on_speak_ready(heuristic["response"])
            return heuristic

        # ── Web search or Page URL context for queries ──────────────────────
        search_context = ""

        # Detect if message contains a link/URL
        url_match = re.search(r'(https?://[^\s]+)', user_input)
        if url_match:
            url = url_match.group(1).strip(".,;:?!'\"")
            logger.info(f"URL detected in query: {url}. Fetching page content context...")
            try:
                search_context = await fetch_url_content(url)
            except Exception as e:
                logger.error(f"Error fetching URL content: {e}")
        else:
            informational_keywords = {
                "who", "what", "where", "when", "why", "how", "weather", "news",
                "define", "search", "google", "tell me", "current",
                "latest", "time", "date", "president", "ceo", "capital", "population"
            }
            action_keywords = {"open", "close", "minimize", "shutdown", "reboot", "kill", "remember"}
            is_informational = any(kw in inp for kw in informational_keywords) or inp.strip().endswith("?")
            has_action_keyword = any(inp.startswith(ak) for ak in action_keywords)

            if is_informational and not has_action_keyword:
                try:
                    search_context = await search_ddg(user_input_corrected)
                except Exception as e:
                    logger.error(f"Error fetching web search context: {e}")

        # ── Build compact system prompt ────────────────────────────────────
        schemas = self.get_all_schemas()
        compact_schemas = {
            name: {
                "params": {k: v.get("type", "str") for k, v in info.get("parameters", {}).items()},
                "lvl": info.get("security_level", 1)
            }
            for name, info in schemas.items()
        }

        # Resolve personality instructions
        persona = settings.assistant_personality
        if persona == "Playful / Flirtatious":
            persona_instruction = (
                "Personality: Playful, warm, flirtatious, charming, and highly expressive. "
                "Engage in charming banter, show affectionate warmth, and respond playfully."
            )
        elif persona == "Casual":
            persona_instruction = (
                "Personality: Casual, friendly, warm, and conversational. Speak like a close friend "
                "using casual language."
            )
        else:
            persona_instruction = (
                "Personality: Professional, helpful, objective, and direct. Keep answers factual and precise."
            )

        system_prompt = (
            "You are Nova, a Linux voice assistant. Map user commands to actions and reply in JSON.\n\n"
            f"ASSISTANT TONE INSTRUCTION:\n{persona_instruction}\n\n"
            f"ACTIONS: {json.dumps(compact_schemas)}\n\n"
            "Rules:\n"
            "- If the user wants to DO something (open, close, run, shutdown, etc), set action to the matching action name and fill params.\n"
            "- If the user asks a question or wants to chat and you have the necessary information (or it is provided in the WEB CONTEXT), set action=null and answer helpfully in the 'response' field.\n"
            "- If the user asks a factual, real-time, or search-based question, and the WEB CONTEXT is missing, incomplete, or not relevant, set action='search_web' and set 'query' parameter to a clean, search-engine-friendly query.\n"
            "- NEVER set response to 'Done.' or 'OK.' for questions. Always give a real spoken answer.\n"
            "- response: spoken reply adhering strictly to the ASSISTANT TONE INSTRUCTION (1-3 sentences).\n"
            '- Return ONLY raw JSON, no markdown:\n'
            '{"action":"name_or_null","parameters":{"key":"val"},"thought":"brief","response":"spoken reply"}\n'
        )
        if search_context:
            if url_match:
                system_prompt += "\nSPECIAL INSTRUCTION: A URL was detected in the user's message. The website content has been scraped and is provided below in the PAGE CONTEXT. Use this PAGE CONTEXT to answer the user's question directly. Do NOT map this query to a 'search_web' action or browser action. Set action=null and write your answer in the 'response' field.\n"
                system_prompt += f"\nPAGE CONTEXT:\n{search_context}\n"
            else:
                system_prompt += f"\nWEB CONTEXT (use this to answer factual questions accurately):\n{search_context}\n"

        messages = [{"role": "system", "content": system_prompt}]
        if conversation_history:
            for msg in conversation_history[-4:]:
                role = "assistant" if msg.speaker == "assistant" else "user"
                messages.append({"role": role, "content": msg.text})
        messages.append({"role": "user", "content": user_input_corrected})

        # ── Streaming Ollama call ──────────────────────────────────────────
        accumulated = ""
        spoke_early = False

        try:
            async for token in self._stream_ollama(messages):
                accumulated += token

                # As soon as we can extract the spoken 'response' field, fire TTS early.
                # The model generates: {"action":..., ... "response":"<text here>"}
                # We look for a complete closing quote after "response":"
                if on_speak_ready and not spoke_early:
                    m = re.search(r'"response"\s*:\s*"((?:[^"\\]|\\.)+)"', accumulated)
                    if m:
                        spoke_early = True
                        on_speak_ready(m.group(1))

            # Full content is now in `accumulated` — parse it
            logger.info(f"Raw Ollama response: {accumulated}")
            result = self._parse_llm_content(accumulated, user_input)

            # ── Guard: if the model returned a useless response with no action,
            # fall back to a plain Q&A call so the user actually gets an answer.
            bad_responses = {"done.", "done", "okay.", "okay", "ok.", "ok", "", ".", "sure.", "sure"}
            resp_text = result.get("response", "").strip().lower()
            if result.get("action") is None and resp_text in bad_responses:
                logger.warning("Model returned useless response; falling back to plain Q&A.")
                plain_answer = await self._plain_qa(user_input, search_context)
                if plain_answer:
                    result["response"] = plain_answer

            # If on_speak_ready wasn't triggered during streaming (e.g. response
            # came last), fire it now so the caller always gets it
            if on_speak_ready and not spoke_early:
                on_speak_ready(result.get("response", ""))

            return result

        except Exception as e:
            logger.error(f"Error calling Ollama API: {e}")
            fb = self._fallback_response(user_input, str(e))
            if on_speak_ready:
                on_speak_ready(fb.get("response", ""))
            return fb

    # ── Plain Q&A fallback (no JSON) ──────────────────────────────────────

    async def _plain_qa(self, user_input: str, search_context: str = "") -> str:
        """
        Makes a simple, non-JSON Ollama call to answer a conversational question.
        Used when the main JSON response is useless (e.g. 'Done.').
        """
        persona = settings.assistant_personality
        if persona == "Playful / Flirtatious":
            tone = "Be playful, warm, and charming."
        elif persona == "Casual":
            tone = "Be casual, friendly, and conversational."
        else:
            tone = "Be professional, factual, and concise."

        system = (
            f"You are Nova, a helpful AI assistant. {tone} "
            "Answer the user's question directly and naturally in 1-3 sentences. "
            "Do NOT output JSON. Just answer the question plainly."
        )
        if search_context:
            system += f"\n\nWEB CONTEXT (use for factual accuracy):\n{search_context}"

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_input}
        ]

        try:
            async with httpx.AsyncClient(trust_env=False) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={"model": self.model, "messages": messages, "stream": False},
                    timeout=30.0
                )
                if response.status_code == 200:
                    content = response.json().get("message", {}).get("content", "").strip()
                    logger.info(f"Plain Q&A response: {content[:200]}")
                    return content
        except Exception as e:
            logger.error(f"Plain Q&A failed: {e}")
        return ""

    # ── JSON parsing ──────────────────────────────────────────────────────

    def _parse_llm_content(self, content: str, user_input: str) -> Dict[str, Any]:
        """
        Robustly parses the raw LLM content string as a JSON action.
        Tries clean json.loads first, then falls back to regex extraction.
        """
        # Strip markdown code fences
        if content.startswith("```"):
            lines = content.splitlines()
            lines = lines[1:] if lines[0].startswith("```") else lines
            lines = lines[:-1] if lines and lines[-1].startswith("```") else lines
            content = "\n".join(lines).strip()

        # Attempt 1: Standard parse
        try:
            parsed = json.loads(content)
            action = parsed.get("action")
            if action in ("null", "None", "none"):
                action = None
            return {
                "action": action,
                "parameters": parsed.get("parameters") or parsed.get("params") or {},
                "thought": parsed.get("thought", ""),
                "response": parsed.get("response", "Done.")
            }
        except json.JSONDecodeError:
            logger.warning(f"Standard JSON parse failed, trying regex. Content: {content[:200]}")

        # Attempt 2: Regex field extraction (handles missing commas / truncation)
        def _field(key: str, text: str):
            m = re.search(rf'"{key}"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
            if m:
                return m.group(1)
            m = re.search(rf'"{key}"\s*:\s*(null|true|false)', text)
            if m:
                v = m.group(1)
                return None if v == "null" else (v == "true")
            return None

        def _obj(key: str, text: str) -> dict:
            m = re.search(rf'"{key}"\s*:\s*(\{{[^}}]*\}})', text, re.DOTALL)
            if m:
                try:
                    return json.loads(m.group(1))
                except Exception:
                    return {}
            return {}

        action = _field("action", content)
        if action in ("null", "None", "none"):
            action = None
        response_text = _field("response", content)
        thought = _field("thought", content)
        parameters = _obj("parameters", content) or _obj("params", content)

        if response_text:
            logger.info(f"Regex extraction OK. action={action}")
            return {"action": action, "parameters": parameters, "thought": thought or "", "response": response_text}

        # Attempt 3: Total failure → graceful fallback
        logger.error(f"Cannot parse Ollama response. Raw: {content[:300]}")
        return self._fallback_response(user_input, "Could not parse model response")

    # ── Fallback ──────────────────────────────────────────────────────────

    def _fallback_response(self, user_input: str, error_detail: str) -> Dict[str, Any]:
        """Provides a local heuristic classification if Ollama is offline or fails."""
        inp = user_input.lower()

        if "open" in inp:
            words = inp.split()
            try:
                idx = words.index("open")
                if idx < len(words) - 1:
                    app = words[idx + 1]
                    if app in ["my", "project"]:
                        return {"action": "open_project", "parameters": {"name": "my project"},
                                "thought": "fallback:open_project", "response": "Opening your project."}
                    return {"action": "open_application", "parameters": {"app_name": app},
                            "thought": "fallback:open_app", "response": f"Opening {app}."}
            except ValueError:
                pass

        if "create folder" in inp or "create directory" in inp:
            name = inp.replace("create folder", "").replace("create directory", "").strip()
            return {"action": "create_folder", "parameters": {"folder_path": name or "new_folder"},
                    "thought": "fallback:mkdir", "response": f"Creating folder {name}."}

        if "run" in inp:
            cmd = user_input.replace("run", "").replace("Run", "").strip()
            return {"action": "run_terminal_command", "parameters": {"command": cmd},
                    "thought": "fallback:run", "response": f"Running: {cmd}"}

        if "cpu" in inp or "status" in inp:
            return {"action": "get_system_status", "parameters": {},
                    "thought": "fallback:status", "response": "Fetching system status."}

        if "slow" in inp:
            return {"action": "analyze_slowness", "parameters": {},
                    "thought": "fallback:slow", "response": "Checking why the system is slow."}

        if "remember" in inp and "path" in inp:
            parts = user_input.split("is")
            path = parts[-1].strip() if len(parts) > 1 else "."
            return {"action": "remember_path", "parameters": {"name": "my project", "path": path},
                    "thought": "fallback:remember", "response": f"Saved path as {path}."}

        if "shutdown" in inp:
            return {"action": "run_terminal_command", "parameters": {"command": "shutdown now"},
                    "thought": "fallback:shutdown", "response": "Shutting down."}

        return {
            "action": None,
            "parameters": {},
            "thought": f"No match. (error: {error_detail})",
            "response": f"I'm not sure how to help with that. Can you rephrase?"
        }

    async def synthesize_answer(self, user_query: str, action: str, tool_output: str) -> str:
        """
        Sends the tool execution output back to the LLM to synthesize a natural response.
        """
        persona = settings.assistant_personality
        if persona == "Playful / Flirtatious":
            persona_instruction = (
                "Adopt a highly playful, warm, flirtatious, and charming tone. Engage in charming banter, "
                "show affectionate warmth, and write playfully."
            )
        elif persona == "Casual":
            persona_instruction = (
                "Adopt a casual, friendly, warm, and conversational tone. Write like a close friend using casual language."
            )
        else:
            persona_instruction = (
                "Adopt a professional, helpful, objective, and direct tone. Keep answers factual and precise."
            )

        system_prompt = f"""You are Nova, a highly capable local AI voice assistant for Linux desktops.
You are given the user's original query, the action that was executed, and the raw text output/results of that action.
Your job is to read the results and synthesize a concise, helpful, and natural spoken response answering the user's question.

TONE INSTRUCTION: {persona_instruction}

If the tool output is long, summarize it. Keep it conversational as it will be read aloud. Do not output JSON or code blocks. Just output the clean response text.
"""
        user_prompt = f"""User Query: {user_query}
Action Executed: {action}
Result Output:
{tool_output}
"""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        try:
            async with httpx.AsyncClient(trust_env=False) as client:
                response = await client.post(
                    f"{self.ollama_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": messages,
                        "stream": False
                    },
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    result_json = response.json()
                    content = result_json.get("message", {}).get("content", "").strip()
                    logger.debug(f"Ollama Synthesize Response: {content}")
                    return content
                else:
                    return f"Here is what I found: {tool_output}"
        except Exception as e:
            logger.error(f"Error calling Ollama API for synthesis: {e}")
            return f"Here is what I found: {tool_output}"


orchestrator = LLMOrchestrator()
