"""
Agent API URL Routes.

Provides endpoints for the Multi-Agent AI System:
- Orchestrated queries
- Direct agent access
- Session management
- System status
"""

from django.urls import path

from . import agent_views


urlpatterns = [
    # ==========================================================================
    # MULTI-AGENT SYSTEM ENDPOINTS
    # ==========================================================================
    
    # System status - check available providers and agents
    path(
        "agents/status/",
        agent_views.AgentStatusView.as_view(),
        name="agent-status",
    ),
    
    # Session management
    path(
        "agents/sessions/<str:session_id>/",
        agent_views.AgentSessionView.as_view(),
        name="agent-session",
    ),
    
    # ==========================================================================
    # ORCHESTRATED QUERY (Main Entry Point)
    # ==========================================================================
    # This automatically routes to the best agent(s) based on the query
    
    path(
        "datastores/<uuid:id>/agent/query/",
        agent_views.AgentQueryView.as_view(),
        name="agent-query",
    ),
    
    # ==========================================================================
    # SPECIALIZED AGENT ENDPOINTS
    # ==========================================================================
    # Direct access to specific agents for focused tasks
    
    # Dashboard generation (Reporter Agent)
    path(
        "datastores/<uuid:id>/agent/dashboard/",
        agent_views.AgentDashboardView.as_view(),
        name="agent-dashboard",
    ),
    
    # Data analysis (Analyst Agent)
    path(
        "datastores/<uuid:id>/agent/analyze/",
        agent_views.AgentAnalyzeView.as_view(),
        name="agent-analyze",
    ),
    
    # Monitoring checks (Monitor Agent)
    path(
        "datastores/<uuid:id>/agent/monitor/",
        agent_views.AgentMonitorView.as_view(),
        name="agent-monitor",
    ),
]
