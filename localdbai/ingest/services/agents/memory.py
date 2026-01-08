"""
Conversation Memory System.

Provides persistent conversation memory for agents:
- Session-based memory
- Context summarization
- Entity extraction
- Memory retrieval
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class MemoryEntry:
    """A single memory entry."""
    id: str
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Extracted information
    tables_mentioned: List[str] = field(default_factory=list)
    sql_queries: List[str] = field(default_factory=list)
    entities: Dict[str, str] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "tables_mentioned": self.tables_mentioned,
            "sql_queries": self.sql_queries,
            "entities": self.entities,
        }


class ConversationMemory:
    """
    Conversation memory manager for maintaining context across interactions.
    
    Features:
    - Stores conversation history per session
    - Extracts entities and context from conversations
    - Provides relevant context for follow-up queries
    - Summarizes long conversations
    
    Usage:
        memory = ConversationMemory(session_id="user_123")
        memory.add_user_message("Show me sales data")
        memory.add_assistant_message("Here are the sales...", sql="SELECT...")
        
        # Get context for follow-up
        context = memory.get_context_for_query("Now filter by region")
    """
    
    MAX_HISTORY_LENGTH = 50
    SUMMARY_THRESHOLD = 20
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.entries: List[MemoryEntry] = []
        self.context: Dict[str, Any] = {
            "last_tables": [],
            "last_sql": None,
            "active_filters": {},
            "entities": {},
        }
        self.created_at = datetime.now()
        self.last_activity = datetime.now()
    
    def add_user_message(
        self,
        content: str,
        metadata: Optional[Dict] = None,
    ) -> MemoryEntry:
        """Add a user message to memory."""
        entry = self._create_entry("user", content, metadata)
        self._extract_user_intent(entry)
        self.entries.append(entry)
        self.last_activity = datetime.now()
        return entry
    
    def add_assistant_message(
        self,
        content: str,
        sql: Optional[str] = None,
        tables: Optional[List[str]] = None,
        metadata: Optional[Dict] = None,
    ) -> MemoryEntry:
        """Add an assistant message to memory."""
        entry = self._create_entry("assistant", content, metadata)
        
        if sql:
            entry.sql_queries.append(sql)
            self.context["last_sql"] = sql
        
        if tables:
            entry.tables_mentioned = tables
            self.context["last_tables"] = tables
        
        self.entries.append(entry)
        self.last_activity = datetime.now()
        return entry
    
    def add_system_message(self, content: str) -> MemoryEntry:
        """Add a system message to memory."""
        entry = self._create_entry("system", content)
        self.entries.append(entry)
        return entry
    
    def get_recent_messages(self, count: int = 10) -> List[MemoryEntry]:
        """Get the most recent messages."""
        return self.entries[-count:]
    
    def get_context_for_query(self, query: str) -> Dict[str, Any]:
        """
        Get relevant context for a new query.
        
        This analyzes the query and provides:
        - Whether it's a follow-up question
        - Relevant previous context
        - Tables and entities to consider
        """
        is_followup = self._is_followup_query(query)
        
        context = {
            "is_followup": is_followup,
            "last_tables": self.context["last_tables"],
            "last_sql": self.context["last_sql"],
            "entities": self.context["entities"],
            "recent_history": [],
        }
        
        # Add recent relevant history
        for entry in self.entries[-5:]:
            context["recent_history"].append({
                "role": entry.role,
                "content": entry.content[:200],
                "tables": entry.tables_mentioned,
            })
        
        # If it's a follow-up, include more context
        if is_followup:
            context["enhanced_query"] = self._enhance_followup_query(query)
        
        return context
    
    def get_formatted_history(self, max_tokens: int = 2000) -> str:
        """Get formatted conversation history for LLM context."""
        history_parts = []
        total_chars = 0
        
        for entry in reversed(self.entries[-10:]):
            msg = f"{entry.role.upper()}: {entry.content}"
            if entry.sql_queries:
                msg += f"\n[SQL: {entry.sql_queries[0][:100]}...]"
            
            if total_chars + len(msg) > max_tokens * 4:
                break
            
            history_parts.insert(0, msg)
            total_chars += len(msg)
        
        return "\n\n".join(history_parts)
    
    def clear(self):
        """Clear all memory."""
        self.entries = []
        self.context = {
            "last_tables": [],
            "last_sql": None,
            "active_filters": {},
            "entities": {},
        }
    
    def _create_entry(
        self,
        role: str,
        content: str,
        metadata: Optional[Dict] = None,
    ) -> MemoryEntry:
        """Create a new memory entry."""
        entry_id = hashlib.md5(
            f"{self.session_id}:{datetime.now().isoformat()}:{content[:50]}".encode()
        ).hexdigest()[:12]
        
        return MemoryEntry(
            id=entry_id,
            role=role,
            content=content,
            timestamp=datetime.now(),
            metadata=metadata or {},
        )
    
    def _is_followup_query(self, query: str) -> bool:
        """Check if the query is a follow-up question."""
        followup_indicators = [
            "and ", "also ", "what about ", "show me ", "now ", "then ",
            "filter ", "sort ", "group ", "compare ", "the same ",
            "those ", "these ", "that ", "this ", "it ", "them ",
        ]
        query_lower = query.lower().strip()
        return any(query_lower.startswith(ind) for ind in followup_indicators)
    
    def _enhance_followup_query(self, query: str) -> str:
        """Enhance a follow-up query with context."""
        if not self.context["last_tables"]:
            return query
        
        tables = ", ".join(self.context["last_tables"])
        last_sql = self.context.get("last_sql", "")
        
        enhanced = f"""
Previous context:
- Tables discussed: {tables}
- Previous SQL: {last_sql[:200] if last_sql else 'None'}

Follow-up question: {query}
"""
        return enhanced.strip()
    
    def _extract_user_intent(self, entry: MemoryEntry):
        """Extract intent and entities from user message."""
        content_lower = entry.content.lower()
        
        # Extract table mentions (simple heuristic)
        words = content_lower.split()
        for word in words:
            if word in self.context.get("known_tables", []):
                entry.tables_mentioned.append(word)
        
        # Extract filter patterns
        if "where" in content_lower or "filter" in content_lower:
            entry.metadata["has_filter"] = True
        
        if "group by" in content_lower or "by " in content_lower:
            entry.metadata["has_grouping"] = True


class MemoryStore:
    """
    In-memory store for multiple conversation sessions.
    
    In production, this could be backed by Redis or a database.
    """
    
    def __init__(self, ttl_hours: int = 24):
        self._sessions: Dict[str, ConversationMemory] = {}
        self._ttl = timedelta(hours=ttl_hours)
    
    def get_or_create(self, session_id: str) -> ConversationMemory:
        """Get existing session or create new one."""
        self._cleanup_expired()
        
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationMemory(session_id)
        
        return self._sessions[session_id]
    
    def get(self, session_id: str) -> Optional[ConversationMemory]:
        """Get session if exists."""
        return self._sessions.get(session_id)
    
    def delete(self, session_id: str):
        """Delete a session."""
        if session_id in self._sessions:
            del self._sessions[session_id]
    
    def _cleanup_expired(self):
        """Remove expired sessions."""
        now = datetime.now()
        expired = [
            sid for sid, mem in self._sessions.items()
            if now - mem.last_activity > self._ttl
        ]
        for sid in expired:
            del self._sessions[sid]


# Global memory store
_memory_store: Optional[MemoryStore] = None


def get_memory_store() -> MemoryStore:
    """Get the global memory store."""
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStore()
    return _memory_store


def get_session_memory(session_id: str) -> ConversationMemory:
    """Convenience function to get session memory."""
    return get_memory_store().get_or_create(session_id)
