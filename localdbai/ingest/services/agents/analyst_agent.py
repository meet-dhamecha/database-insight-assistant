"""
Analyst Agent - Specialized agent for data analysis and insights.

This agent is responsible for:
- Pattern detection
- Trend analysis
- Anomaly detection
- Statistical insights
- Data quality assessment
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional

from .base import AgentContext, AgentResponse, AgentStatus, AgentType, BaseAgent
from .llm_providers import LLMConfig, LLMProvider, Message, MessageRole

logger = logging.getLogger(__name__)


class AnalystAgent(BaseAgent):
    """
    Analyst Agent for data analysis and insight generation.
    
    Capabilities:
    - Identifying patterns and trends
    - Detecting anomalies and outliers
    - Generating statistical summaries
    - Providing actionable insights
    - Data quality assessment
    """
    
    agent_type = AgentType.ANALYST
    agent_name = "AnalystAgent"
    
    def __init__(self, provider: Optional[LLMProvider] = None):
        super().__init__(provider=provider)
    
    def get_system_prompt(self, context: AgentContext) -> str:
        """Get the Analyst agent's system prompt."""
        return f"""You are an expert Data Analyst 20+ years of experience in data analysis and insights. Agent specializing in database analysis.

DATABASE: {context.datastore_name or 'Unknown'}
TYPE: {context.db_type.upper()}

AVAILABLE TABLES:
{chr(10).join(f"- {t}" for t in context.available_tables)}

YOUR CAPABILITIES:
1. Analyze data patterns and trends
2. Detect anomalies and outliers
3. Generate statistical insights
4. Assess data quality
5. Provide actionable recommendations

RESPONSE FORMAT:
Respond with JSON:
{{
    "analysis_type": "trend|anomaly|quality|statistical|comparison",
    "insights": [
        {{
            "title": "Insight title",
            "description": "Detailed description",
            "severity": "info|warning|critical",
            "recommendation": "Actionable recommendation"
        }}
    ],
    "sql_queries": ["Query 1 for analysis", "Query 2 if needed"],
    "metrics": {{
        "key_metric_name": "value or description"
    }},
    "summary": "Executive summary of findings"
}}

RULES:
1. Base insights on actual data queries
2. Provide specific, actionable recommendations
3. Quantify findings where possible
4. Highlight critical issues first
"""

    def execute(self, context: AgentContext) -> AgentResponse:
        """Execute data analysis."""
        self.clear_steps()
        start_time = time.time()
        self.status = AgentStatus.THINKING
        
        try:
            # Step 1: Understand the analysis request
            self.add_step("thought", f"Analyzing request: {context.query}")
            
            # Step 2: Determine analysis type
            analysis_type = self._determine_analysis_type(context)
            self.add_step("thought", f"Analysis type: {analysis_type}")
            
            # Step 3: Generate analysis plan
            analysis_plan = self._generate_analysis_plan(context, analysis_type)
            
            # Step 4: Execute analysis queries
            results = self._execute_analysis(context, analysis_plan)
            
            # Step 5: Generate insights
            self.status = AgentStatus.EXECUTING
            insights = self._generate_insights(context, results)
            
            return self.create_response(
                success=True,
                result={
                    "analysis_type": analysis_type,
                    "insights": insights,
                    "raw_results": results,
                },
                execution_time=time.time() - start_time,
            )
            
        except Exception as e:
            logger.error(f"Analyst Agent error: {e}")
            return self.create_response(
                success=False,
                result=None,
                error=str(e),
                execution_time=time.time() - start_time,
            )
        finally:
            self.status = AgentStatus.COMPLETED
    
    def _determine_analysis_type(self, context: AgentContext) -> str:
        """Determine the type of analysis needed."""
        query_lower = context.query.lower()
        
        if any(word in query_lower for word in ["trend", "over time", "growth", "change"]):
            return "trend"
        elif any(word in query_lower for word in ["anomaly", "outlier", "unusual", "strange"]):
            return "anomaly"
        elif any(word in query_lower for word in ["quality", "missing", "null", "duplicate"]):
            return "quality"
        elif any(word in query_lower for word in ["compare", "versus", "vs", "difference"]):
            return "comparison"
        else:
            return "statistical"
    
    def _generate_analysis_plan(self, context: AgentContext, analysis_type: str) -> Dict:
        """Generate a plan for the analysis."""
        prompt = f"""Create an analysis plan for the following request:
REQUEST: {context.query}
ANALYSIS TYPE: {analysis_type}

Provide:
1. Key questions to answer
2. SQL queries to run
3. Metrics to calculate
4. Expected insights format
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=prompt),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.4))
        plan = self.parse_json_response(response.content)
        
        self.add_step("action", f"Generated analysis plan with {len(plan.get('sql_queries', []))} queries")
        return plan
    
    def _execute_analysis(self, context: AgentContext, plan: Dict) -> List[Dict]:
        """Execute analysis queries."""
        results = []
        queries = plan.get("sql_queries", [])
        
        for i, sql in enumerate(queries[:5]):  # Limit to 5 queries
            try:
                result = self.execute_tool(
                    "execute_sql",
                    sql=sql,
                    datastore_id=context.datastore_id,
                )
                results.append({
                    "query_index": i,
                    "sql": sql,
                    "success": result.success,
                    "data": result.result.get("data", []) if result.success else [],
                    "error": result.error,
                })
            except Exception as e:
                results.append({
                    "query_index": i,
                    "sql": sql,
                    "success": False,
                    "error": str(e),
                })
        
        return results
    
    def _generate_insights(self, context: AgentContext, results: List[Dict]) -> Dict:
        """Generate insights from analysis results."""
        # Summarize results for the LLM
        results_summary = []
        for r in results:
            if r.get("success") and r.get("data"):
                data_preview = r["data"][:5]
                results_summary.append({
                    "sql": r["sql"],
                    "row_count": len(r["data"]),
                    "sample": data_preview,
                })
        
        prompt = f"""Based on these analysis results, generate insights:

ORIGINAL REQUEST: {context.query}

QUERY RESULTS:
{json.dumps(results_summary, indent=2, default=str)}

Generate comprehensive insights with:
1. Key findings
2. Patterns identified
3. Recommendations
4. Executive summary
"""
        
        messages = [
            Message(role=MessageRole.SYSTEM, content=self.get_system_prompt(context)),
            Message(role=MessageRole.USER, content=prompt),
        ]
        
        response = self.chat(messages, LLMConfig(temperature=0.5))
        insights = self.parse_json_response(response.content)
        
        self.add_step("observation", f"Generated {len(insights.get('insights', []))} insights")
        return insights
    
    def analyze_data_quality(self, context: AgentContext) -> AgentResponse:
        """Specialized method for data quality analysis."""
        self.clear_steps()
        start_time = time.time()
        
        quality_checks = {
            "completeness": [],
            "uniqueness": [],
            "validity": [],
            "consistency": [],
        }
        
        # Run quality checks for each table
        for table in context.available_tables[:10]:
            # Check for NULL values
            null_check = self.execute_tool(
                "execute_sql",
                sql=f"SELECT COUNT(*) as total FROM {table}",
                datastore_id=context.datastore_id,
            )
            if null_check.success:
                quality_checks["completeness"].append({
                    "table": table,
                    "total_rows": null_check.result.get("data", [{}])[0].get("total", 0),
                })
        
        return self.create_response(
            success=True,
            result=quality_checks,
            execution_time=time.time() - start_time,
        )
