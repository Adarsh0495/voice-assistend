from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from nova.database.models import Conversation, Memory, CommandLog
from datetime import datetime, timezone

class LongTermMemory:
    def __init__(self, db_session: AsyncSession):
        self.session = db_session

    async def add_message(self, speaker: str, text: str, session_id: str = "default") -> Conversation:
        """Saves a conversation message in history."""
        msg = Conversation(speaker=speaker, text=text, session_id=session_id)
        self.session.add(msg)
        await self.session.flush()
        return msg

    async def get_history(self, limit: int = 50, session_id: str = "default") -> list[Conversation]:
        """Gets the recent conversation history in chronological order."""
        query = select(Conversation).where(Conversation.session_id == session_id).order_by(Conversation.timestamp.desc()).limit(limit)
        result = await self.session.execute(query)
        # Return in chronological order
        return list(reversed(result.scalars().all()))

    async def set_memory(self, key: str, value: str) -> Memory:
        """Creates or updates a key-value preference/custom fact in long-term memory."""
        query = select(Memory).where(Memory.key == key)
        result = await self.session.execute(query)
        mem = result.scalar_one_or_none()
        if mem:
            mem.value = value
            mem.updated_at = datetime.now(timezone.utc)
        else:
            mem = Memory(key=key, value=value)
            self.session.add(mem)
        await self.session.flush()
        return mem

    async def get_memory(self, key: str, default: str = None) -> str:
        """Gets a key-value value from long-term memory."""
        query = select(Memory).where(Memory.key == key)
        result = await self.session.execute(query)
        mem = result.scalar_one_or_none()
        return mem.value if mem else default

    async def delete_memory(self, key: str) -> bool:
        """Deletes a key-value preference from long-term memory."""
        query = select(Memory).where(Memory.key == key)
        result = await self.session.execute(query)
        mem = result.scalar_one_or_none()
        if mem:
            await self.session.delete(mem)
            return True
        return False

    async def log_command(self, command: str, action_type: str, permission_level: int, status: str = "pending") -> CommandLog:
        """Logs a command execution and its security state."""
        log = CommandLog(command=command, action_type=action_type, permission_level=permission_level, status=status)
        self.session.add(log)
        await self.session.flush()
        return log

    async def update_command_status(self, log_id: int, status: str) -> bool:
        """Updates the status of a logged command (e.g. approved, executed, denied, failed)."""
        query = select(CommandLog).where(CommandLog.id == log_id)
        result = await self.session.execute(query)
        log = result.scalar_one_or_none()
        if log:
            log.status = status
            await self.session.flush()
            return True
        return False

    async def get_recent_commands(self, limit: int = 10) -> list[CommandLog]:
        """Gets the list of recently logged commands."""
        query = select(CommandLog).order_by(CommandLog.timestamp.desc()).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def clear_history(self, session_id: str = "default") -> bool:
        """Deletes all messages in conversation history for a specific session."""
        from sqlalchemy import delete
        query = delete(Conversation).where(Conversation.session_id == session_id)
        await self.session.execute(query)
        await self.session.flush()
        return True
