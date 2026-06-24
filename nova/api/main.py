import logging
# Trigger reload to load local Piper voice configurations and faster-whisper
import json
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from nova.config.settings import settings
from nova.database.connection import init_db
from nova.wakeword.detector import WakeWordDetector
from nova.api.routes import assistant, system, memory, plugins, voice
from nova.plugins.loader import plugin_loader

# Config JSON structured logger
class JSONFormatter(logging.Formatter):
    def format(self, record):
        log_entry = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "name": record.name,
            "message": record.getMessage()
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)

# Ensure logs dir exists
os.makedirs(os.path.dirname(settings.log_file_path), exist_ok=True)

logger = logging.getLogger()
logger.setLevel(settings.log_level)

# Remove default handlers to prevent double logs
for handler in logger.handlers[:]:
    logger.removeHandler(handler)

file_handler = logging.FileHandler(settings.log_file_path)
file_handler.setFormatter(JSONFormatter())
logger.addHandler(file_handler)

stream_handler = logging.StreamHandler()
stream_handler.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s [%(name)s]: %(message)s"))
logger.addHandler(stream_handler)

detector = None

def handle_voice_command(text: str):
    if not text.strip():
        logger.info("Speech command was empty.")
        return
    logger.info(f"Received speech command: '{text}'. Processing...")
    
    import asyncio
    from nova.api.routes.assistant import query_assistant, QueryRequest
    from nova.database.connection import async_session_factory
    
    async def run_query():
        try:
            async with async_session_factory() as session:
                req = QueryRequest(text=text, session_id="default")
                res = await query_assistant(req, db=session)
                logger.info(f"Speech command execution result: {res}")
        except Exception as e:
            logger.error(f"Error executing speech command '{text}': {e}", exc_info=True)
            
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_query())
    finally:
        loop.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup:
    logger.info("Initializing database...")
    try:
        await init_db()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        
    logger.info("Discovering and loading plugins...")
    plugin_loader.discover_and_load()
    
    global detector
    detector = WakeWordDetector(callback=handle_voice_command)
    detector.start()

    # Pre-warm the Ollama model so first user request is fast
    from nova.ai.orchestrator import orchestrator
    import asyncio
    asyncio.create_task(orchestrator.warm_up())

    yield
    # Shutdown:
    if detector:
        detector.stop()
    logger.info("Nova Voice Assistant service shut down.")

app = FastAPI(
    title="Nova Local AI Voice Assistant API",
    version="1.0.0",
    description="Production-grade local voice assistant API with security checks and automation systems.",
    lifespan=lifespan
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(assistant.router, prefix="/api")
app.include_router(system.router, prefix="/api")
app.include_router(memory.router, prefix="/api")
app.include_router(plugins.router, prefix="/api")
app.include_router(voice.router, prefix="/api")

# Mount frontend client dashboard build if compiled
frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
else:
    @app.get("/")
    def index():
        return {
            "name": "Nova Local AI Voice Assistant API",
            "status": "online",
            "docs": "/docs",
            "info": "Frontend static files are not compiled yet. Run 'npm run build' in frontend directory."
        }
