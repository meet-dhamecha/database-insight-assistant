"""
Agent API Views - Multi-Agent System Endpoints.

Provides REST API endpoints for the agentic AI system:
- Multi-agent orchestrated queries
- Direct agent access (SQL, Analyst, Reporter, Monitor)
- Conversation session management
- Agent status and configuration
"""

from __future__ import annotations

import logging
import uuid
from typing import Optional

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics

from .models import DataStore, TableProfile

logger = logging.getLogger(__name__)


class AgentQueryView(APIView):
    """
    Multi-Agent Orchestrated Query Endpoint.
    
    This is the main entry point for agentic AI queries.
    The orchestrator automatically routes to the best agent(s).
    
    POST /api/datastores/{id}/agent/query/
    {
        "question": "Show me top 10 customers by revenue",
        "session_id": "optional-session-uuid",  // For conversation memory
        "agent": "auto"  // auto, sql, analyst, reporter, monitor
    }
    """
    
    def post(self, request, *args, **kwargs):
        from .services.agents import (
            AgentContext,
            AgentType,
            get_orchestrator,
            get_session_memory,
        )
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        question = request.data.get("question", "")
        if not question:
            return Response(
                {"error": "Question is required"},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        session_id = request.data.get("session_id", str(uuid.uuid4()))
        agent_type = request.data.get("agent", "auto")
        
        try:
            # Build context from datastore
            context = self._build_context(datastore, question, session_id)
            
            # Get orchestrator
            orchestrator = get_orchestrator()
            
            # Execute based on agent selection
            if agent_type == "auto":
                response = orchestrator.execute(context)
            elif agent_type == "sql":
                response = orchestrator.query(context)
            elif agent_type == "analyst":
                response = orchestrator.analyze(context)
            elif agent_type == "reporter":
                response = orchestrator.generate_dashboard(context)
            elif agent_type == "monitor":
                response = orchestrator.monitor(context)
            else:
                response = orchestrator.execute(context)
            
            # Format response
            result = {
                "success": response.success,
                "agent": response.agent_name,
                "result": response.result,
                "error": response.error,
                "execution_time": response.execution_time,
                "session_id": session_id,
                "llm_usage": response.llm_usage,
            }
            
            if response.steps:
                result["steps"] = [
                    {"type": s.step_type, "content": s.content[:200]}
                    for s in response.steps[:10]
                ]
            
            return Response(result, status=status.HTTP_200_OK)
            
        except Exception as e:
            logger.exception("Agent query failed")
            return Response(
                {"error": str(e), "success": False},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def _build_context(self, datastore: DataStore, question: str, session_id: str):
        """Build AgentContext from datastore."""
        from .services.agents import AgentContext
        
        # Get table metadata
        tables = list(datastore.tables.values_list('table_name', flat=True))
        table_metadata = {}
        
        for profile in datastore.tables.all()[:20]:  # Limit to 20 tables
            table_metadata[profile.table_name] = {
                "columns": [c.get("name", "") for c in (profile.column_details or [])],
                "row_count": profile.row_count,
            }
        
        # Get relationships from metadata
        relationships = datastore.metadata.get("relationships", [])
        
        return AgentContext(
            query=question,
            datastore_id=str(datastore.id),
            datastore_name=datastore.name,
            db_type=datastore.db_type,
            is_online=datastore.is_online_database,
            available_tables=tables,
            table_metadata=table_metadata,
            relationships=relationships,
            session_id=session_id,
        )


class AgentSessionView(APIView):
    """
    Manage agent conversation sessions.
    
    GET: Get session history
    DELETE: Clear session memory
    """
    
    def get(self, request, session_id, *args, **kwargs):
        """Get session conversation history."""
        from .services.agents import get_session_memory
        
        try:
            memory = get_session_memory(session_id)
            history = [entry.to_dict() for entry in memory.entries[-20:]]
            
            return Response({
                "session_id": session_id,
                "message_count": len(memory.entries),
                "history": history,
                "context": memory.context,
            })
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def delete(self, request, session_id, *args, **kwargs):
        """Clear session memory."""
        from .services.agents import get_memory_store
        
        try:
            store = get_memory_store()
            store.delete(session_id)
            
            return Response({
                "message": f"Session {session_id} cleared",
            })
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AgentStatusView(APIView):
    """
    Get status of the multi-agent system.
    
    Returns:
    - Available LLM providers
    - Active agents
    - Configuration
    """
    
    def get(self, request, *args, **kwargs):
        try:
            from .services.agents import get_orchestrator, get_llm_manager
            
            llm_manager = get_llm_manager()
            orchestrator = get_orchestrator()
            
            # Get available providers
            providers = [p.value for p in llm_manager.get_available_providers()]
            
            # Get active agents
            agents = []
            for agent_type, agent in orchestrator.agents.items():
                agents.append({
                    "type": agent_type.value,
                    "name": agent.agent_name,
                    "provider": orchestrator.provider_assignments.get(agent_type, "auto").value
                    if hasattr(orchestrator.provider_assignments.get(agent_type, "auto"), "value")
                    else str(orchestrator.provider_assignments.get(agent_type, "auto")),
                })
            
            return Response({
                "status": "active",
                "llm_providers": providers,
                "agents": agents,
                "provider_count": len(providers),
                "agent_count": len(agents),
            })
            
        except Exception as e:
            logger.exception("Failed to get agent status")
            return Response({
                "status": "error",
                "error": str(e),
                "llm_providers": [],
                "agents": [],
            })


class AgentDashboardView(APIView):
    """
    Generate dashboard using the Reporter Agent.
    
    POST /api/datastores/{id}/agent/dashboard/
    {
        "prompt": "Create a sales overview dashboard",
        "session_id": "optional"
    }
    """
    
    def post(self, request, *args, **kwargs):
        from .services.agents import (
            AgentContext,
            get_orchestrator,
        )
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        prompt = request.data.get("prompt", "Create an overview dashboard")
        session_id = request.data.get("session_id", str(uuid.uuid4()))
        
        try:
            # Build context
            tables = list(datastore.tables.values_list('table_name', flat=True))
            table_metadata = {}
            
            for profile in datastore.tables.all()[:20]:
                table_metadata[profile.table_name] = {
                    "columns": [c.get("name", "") for c in (profile.column_details or [])],
                    "row_count": profile.row_count,
                }
            
            context = AgentContext(
                query=prompt,
                datastore_id=str(datastore.id),
                datastore_name=datastore.name,
                db_type=datastore.db_type,
                is_online=datastore.is_online_database,
                available_tables=tables,
                table_metadata=table_metadata,
                session_id=session_id,
            )
            
            # Use reporter agent directly
            orchestrator = get_orchestrator()
            response = orchestrator.generate_dashboard(context)
            
            return Response({
                "success": response.success,
                "dashboard": response.result,
                "error": response.error,
                "execution_time": response.execution_time,
            })
            
        except Exception as e:
            logger.exception("Dashboard generation failed")
            return Response(
                {"error": str(e), "success": False},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AgentAnalyzeView(APIView):
    """
    Analyze data using the Analyst Agent.
    
    POST /api/datastores/{id}/agent/analyze/
    {
        "query": "Analyze trends in sales data",
        "session_id": "optional"
    }
    """
    
    def post(self, request, *args, **kwargs):
        from .services.agents import (
            AgentContext,
            get_orchestrator,
        )
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        
        query = request.data.get("query", "Analyze this data")
        session_id = request.data.get("session_id", str(uuid.uuid4()))
        
        try:
            # Build context
            tables = list(datastore.tables.values_list('table_name', flat=True))
            table_metadata = {}
            
            for profile in datastore.tables.all()[:20]:
                table_metadata[profile.table_name] = {
                    "columns": [c.get("name", "") for c in (profile.column_details or [])],
                    "row_count": profile.row_count,
                }
            
            context = AgentContext(
                query=query,
                datastore_id=str(datastore.id),
                datastore_name=datastore.name,
                db_type=datastore.db_type,
                is_online=datastore.is_online_database,
                available_tables=tables,
                table_metadata=table_metadata,
                session_id=session_id,
            )
            
            # Use analyst agent
            orchestrator = get_orchestrator()
            response = orchestrator.analyze(context)
            
            return Response({
                "success": response.success,
                "insights": response.result,
                "error": response.error,
                "execution_time": response.execution_time,
            })
            
        except Exception as e:
            logger.exception("Analysis failed")
            return Response(
                {"error": str(e), "success": False},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class AgentMonitorView(APIView):
    """
    Run monitoring checks using the Monitor Agent.
    
    POST /api/datastores/{id}/agent/monitor/
    {
        "check_type": "all"  // all, quality, volume, schema
    }
    """
    
    def post(self, request, *args, **kwargs):
        from .services.agents import (
            AgentContext,
            get_orchestrator,
        )
        
        datastore = generics.get_object_or_404(DataStore, id=kwargs["id"])
        check_type = request.data.get("check_type", "all")
        
        try:
            # Build context
            tables = list(datastore.tables.values_list('table_name', flat=True))
            table_metadata = {}
            
            for profile in datastore.tables.all()[:20]:
                table_metadata[profile.table_name] = {
                    "columns": [c.get("name", "") for c in (profile.column_details or [])],
                    "row_count": profile.row_count,
                    "quality_score": profile.quality_score,
                }
            
            context = AgentContext(
                query=f"Run {check_type} monitoring checks",
                datastore_id=str(datastore.id),
                datastore_name=datastore.name,
                db_type=datastore.db_type,
                is_online=datastore.is_online_database,
                available_tables=tables,
                table_metadata=table_metadata,
            )
            
            # Use monitor agent
            orchestrator = get_orchestrator()
            response = orchestrator.monitor(context)
            
            return Response({
                "success": response.success,
                "monitoring_result": response.result,
                "error": response.error,
                "execution_time": response.execution_time,
            })
            
        except Exception as e:
            logger.exception("Monitoring failed")
            return Response(
                {"error": str(e), "success": False},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
