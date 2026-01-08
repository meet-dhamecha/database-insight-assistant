"""
Base Agent Infrastructure.

Provides foundational classes for building specialized AI agents.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from .llm_providers import (
    LLMConfig,
    LLMManager,
    LLMProvider,
    LLMResponse,
    Message,
    MessageRole,
    get_llm_manager,
)

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Types of specialized agents."""
    ORCHESTRATOR = "orchestrator"
    SQL = "sql"
    ANALYST = "analyst"
    REPORTER = "reporter"
    MONITOR = "monitor"
    CUSTOM = "custom"


class AgentStatus(Enum):
    """Agent execution status."""
    IDLE = "idle"
    THINKING = "thinking"
    EXECUTING = "executing"
    WAITING_FOR_TOOL = "waiting_for_tool"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ToolResult:
    """Result from a tool execution."""
    tool_name: str
    success: bool
    result: Any
    error: Optional[str] = None
    execution_time: float = 0.0


@dataclass
class AgentStep:
    """A single step in the agent's execution."""
    step_id: str
    step_type: str
    content: str
    timestamp: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)
    tool_result: Optional[ToolResult] = None


@dataclass
class AgentResponse:
    """Standardized response from an agent."""
    agent_type: AgentType
    agent_name: str
    success: bool
    result: Any
    error: Optional[str] = None
    steps: List[AgentStep] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_time: float = 0.0
    llm_usage: Dict[str, int] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_type": self.agent_type.value,
            "agent_name": self.agent_name,
            "success": self.success,
            "result": self.result,
            "error": self.error,
            "execution_time": self.execution_time,
        }


@dataclass
class AgentContext:
    """Shared context for agent execution."""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    query: str = ""
    datastore_id: Optional[str] = None
    datastore_name: Optional[str] = None
    db_type: str = "sqlite"
    is_online: bool = False
    schema_context: str = ""
    available_tables: List[str] = field(default_factory=list)
    table_metadata: Dict[str, Any] = field(default_factory=dict)
    sample_data: Dict[str, List[Dict]] = field(default_factory=dict)
    relationships: List[Dict] = field(default_factory=list)
    related_datastores: List[Dict] = field(default_factory=list)
    conversation_history: List[Dict] = field(default_factory=list)
    session_id: Optional[str] = None
    max_iterations: int = 10
    temperature: float = 0.7
    preferred_provider: Optional[LLMProvider] = None
    accumulated_results: List[Any] = field(default_factory=list)
    
    def add_message(self, role: str, content: str):
        self.conversation_history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
        })
    
    def get_messages(self) -> List[Message]:
        messages = []
        for msg in self.conversation_history:
            role = MessageRole[msg["role"].upper()]
            messages.append(Message(role=role, content=msg["content"]))
        return messages


class BaseAgent(ABC):
    """Abstract base class for all AI agents."""
    
    agent_type: AgentType = AgentType.CUSTOM
    agent_name: str = "BaseAgent"
    max_retries: int = 3
    
    def __init__(
        self,
        llm_manager: Optional[LLMManager] = None,
        provider: Optional[LLMProvider] = None,
    ):
        self.llm_manager = llm_manager or get_llm_manager()
        self.preferred_provider = provider
        self.steps: List[AgentStep] = []
        self.status = AgentStatus.IDLE
        self.tools: Dict[str, Dict] = {}
        self._total_usage: Dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
    
    @abstractmethod
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the system prompt for this agent."""
        pass
    
    @abstractmethod
    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute the agent's main logic."""
        pass
    
    def chat(self, messages: List[Message], config: Optional[LLMConfig] = None) -> LLMResponse:
        response = self.llm_manager.chat(
            messages=messages,
            config=config,
            provider=self.preferred_provider,
        )
        for key in self._total_usage:
            self._total_usage[key] += response.usage.get(key, 0)
        return response
    
    def add_step(self, step_type: str, content: str, metadata: Optional[Dict] = None):
        step = AgentStep(
            step_id=str(uuid.uuid4()),
            step_type=step_type,
            content=content,
            timestamp=datetime.now(),
            metadata=metadata or {},
        )
        self.steps.append(step)
        return step
    
    def register_tool(self, name: str, func: Callable, description: str = ""):
        self.tools[name] = {"function": func, "description": description}
    
    def execute_tool(self, tool_name: str, **kwargs) -> ToolResult:
        if tool_name not in self.tools:
            return ToolResult(tool_name=tool_name, success=False, result=None, error="Tool not found")
        
        start_time = time.time()
        try:
            result = self.tools[tool_name]["function"](**kwargs)
            return ToolResult(
                tool_name=tool_name,
                success=True,
                result=result,
                execution_time=time.time() - start_time,
            )
        except Exception as e:
            return ToolResult(
                tool_name=tool_name,
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
    
    def create_response(self, success: bool, result: Any, error: Optional[str] = None,
                        execution_time: float = 0.0, metadata: Optional[Dict[str, Any]] = None) -> AgentResponse:
        return AgentResponse(
            agent_type=self.agent_type,
            agent_name=self.agent_name,
            success=success,
            result=result,
            error=error,
            steps=self.steps.copy(),
            metadata=metadata or {},
            execution_time=execution_time,
            llm_usage=self._total_usage.copy(),
        )
    
    def parse_json_response(self, text: str) -> Dict[str, Any]:
        try:
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            return json.loads(text)
        except (json.JSONDecodeError, IndexError):
            return {"raw": text}
    
    def clear_steps(self):
        self.steps = []
        self._total_usage = {"prompt_tokens": 0, "completion_tokens": 0}
