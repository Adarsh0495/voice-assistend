from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from nova.database.connection import get_db
from nova.memory.long_term import LongTermMemory
from typing import List

router = APIRouter(prefix="/memory", tags=["Memory Management"])

class MemorySetRequest(BaseModel):
    key: str
    value: str

class ConversationResponse(BaseModel):
    id: int
    session_id: str
    speaker: str
    text: str
    timestamp: str

    class Config:
        from_attributes = True

@router.get("/history")
async def get_history(limit: int = 50, session_id: str = "default", db: AsyncSession = Depends(get_db)):
    """Fetches chat message logs in chronological order."""
    ltm = LongTermMemory(db)
    history = await ltm.get_history(limit=limit, session_id=session_id)
    return [
        {
            "id": h.id,
            "session_id": h.session_id,
            "speaker": h.speaker,
            "text": h.text,
            "timestamp": h.timestamp.isoformat()
        }
        for h in history
    ]

@router.post("/set")
async def set_memory(req: MemorySetRequest, db: AsyncSession = Depends(get_db)):
    """Sets a long-term memory key-value preference."""
    ltm = LongTermMemory(db)
    mem = await ltm.set_memory(req.key, req.value)
    await db.commit()
    return {"key": mem.key, "value": mem.value, "updated_at": mem.updated_at.isoformat()}

@router.get("/get/{key}")
async def get_memory(key: str, db: AsyncSession = Depends(get_db)):
    """Gets a specific long-term memory value by key."""
    ltm = LongTermMemory(db)
    val = await ltm.get_memory(key)
    if val is None:
        raise HTTPException(status_code=404, detail="Memory key not found")
    return {"key": key, "value": val}

@router.delete("/delete/{key}")
async def delete_memory(key: str, db: AsyncSession = Depends(get_db)):
    """Deletes a key-value memory record."""
    ltm = LongTermMemory(db)
    deleted = await ltm.delete_memory(key)
    if not deleted:
        raise HTTPException(status_code=404, detail="Memory key not found")
    await db.commit()
    return {"success": True, "message": f"Deleted key {key}"}


@router.delete("/history/clear")
async def clear_history(session_id: str = "default", db: AsyncSession = Depends(get_db)):
    """Deletes all conversation history messages for a specific session."""
    ltm = LongTermMemory(db)
    await ltm.clear_history(session_id=session_id)
    await db.commit()
    return {"success": True, "message": f"Cleared history for session {session_id}"}
