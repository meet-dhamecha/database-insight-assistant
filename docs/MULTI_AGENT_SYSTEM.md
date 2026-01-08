# 🤖 Multi-Agent AI System Documentation

## Overview

The Database Insight Assistant now features a **fully agentic AI system** with multiple specialized agents powered by different LLM providers.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ORCHESTRATOR AGENT                                  │
│   Routes tasks → Coordinates agents → Synthesizes results                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │  SQL AGENT   │  │  ANALYST     │  │  REPORTER    │  │  MONITOR     │    │
│  │  (queries)   │  │  (insights)  │  │  (reports)   │  │  (anomalies) │    │
│  │   [GROQ]     │  │  [GEMINI]    │  │ [HUGGINGFACE]│  │ [OPENROUTER] │    │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## LLM Providers

The system supports **4 LLM providers** with automatic failover:

| Provider | API Key | Default Model | Best For |
|----------|---------|---------------|----------|
| **Gemini** | `GEMINI_API_KEY` | `gemini-2.0-flash` | Complex analysis |
| **Groq** | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Fast SQL queries |
| **HuggingFace** | `HUGGINGFACE_API_KEY` | `DeepSeek-V3` | Reports |
| **OpenRouter** | `OPENROUTER_API_KEY` | `gemini-2.0-flash-exp:free` | Monitoring |

## Specialized Agents

### 1. SQL Agent 🔍
- **Purpose**: Natural language to SQL conversion
- **Features**:
  - Query generation and optimization
  - Self-correction on errors
  - Cross-database operations
  - Query explanation

### 2. Analyst Agent 📊
- **Purpose**: Data analysis and insights
- **Features**:
  - Pattern detection
  - Trend analysis
  - Anomaly detection
  - Statistical summaries

### 3. Reporter Agent 📈
- **Purpose**: Dashboard and report generation
- **Features**:
  - AI-powered dashboard design
  - Visualization recommendations
  - Report templates
  - Export formatting

### 4. Monitor Agent 🔔
- **Purpose**: Data quality monitoring
- **Features**:
  - Quality metrics tracking
  - Threshold alerting
  - Schema drift detection
  - Health checks

## API Endpoints

### Main Query Endpoint (Orchestrated)
```
POST /api/datastores/{id}/agent/query/
{
    "question": "Show me top 10 customers by revenue",
    "session_id": "optional-uuid",
    "agent": "auto"  // auto, sql, analyst, reporter, monitor
}
```

### System Status
```
GET /api/agents/status/
```

### Session Management
```
GET /api/agents/sessions/{session_id}/
DELETE /api/agents/sessions/{session_id}/
```

### Direct Agent Access
```
POST /api/datastores/{id}/agent/dashboard/
POST /api/datastores/{id}/agent/analyze/
POST /api/datastores/{id}/agent/monitor/
```

## Configuration

Add these to your `.env` file:

```env
# LLM API Keys
GEMINI_API_KEY=your_gemini_key
GROQ_API_KEY=your_groq_key
HUGGINGFACE_API_KEY=your_hf_key
OPENROUTER_API_KEY=your_openrouter_key

# Agent Provider Assignments
AGENT_SQL_PROVIDER=groq
AGENT_ANALYST_PROVIDER=gemini
AGENT_REPORTER_PROVIDER=huggingface
AGENT_MONITOR_PROVIDER=openrouter

# Agent Settings
AGENT_MAX_RETRIES=3
AGENT_TIMEOUT_SECONDS=120
AGENT_DEFAULT_TEMPERATURE=0.7
```

## Usage Examples

### Python Usage
```python
from localdbai.ingest.services.agents import (
    get_orchestrator,
    AgentContext,
)

# Initialize orchestrator
orchestrator = get_orchestrator()

# Create context
context = AgentContext(
    query="Show me sales trends for the last quarter",
    datastore_id="your-datastore-uuid",
    available_tables=["sales", "customers", "products"],
)

# Execute with automatic routing
response = orchestrator.execute(context)

# Direct agent access
sql_response = orchestrator.query(context)
analysis = orchestrator.analyze(context)
dashboard = orchestrator.generate_dashboard(context)
monitoring = orchestrator.monitor(context)
```

### API Usage (JavaScript)
```javascript
// Orchestrated query
const response = await fetch('/api/datastores/{id}/agent/query/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
        question: 'Analyze customer churn patterns',
        session_id: sessionId,
        agent: 'auto'
    })
});

const result = await response.json();
console.log(result.success, result.result);
```

## Conversation Memory

The system maintains conversation context per session:
- Remembers previous questions
- Understands follow-up queries
- Tracks tables and entities mentioned
- Persists for 24 hours by default

Example follow-up conversation:
```
User: "Show me sales by region"
AI: [Shows sales data]
User: "Now filter for California only"  ← AI understands context!
AI: [Filters previous query for CA]
```

## Self-Correction

Agents automatically attempt to fix errors:

1. SQL Agent detects query failure
2. Analyzes error message
3. Regenerates corrected query
4. Retries up to 3 times

## Load Balancing

The system distributes load across providers:
- SQL queries → Groq (fastest)
- Analysis → Gemini (most capable)
- Reports → HuggingFace (diverse)
- Monitoring → OpenRouter (cost-effective)

## File Structure

```
localdbai/ingest/services/agents/
├── __init__.py          # Package exports
├── llm_providers.py     # Multi-LLM client system
├── base.py              # Base agent infrastructure
├── tools.py             # Tool registry
├── memory.py            # Conversation memory
├── sql_agent.py         # SQL Agent
├── analyst_agent.py     # Analyst Agent
├── reporter_agent.py    # Reporter Agent
├── monitor_agent.py     # Monitor Agent
└── orchestrator.py      # Main orchestrator
```

## Extending the System

### Creating a Custom Agent
```python
from localdbai.ingest.services.agents import BaseAgent, AgentType

class CustomAgent(BaseAgent):
    agent_type = AgentType.CUSTOM
    agent_name = "CustomAgent"
    
    def get_system_prompt(self, context):
        return "You are a custom agent..."
    
    def execute(self, context):
        # Your logic here
        return self.create_response(success=True, result=data)
```

### Registering Custom Tools
```python
from localdbai.ingest.services.agents import Tool, get_tool_registry

registry = get_tool_registry()
registry.register(Tool(
    name="my_custom_tool",
    description="Does something useful",
    function=my_function,
    category="custom",
))
```

---

**Version**: 1.0.0  
**Last Updated**: December 2024
