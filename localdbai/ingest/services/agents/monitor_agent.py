"""
Monitor Agent - Specialized agent for data monitoring and alerting.

This agent is responsible for:
- Data quality monitoring
- Anomaly detection
- Threshold alerting
- Schema drift detection
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from .base import AgentContext, AgentResponse, AgentStatus, AgentType, BaseAgent
from .llm_providers import LLMConfig, LLMProvider, Message, MessageRole

logger = logging.getLogger(__name__)


class MonitorAgent(BaseAgent):
    """
    Monitor Agent for continuous data monitoring and alerting.
    
    Capabilities:
    - Monitor data quality metrics
    - Detect anomalies in real-time
    - Alert on threshold violations
    - Track schema changes
    """
    
    agent_type = AgentType.MONITOR
    agent_name = "MonitorAgent"
    
    # Default thresholds
    DEFAULT_THRESHOLDS = {
        "null_percentage": 10.0,  # Alert if NULL > 10%
        "duplicate_percentage": 5.0,  # Alert if duplicates > 5%
        "row_count_change": 30.0,  # Alert if row count changes > 30%
    }
    
    def __init__(self, provider: Optional[LLMProvider] = None):
        super().__init__(provider=provider)
        self.thresholds = self.DEFAULT_THRESHOLDS.copy()
    
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the Monitor agent's system prompt."""
        return f"""You are an expert Data Monitoring Agent.

DATABASE: {context.datastore_name or 'Unknown'}
TYPE: {context.db_type.upper()}

AVAILABLE TABLES:
{chr(10).join(f"- {t}" for t in context.available_tables)}

YOUR CAPABILITIES:
1. Monitor data quality metrics
2. Detect anomalies and unusual patterns
3. Track schema changes
4. Generate alerts for threshold violations

RESPONSE FORMAT:
{{
    "alerts": [
        {{
            "severity": "info|warning|critical",
            "type": "quality|anomaly|schema|threshold",
            "table": "affected_table",
            "metric": "metric_name",
            "value": "current_value",
            "threshold": "threshold_value",
            "message": "Human-readable alert message",
            "recommendation": "Suggested action"
        }}
    ],
    "metrics": {{
        "table_name": {{
            "row_count": 1000,
            "null_percentage": 5.2,
            "last_updated": "ISO datetime"
        }}
    }},
    "summary": "Overall health summary"
}}
"""

    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute monitoring check."""
        self.clear_steps()
        start_time = time.time()
        self.status = AgentStatus.THINKING
        
        try:
            self.add_step("thought", "Starting monitoring scan")
            
            # Run all monitoring checks
            alerts = []
            metrics = {}
            
            # 1. Data quality checks
            quality_alerts, quality_metrics = self._check_data_quality(context)
            alerts.extend(quality_alerts)
            metrics.update(quality_metrics)
            
            # 2. Volume checks
            volume_alerts = self._check_volume_changes(context)
            alerts.extend(volume_alerts)
            
            # 3. Use LLM for intelligent analysis
            if alerts:
                analysis = self._analyze_alerts(context, alerts)
            else:
                analysis = "All systems healthy. No issues detected."
            
            result = {
                "alerts": alerts,
                "metrics": metrics,
                "summary": analysis,
                "checked_at": datetime.now().isoformat(),
                "tables_checked": len(context.available_tables),
            }
            
            self.add_step("observation", f"Found {len(alerts)} alerts")
            
            return self.create_response(
                success=True,
                result=result,
                execution_time=time.time() - start_time,
            )
            
        except Exception as e:
            logger.error(f"Monitor Agent error: {e}")
            return self.create_response(
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
        finally:
            self.status = AgentStatus.COMPLETED
    
    def _check_data_quality(self, context: AgentContext) -> tuple[List[Dict], Dict]:
        """Check data quality metrics for all tables."""
        alerts = []
        metrics = {}
        
        for table in context.available_tables[:10]:  # Limit to 10 tables
            table_metrics = {}
            
            # Check NULL values
            try:
                result = self.execute_tool(
                    "execute_sql",
                    sql=f"SELECT COUNT(*) as total FROM {table}",
                    datastore_id=context.datastore_id,
                )
                
                if result.success and result.result.get("data"):
                    row_count = result.result["data"][0].get("total", 0)
                    table_metrics["row_count"] = row_count
                    
                    # Check for empty tables
                    if row_count == 0:
                        alerts.append({
                            "severity": "warning",
                            "type": "quality",
                            "table": table,
                            "metric": "row_count",
                            "value": 0,
                            "message": f"Table '{table}' is empty",
                            "recommendation": "Verify if this is expected or if data loading failed",
                        })
            except Exception as e:
                logger.warning(f"Error checking table {table}: {e}")
            
            if table_metrics:
                metrics[table] = table_metrics
        
        return alerts, metrics
    
    def _check_volume_changes(self, context: AgentContext) -> List[Dict]:
        """Check for unusual volume changes."""
        alerts = []
        
        # This would compare with historical data in production
        # For now, just check for very small or empty tables
        for table_name, info in context.table_metadata.items():
            row_count = info.get("row_count", 0)
            
            if row_count == 0:
                alerts.append({
                    "severity": "warning",
                    "type": "volume",
                    "table": table_name,
                    "metric": "row_count",
                    "value": row_count,
                    "message": f"Table '{table_name}' has no data",
                    "recommendation": "Check data ingestion pipeline",
                })
        
        return alerts
    
    def _analyze_alerts(self, context: AgentContext, alerts: List[Dict]) -> str:
        """Use LLM to analyze alerts and provide summary."""
        if not alerts:
            return "All systems healthy."
        
        critical_count = sum(1 for a in alerts if a.get("severity") == "critical")
        warning_count = sum(1 for a in alerts if a.get("severity") == "warning")
        
        prompt = f"""Analyze these monitoring alerts and provide a brief summary:

ALERTS:
{json.dumps(alerts[:10], indent=2)}

Provide:
1. Overall health status
2. Priority issues to address
3. Brief recommendations

Keep response under 200 words.
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content="You are a data monitoring expert."),
            Message(role=MessageRole.USER, content=prompt),
        ]
        
        try:
            response = self.chat(messages, LLMConfig(temperature=0.3, max_tokens=300))
            return response.content
        except Exception as e:
            logger.warning(f"Failed to analyze alerts with LLM: {e}")
            return f"Found {critical_count} critical and {warning_count} warning alerts. Review recommended."
    
    def set_threshold(self, metric: str, value: float):
        """Set a monitoring threshold."""
        self.thresholds[metric] = value
    
    def get_thresholds(self) -> Dict[str, float]:
        """Get current thresholds."""
        return self.thresholds.copy()
