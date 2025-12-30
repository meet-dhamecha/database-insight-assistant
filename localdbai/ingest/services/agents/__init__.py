"""
Multi-Agent AI System for Database Insight Assistant.

This package provides a fully agentic AI architecture with:
- Multiple LLM providers (Gemini, Groq, HuggingFace, OpenRouter)
- Specialized agents for different tasks
- Orchestrator for routing and coordination
- Conversation memory for context persistence
- Tools registry for agent capabilities
- Self-correction mechanisms

Architecture:
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                         ORCHESTRATOR AGENT                              │
    │   Routes tasks → Coordinates agents → Synthesizes results               │
    ├─────────────────────────────────────────────────────────────────────────┤
    │                                                                         │
    │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
    │  │  SQL AGENT   │  │  ANALYST     │  │  REPORTER    │  │  MONITOR     │ │
    │  │  (queries)   │  │  (insights)  │  │  (reports)   │  │  (anomalies) │ │
    │  │   [GROQ]     │  │  [GEMINI]    │  │ [HUGGINGFACE]│  │ [OPENROUTER] │ │
    │  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
    │                                                                         │
    └─────────────────────────────────────────────────────────────────────────┘

Usage:
    from localdbai.ingest.services.agents import get_orchestrator, AgentContext
    
    orchestrator = get_orchestrator()
    context = AgentContext(
        query="Show me top 10 customers by revenue",
        datastore_id="uuid-here",
        available_tables=["customers", "orders"],
    )
    response = orchestrator.execute(context)
"""

# LLM Providers
from .llm_providers import (
    LLMProvider,
    LLMConfig,
    LLMResponse,
    Message,
    MessageRole,
    LLMManager,
    get_llm_manager,
    GeminiLLMClient,
    GroqLLMClient,
    HuggingFaceLLMClient,
    OpenRouterLLMClient,
)

# Base Agent Infrastructure
from .base import (
    BaseAgent,
    AgentContext,
    AgentResponse,
    AgentStep,
    AgentType,
    AgentStatus,
    ToolResult,
)

# Tools
from .tools import (
    Tool,
    ToolRegistry,
    get_tool_registry,
)

# Memory
from .memory import (
    ConversationMemory,
    MemoryEntry,
    MemoryStore,
    get_memory_store,
    get_session_memory,
)

# Specialized Agents
from .sql_agent import SQLAgent
from .analyst_agent import AnalystAgent
from .reporter_agent import ReporterAgent
from .monitor_agent import MonitorAgent

# Orchestrator
from .orchestrator import (
    AgentOrchestrator,
    RoutingDecision,
    get_orchestrator,
)


__all__ = [
    # LLM Providers
    'LLMProvider',
    'LLMConfig',
    'LLMResponse',
    'Message',
    'MessageRole',
    'LLMManager',
    'get_llm_manager',
    'GeminiLLMClient',
    'GroqLLMClient',
    'HuggingFaceLLMClient',
    'OpenRouterLLMClient',
    
    # Base
    'BaseAgent',
    'AgentContext',
    'AgentResponse',
    'AgentStep',
    'AgentType',
    'AgentStatus',
    'ToolResult',
    
    # Tools
    'Tool',
    'ToolRegistry',
    'get_tool_registry',
    
    # Memory
    'ConversationMemory',
    'MemoryEntry',
    'MemoryStore',
    'get_memory_store',
    'get_session_memory',
    
    # Agents
    'SQLAgent',
    'AnalystAgent',
    'ReporterAgent',
    'MonitorAgent',
    
    # Orchestrator
    'AgentOrchestrator',
    'RoutingDecision',
    'get_orchestrator',
]


# Version info
__version__ = '1.0.0'
__author__ = 'Database Insight Assistant'
