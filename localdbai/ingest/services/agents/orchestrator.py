"""
Agent Orchestrator - The central coordinator for the multi-agent system.

This is the main entry point for all agent operations. It:
- Routes tasks to appropriate specialized agents
- Coordinates multi-agent workflows
- Manages conversation memory
- Handles errors and fallbacks
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Type

from .base import (
    AgentContext,
    AgentResponse,
    AgentStatus,
    AgentType,
    BaseAgent,
)
from .llm_providers import (
    LLMConfig,
    LLMManager,
    LLMProvider,
    Message,
    MessageRole,
    get_llm_manager,
)
from .memory import ConversationMemory, get_session_memory
from .sql_agent import SQLAgent
from .analyst_agent import AnalystAgent
from .reporter_agent import ReporterAgent
from .monitor_agent import MonitorAgent

logger = logging.getLogger(__name__)


@dataclass
class RoutingDecision:
    """Decision about which agent(s) should handle a request."""
    primary_agent: AgentType
    supporting_agents: List[AgentType]
    reasoning: str
    confidence: float
    requires_multi_agent: bool = False


class AgentOrchestrator(BaseAgent):
    """
    Agent Orchestrator - Routes and coordinates multi-agent workflows.
    
    This is the main entry point for the agentic system. It:
    1. Analyzes incoming requests
    2. Routes to appropriate specialized agents
    3. Coordinates multi-step workflows
    4. Maintains conversation memory
    5. Synthesizes results from multiple agents
    
    Architecture:
        ┌─────────────────────────────────────────────────────────────────┐
        │                      ORCHESTRATOR                               │
        │   ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐           │
        │   │   SQL   │  │ ANALYST │  │REPORTER │  │ MONITOR │           │
        │   │  Agent  │  │  Agent  │  │  Agent  │  │  Agent  │           │
        │   └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘           │
        │        └────────────┴────────────┴────────────┘                 │
        │                         ▲                                       │
        │                         │ Routes tasks                          │
        │                    ┌────┴────┐                                  │
        │                    │ ROUTER  │                                  │
        │                    └────┬────┘                                  │
        │                         ▲                                       │
        │                    User Query                                   │
        └─────────────────────────────────────────────────────────────────┘
    
    Usage:
        orchestrator = AgentOrchestrator()
        context = AgentContext(
            query="Show me top 10 customers",
            datastore_id="uuid",
            available_tables=["customers", "orders"],
        )
        response = orchestrator.execute(context)
    """
    
    agent_type = AgentType.ORCHESTRATOR
    agent_name = "Orchestrator"
    
    # Agent registry
    AGENT_CLASSES: Dict[AgentType, Type[BaseAgent]] = {
        AgentType.SQL: SQLAgent,
        AgentType.ANALYST: AnalystAgent,
        AgentType.REPORTER: ReporterAgent,
        AgentType.MONITOR: MonitorAgent,
    }
    
    # Provider assignments for load balancing
    DEFAULT_PROVIDER_ASSIGNMENTS: Dict[AgentType, LLMProvider] = {
        AgentType.ORCHESTRATOR: LLMProvider.GEMINI,
        AgentType.SQL: LLMProvider.GROQ,
        AgentType.ANALYST: LLMProvider.GEMINI,
        AgentType.REPORTER: LLMProvider.HUGGINGFACE,
        AgentType.MONITOR: LLMProvider.OPENROUTER,
    }
    
    def __init__(
        self,
        llm_manager: Optional[LLMManager] = None,
        provider_assignments: Optional[Dict[AgentType, LLMProvider]] = None,
    ):
        """
        Initialize the orchestrator.
        
        Args:
            llm_manager: LLM manager instance
            provider_assignments: Custom provider assignments per agent type
        """
        super().__init__(llm_manager=llm_manager)
        
        # Configure provider assignments
        self.provider_assignments = provider_assignments or {}
        self._configure_provider_assignments()
        
        # Initialize agent pool
        self.agents: Dict[AgentType, BaseAgent] = {}
        self._initialize_agents()
    
    def _configure_provider_assignments(self):
        """Configure which LLM provider each agent uses."""
        available = self.llm_manager.get_available_providers()
        
        for agent_type, default_provider in self.DEFAULT_PROVIDER_ASSIGNMENTS.items():
            if agent_type not in self.provider_assignments:
                # Use default if available, otherwise use first available
                if default_provider in available:
                    self.provider_assignments[agent_type] = default_provider
                elif available:
                    self.provider_assignments[agent_type] = available[0]
        
        logger.info(f"Provider assignments: {self.provider_assignments}")
    
    def _initialize_agents(self):
        """Initialize specialized agents."""
        for agent_type, agent_class in self.AGENT_CLASSES.items():
            provider = self.provider_assignments.get(agent_type)
            try:
                self.agents[agent_type] = agent_class(provider=provider)
                logger.info(f"Initialized {agent_type.value} agent with provider: {provider}")
            except Exception as e:
                logger.warning(f"Failed to initialize {agent_type.value} agent: {e}")
    
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the orchestrator's system prompt."""
        available_agents = list(self.agents.keys())
        agent_descriptions = "\n".join([
            f"- {a.value}: {self.agents[a].agent_name}" for a in available_agents
        ])
        
        return f"""You are the Orchestrator Agent for a Database Insight Assistant.

YOUR ROLE:
Route user requests to the most appropriate specialized agent(s).

AVAILABLE AGENTS:
{agent_descriptions}

AGENT CAPABILITIES:
- SQL: Query generation, data retrieval, SQL execution
- ANALYST: Pattern detection, trend analysis, anomaly detection, insights
- REPORTER: Dashboard generation, report creation, visualizations
- MONITOR: Data quality monitoring, alerting, threshold checks

RESPONSE FORMAT:
You MUST respond with JSON:
{{
    "routing": {{
        "primary_agent": "sql|analyst|reporter|monitor",
        "supporting_agents": ["optional additional agents"],
        "reasoning": "Why this routing decision",
        "confidence": 0.95
    }},
    "task_breakdown": [
        {{
            "agent": "agent_type",
            "task": "Specific task description",
            "depends_on": null
        }}
    ],
    "enhanced_query": "Optionally reformulated user query for clarity"
}}

ROUTING GUIDELINES:
1. SQL Agent: Data queries, SELECT/INSERT/UPDATE operations, row retrieval
2. Analyst Agent: "Analyze", "trends", "patterns", "insights", "anomalies"
3. Reporter Agent: "Dashboard", "report", "visualization", "chart"
4. Monitor Agent: "Monitor", "quality", "alert", "health check"

When multiple agents are needed, specify the execution order in task_breakdown.
"""

    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute the orchestrated agent workflow."""
        self.clear_steps()
        start_time = time.time()
        self.status = AgentStatus.THINKING
        
        try:
            # Step 1: Get/create conversation memory
            memory = self._get_memory(context)
            memory.add_user_message(context.query)
            
            # Step 2: Analyze and route the request
            self.add_step("thought", f"Analyzing request: {context.query}")
            routing = self._route_request(context)
            self.add_step("action", f"Routing to: {routing.primary_agent.value}")
            
            # Step 3: Execute with the appropriate agent(s)
            if routing.requires_multi_agent:
                result = self._execute_multi_agent(context, routing)
            else:
                result = self._execute_single_agent(context, routing)
            
            # Step 4: Store response in memory
            if result.success:
                memory.add_assistant_message(
                    content=str(result.result)[:500],
                    tables=context.available_tables,
                )
            
            # Step 5: Synthesize final response
            final_result = self._synthesize_response(context, routing, result)
            
            return self.create_response(
                success=True,
                result=final_result,
                execution_time=time.time() - start_time,
                metadata={
                    "routing": {
                        "primary": routing.primary_agent.value,
                        "confidence": routing.confidence,
                    },
                    "session_id": context.session_id,
                },
            )
            
        except Exception as e:
            logger.error(f"Orchestrator error: {e}", exc_info=True)
            return self.create_response(
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
        finally:
            self.status = AgentStatus.COMPLETED
    
    def _get_memory(self, context: AgentContext) -> ConversationMemory:
        """Get or create conversation memory for the session."""
        session_id = context.session_id or str(uuid.uuid4())
        context.session_id = session_id
        return get_session_memory(session_id)
    
    def _route_request(self, context: AgentContext) -> RoutingDecision:
        """Determine which agent(s) should handle this request."""
        # First, try quick pattern-based routing
        quick_route = self._quick_route(context.query)
        if quick_route:
            return quick_route
        
        # Use LLM for complex routing decisions
        return self._llm_route(context)
    
    def _quick_route(self, query: str) -> Optional[RoutingDecision]:
        """Quick pattern-based routing for common queries."""
        query_lower = query.lower()
        
        # Dashboard/Report patterns
        if any(w in query_lower for w in ["dashboard", "report", "chart", "visualization"]):
            return RoutingDecision(
                primary_agent=AgentType.REPORTER,
                supporting_agents=[AgentType.SQL],
                reasoning="Dashboard/report request detected",
                confidence=0.9,
            )
        
        # Analysis patterns
        if any(w in query_lower for w in ["analyze", "trend", "pattern", "insight", "anomaly"]):
            return RoutingDecision(
                primary_agent=AgentType.ANALYST,
                supporting_agents=[AgentType.SQL],
                reasoning="Analysis request detected",
                confidence=0.85,
            )
        
        # Monitoring patterns
        if any(w in query_lower for w in ["monitor", "quality", "alert", "health"]):
            return RoutingDecision(
                primary_agent=AgentType.MONITOR,
                supporting_agents=[],
                reasoning="Monitoring request detected",
                confidence=0.9,
            )
        
        # Default to SQL for data queries
        if any(w in query_lower for w in ["show", "get", "select", "find", "list", "count", "how many"]):
            return RoutingDecision(
                primary_agent=AgentType.SQL,
                supporting_agents=[],
                reasoning="Data query detected",
                confidence=0.85,
            )
        
        return None
    
    def _llm_route(self, context: AgentContext) -> RoutingDecision:
        """Use LLM for complex routing decisions."""
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=f"Route this request: {context.query}"),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.2, max_tokens=500))
        routing_data = self.parse_json_response(response.content)
        
        # Parse routing decision
        routing = routing_data.get("routing", {})
        primary = routing.get("primary_agent", "sql")
        
        try:
            primary_type = AgentType(primary)
        except ValueError:
            primary_type = AgentType.SQL
        
        supporting = []
        for s in routing.get("supporting_agents", []):
            try:
                supporting.append(AgentType(s))
            except ValueError:
                pass
        
        return RoutingDecision(
            primary_agent=primary_type,
            supporting_agents=supporting,
            reasoning=routing.get("reasoning", "LLM-based routing"),
            confidence=routing.get("confidence", 0.7),
            requires_multi_agent=len(supporting) > 0,
        )
    
    def _execute_single_agent(
        self,
        context: AgentContext,
        routing: RoutingDecision,
    ) -> AgentResponse:
        """Execute with a single agent."""
        agent = self.agents.get(routing.primary_agent)
        
        if not agent:
            # Fallback to SQL agent
            agent = self.agents.get(AgentType.SQL)
            if not agent:
                raise ValueError("No agents available")
        
        self.add_step("action", f"Executing with {agent.agent_name}")
        return agent.execute(context)
    
    def _execute_multi_agent(
        self,
        context: AgentContext,
        routing: RoutingDecision,
    ) -> AgentResponse:
        """Execute with multiple agents in sequence."""
        results = []
        
        # Execute primary agent first
        primary = self.agents.get(routing.primary_agent)
        if primary:
            self.add_step("action", f"Executing primary: {primary.agent_name}")
            primary_result = primary.execute(context)
            results.append({"agent": routing.primary_agent.value, "result": primary_result})
            
            # Add primary result to context for supporting agents
            if primary_result.success:
                context.accumulated_results.append(primary_result.result)
        
        # Execute supporting agents
        for agent_type in routing.supporting_agents:
            agent = self.agents.get(agent_type)
            if agent:
                self.add_step("action", f"Executing supporting: {agent.agent_name}")
                result = agent.execute(context)
                results.append({"agent": agent_type.value, "result": result})
        
        # Combine results
        combined_result = {
            "multi_agent": True,
            "agents_used": [r["agent"] for r in results],
            "results": results,
        }
        
        return AgentResponse(
            agent_type=AgentType.ORCHESTRATOR,
            agent_name="MultiAgentWorkflow",
            success=all(r["result"].success for r in results),
            result=combined_result,
        )
    
    def _synthesize_response(
        self,
        context: AgentContext,
        routing: RoutingDecision,
        result: AgentResponse,
    ) -> Dict[str, Any]:
        """Synthesize the final response."""
        return {
            "query": context.query,
            "agent": routing.primary_agent.value,
            "success": result.success,
            "result": result.result,
            "error": result.error,
            "execution_time": result.execution_time,
            "steps": [s.content for s in result.steps[:10]],
        }
    
    # Convenience methods for direct agent access
    def query(self, context: AgentContext) -> AgentResponse:
        """Execute a SQL query."""
        agent = self.agents.get(AgentType.SQL)
        if agent:
            return agent.execute(context)
        raise ValueError("SQL agent not available")
    
    def analyze(self, context: AgentContext) -> AgentResponse:
        """Execute data analysis."""
        agent = self.agents.get(AgentType.ANALYST)
        if agent:
            return agent.execute(context)
        raise ValueError("Analyst agent not available")
    
    def generate_dashboard(self, context: AgentContext) -> AgentResponse:
        """Generate a dashboard."""
        agent = self.agents.get(AgentType.REPORTER)
        if agent:
            return agent.execute(context)
        raise ValueError("Reporter agent not available")
    
    def monitor(self, context: AgentContext) -> AgentResponse:
        """Run monitoring checks."""
        agent = self.agents.get(AgentType.MONITOR)
        if agent:
            return agent.execute(context)
        raise ValueError("Monitor agent not available")


# Singleton instance
_orchestrator: Optional[AgentOrchestrator] = None


def get_orchestrator() -> AgentOrchestrator:
    """Get the global orchestrator instance."""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = AgentOrchestrator()
    return _orchestrator
