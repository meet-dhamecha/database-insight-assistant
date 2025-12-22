"""
LlamaIndex Integration Service for LocalDB AI

This module provides comprehensive LlamaIndex integration including:
1. Text-to-SQL Query Engine - Natural language to SQL using LlamaIndex's NLSQLTableQueryEngine
2. Vector Index for Schema - Semantic search over table/column schemas
3. SQL Agent - Autonomous agent for complex multi-step operations
4. Document + SQL Hybrid - Combine document understanding with SQL queries
5. Response Caching - Built-in caching for faster repeat queries

Usage:
    from .services.llamaindex_service import llamaindex_service
    
    # Text-to-SQL query
    result = llamaindex_service.query_database(datastore, "What are the top 5 customers?")
    
    # Semantic schema search
    tables = llamaindex_service.search_schema(datastore, "customer orders")
    
    # Agent-based complex query
    result = llamaindex_service.agent_query(datastore, "Analyze sales trends and create a summary")
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import hashlib

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# ============================================================================
# LLAMAINDEX IMPORTS - Graceful degradation if not installed
# ============================================================================
LLAMAINDEX_AVAILABLE = False
LLAMAINDEX_GEMINI_AVAILABLE = False

try:
    from llama_index.core import (
        VectorStoreIndex,
        Document,
        Settings as LlamaSettings,
        SQLDatabase,
        ServiceContext,
        StorageContext,
        load_index_from_storage,
    )
    from llama_index.core.indices.struct_store.sql_query import NLSQLTableQueryEngine
    from llama_index.core.query_engine import SQLTableRetrieverQueryEngine
    from llama_index.core.objects import SQLTableNodeMapping, ObjectIndex, SQLTableSchema
    from llama_index.core.schema import TextNode
    from llama_index.core.retrievers import SQLRetriever
    from llama_index.core.callbacks import CallbackManager
    from llama_index.core.prompts import PromptTemplate
    from llama_index.core.response_synthesizers import get_response_synthesizer
    
    LLAMAINDEX_AVAILABLE = True
    logger.info("✅ LlamaIndex core modules loaded successfully")
except ImportError as e:
    logger.warning(f"⚠️ LlamaIndex not available: {e}")

try:
    from llama_index.llms.gemini import Gemini
    LLAMAINDEX_GEMINI_AVAILABLE = True
    logger.info("✅ LlamaIndex Gemini LLM loaded successfully")
except ImportError as e:
    logger.warning(f"⚠️ LlamaIndex Gemini LLM not available: {e}")

# Groq LLM - Free alternative with high rate limits
LLAMAINDEX_GROQ_AVAILABLE = False
try:
    from llama_index.llms.groq import Groq as GroqLLM
    LLAMAINDEX_GROQ_AVAILABLE = True
    logger.info("✅ LlamaIndex Groq LLM loaded successfully")
except ImportError as e:
    logger.warning(f"⚠️ LlamaIndex Groq LLM not available: {e}")

try:
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding
    LLAMAINDEX_EMBEDDINGS_AVAILABLE = True
    logger.info("✅ LlamaIndex HuggingFace embeddings loaded successfully")
except ImportError as e:
    LLAMAINDEX_EMBEDDINGS_AVAILABLE = False
    logger.warning(f"⚠️ LlamaIndex HuggingFace embeddings not available: {e}")

try:
    from llama_index.vector_stores.qdrant import QdrantVectorStore
    from qdrant_client import QdrantClient
    LLAMAINDEX_QDRANT_AVAILABLE = True
    logger.info("✅ LlamaIndex Qdrant vector store loaded successfully")
except ImportError as e:
    LLAMAINDEX_QDRANT_AVAILABLE = False
    logger.warning(f"⚠️ LlamaIndex Qdrant vector store not available: {e}")

try:
    from sqlalchemy import create_engine, MetaData, inspect, text
    from sqlalchemy.engine import Engine
    SQLALCHEMY_AVAILABLE = True
    logger.info("✅ SQLAlchemy loaded successfully")
except ImportError as e:
    SQLALCHEMY_AVAILABLE = False
    logger.warning(f"⚠️ SQLAlchemy not available: {e}")


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class LlamaIndexQueryResult:
    """Result from a LlamaIndex query."""
    success: bool
    query_type: str  # 'text_to_sql', 'vector_search', 'agent', 'hybrid'
    answer: str
    sql_query: Optional[str] = None
    sql_result: Optional[List[Dict]] = None
    source_nodes: Optional[List[Dict]] = None
    metadata: Dict = field(default_factory=dict)
    error: Optional[str] = None
    execution_time_ms: float = 0.0
    from_cache: bool = False


@dataclass
class SchemaSearchResult:
    """Result from schema semantic search."""
    table_name: str
    column_name: Optional[str]
    description: str
    relevance_score: float
    metadata: Dict = field(default_factory=dict)


# ============================================================================
# CUSTOM PROMPTS FOR TEXT-TO-SQL
# ============================================================================

TEXT_TO_SQL_PROMPT = """Given an input question, create a syntactically correct {dialect} SQL query to run.

You have access to the following tables and their schemas:
{schema}

IMPORTANT RULES:
1. Only use tables and columns that exist in the schema above
2. Use proper SQL syntax for {dialect}
3. For SQLite: Use LIMIT for row limits, || for string concatenation
4. For MySQL: Use LIMIT, CONCAT() for strings
5. For PostgreSQL: Use LIMIT, || for strings
6. Always include meaningful column aliases for clarity
7. Use aggregate functions (COUNT, SUM, AVG) appropriately
8. Add ORDER BY for list queries to ensure consistent results

CRITICAL SQL SYNTAX - UNION AND ORDER BY:
- When using UNION or UNION ALL, ORDER BY must come AFTER ALL unions (at the very end of the query)
- WRONG: SELECT * FROM t1 ORDER BY x UNION ALL SELECT * FROM t2
- CORRECT: SELECT * FROM t1 UNION ALL SELECT * FROM t2 ORDER BY x
- For finding max AND min values, prefer using subqueries or CTEs like:
  SELECT 'Max' as type, * FROM table ORDER BY col DESC LIMIT 1
  UNION ALL
  SELECT 'Min' as type, * FROM table ORDER BY col ASC LIMIT 1
  (wrap each SELECT in parentheses if needed)

Question: {query_str}

SQL Query:"""

SQL_RESPONSE_SYNTHESIS_PROMPT = """Given the following SQL query and its results, provide a natural language answer to the user's question.

User Question: {query_str}

SQL Query:
{sql_query}

SQL Results:
{sql_result}

Provide a clear, concise answer based on the data. If the results are empty, explain that no matching data was found.
If the results contain many rows, summarize the key findings.

Answer:"""


# ============================================================================
# LLAMAINDEX SERVICE CLASS
# ============================================================================

class LlamaIndexService:
    """
    Comprehensive LlamaIndex integration service.
    
    Provides:
    - Text-to-SQL query engine
    - Vector-based schema search
    - SQL Agent for complex queries
    - Hybrid document + SQL queries
    - Response caching
    """
    
    def __init__(self):
        self._llm = None
        self._embed_model = None
        self._qdrant_client = None
        self._engines_cache: Dict[str, Any] = {}
        self._index_cache: Dict[str, Any] = {}
        
        # Initialize LlamaIndex settings if available
        if LLAMAINDEX_AVAILABLE:
            self._configure_llama_settings()
    
    def _configure_llama_settings(self):
        """Configure global LlamaIndex settings."""
        try:
            # Check for Groq API key first (free alternative with high rate limits)
            groq_api_key = getattr(settings, 'GROQ_API_KEY', None) or os.environ.get('GROQ_API_KEY')
            
            if groq_api_key and LLAMAINDEX_GROQ_AVAILABLE:
                # Use Groq as the LLM (FREE with high rate limits!)
                groq_model = getattr(settings, 'GROQ_MODEL_NAME', 'llama-3.3-70b-versatile')
                self._llm = GroqLLM(
                    api_key=groq_api_key,
                    model=groq_model,
                )
                LlamaSettings.llm = self._llm
                logger.info(f"✅ Configured Groq LLM for LlamaIndex (model: {groq_model})")
            elif LLAMAINDEX_GEMINI_AVAILABLE and settings.GEMINI_API_KEY:
                # Fallback to Gemini
                self._llm = Gemini(
                    api_key=settings.GEMINI_API_KEY,
                    model=getattr(settings, 'LLAMAINDEX_MODEL_NAME', 'models/gemini-2.0-flash'),
                )
                LlamaSettings.llm = self._llm
                logger.info("✅ Configured Gemini LLM for LlamaIndex")
            else:
                logger.warning("⚠️ No LLM configured. Set GROQ_API_KEY or GEMINI_API_KEY in .env")
            
            # Configure Embedding Model
            if LLAMAINDEX_EMBEDDINGS_AVAILABLE:
                embed_model_name = getattr(
                    settings, 
                    'LLAMAINDEX_EMBED_MODEL', 
                    'sentence-transformers/all-MiniLM-L6-v2'
                )
                self._embed_model = HuggingFaceEmbedding(model_name=embed_model_name)
                LlamaSettings.embed_model = self._embed_model
                logger.info(f"✅ Configured HuggingFace embeddings: {embed_model_name}")
            
            # Configure chunk size
            LlamaSettings.chunk_size = getattr(settings, 'LLAMAINDEX_CHUNK_SIZE', 512)
            LlamaSettings.chunk_overlap = getattr(settings, 'LLAMAINDEX_CHUNK_OVERLAP', 50)
            
        except Exception as e:
            logger.error(f"❌ Failed to configure LlamaIndex settings: {e}")
    
    @property
    def is_available(self) -> bool:
        """Check if LlamaIndex is fully available."""
        return LLAMAINDEX_AVAILABLE and SQLALCHEMY_AVAILABLE
    
    @property
    def llm(self):
        """Get the configured LLM."""
        return self._llm
    
    @property
    def embed_model(self):
        """Get the configured embedding model."""
        return self._embed_model
    
    # ========================================================================
    # DATABASE CONNECTION UTILITIES
    # ========================================================================
    
    def _get_sqlite_engine(self, db_path: Path) -> Optional[Engine]:
        """Create SQLAlchemy engine for SQLite database."""
        if not SQLALCHEMY_AVAILABLE:
            return None
        
        try:
            connection_string = f"sqlite:///{db_path}"
            engine = create_engine(connection_string)
            return engine
        except Exception as e:
            logger.error(f"Failed to create SQLite engine: {e}")
            return None
    
    def _get_online_engine(self, connection_string: str, db_type: str) -> Optional[Engine]:
        """Create SQLAlchemy engine for online databases."""
        if not SQLALCHEMY_AVAILABLE:
            return None
        
        try:
            # Parse connection string based on database type
            # The connection_string might already be in SQLAlchemy format or need conversion
            if db_type == 'mysql':
                # Convert to SQLAlchemy format if needed
                if not connection_string.startswith('mysql'):
                    # Parse custom format and convert
                    # Expected format: mysql://user:pass@host:port/database
                    pass
            elif db_type == 'postgres':
                if not connection_string.startswith('postgresql'):
                    connection_string = connection_string.replace('postgres://', 'postgresql://')
            
            engine = create_engine(connection_string)
            return engine
        except Exception as e:
            logger.error(f"Failed to create online database engine: {e}")
            return None
    
    def _get_sql_database(self, datastore) -> Optional['SQLDatabase']:
        """Get LlamaIndex SQLDatabase for a datastore."""
        if not LLAMAINDEX_AVAILABLE or not SQLALCHEMY_AVAILABLE:
            return None
        
        try:
            cache_key = f"sql_db_{datastore.id}"
            if cache_key in self._engines_cache:
                return self._engines_cache[cache_key]
            
            if datastore.is_online_database:
                engine = self._get_online_engine(
                    datastore.connection_string,
                    datastore.db_type
                )
            else:
                if not datastore.db_file:
                    return None
                db_path = Path(datastore.db_file.path)
                engine = self._get_sqlite_engine(db_path)
            
            if engine is None:
                return None
            
            # Create SQLDatabase with table info
            tables = [t.table_name for t in datastore.tables.all()]
            sql_database = SQLDatabase(engine, include_tables=tables if tables else None)
            
            # Cache for reuse
            self._engines_cache[cache_key] = sql_database
            return sql_database
            
        except Exception as e:
            logger.error(f"Failed to create SQLDatabase: {e}")
            return None
    
    # ========================================================================
    # 1. TEXT-TO-SQL QUERY ENGINE
    # ========================================================================
    
    def create_text_to_sql_engine(self, datastore) -> Optional[NLSQLTableQueryEngine]:
        """
        Create a Text-to-SQL query engine for natural language database queries.
        
        This uses LlamaIndex's NLSQLTableQueryEngine which:
        - Automatically discovers table schemas
        - Generates SQL from natural language
        - Executes and returns results with explanations
        """
        if not self.is_available:
            logger.warning("LlamaIndex not available for Text-to-SQL")
            return None
        
        try:
            cache_key = f"text2sql_{datastore.id}"
            if cache_key in self._engines_cache:
                return self._engines_cache[cache_key]
            
            sql_database = self._get_sql_database(datastore)
            if sql_database is None:
                return None
            
            # Determine SQL dialect
            dialect = "SQLite"
            if datastore.is_online_database:
                dialect_map = {
                    'mysql': 'MySQL',
                    'postgres': 'PostgreSQL',
                    'mssql': 'SQL Server',
                }
                dialect = dialect_map.get(datastore.db_type, 'SQL')
            
            # Create custom prompt
            text_to_sql_prompt = PromptTemplate(
                TEXT_TO_SQL_PROMPT.format(
                    dialect=dialect,
                    schema="{schema}",
                    query_str="{query_str}"
                )
            )
            
            # Create the query engine
            query_engine = NLSQLTableQueryEngine(
                sql_database=sql_database,
                tables=None,  # Use all tables
                synthesize_response=True,
                text_to_sql_prompt=text_to_sql_prompt,
            )
            
            # Cache the engine
            self._engines_cache[cache_key] = query_engine
            logger.info(f"✅ Created Text-to-SQL engine for datastore {datastore.id}")
            return query_engine
            
        except Exception as e:
            logger.error(f"Failed to create Text-to-SQL engine: {e}")
            return None
    
    def query_text_to_sql(
        self, 
        datastore, 
        question: str,
        use_cache: bool = True
    ) -> LlamaIndexQueryResult:
        """
        Execute a natural language query using Text-to-SQL.
        
        Args:
            datastore: DataStore model instance
            question: Natural language question
            use_cache: Whether to use cached results
            
        Returns:
            LlamaIndexQueryResult with answer and SQL details
        """
        import time
        start_time = time.time()
        
        # Check cache
        if use_cache:
            cache_key = self._get_cache_key("text2sql", str(datastore.id), question)
            cached = cache.get(cache_key)
            if cached:
                cached['from_cache'] = True
                cached['execution_time_ms'] = round((time.time() - start_time) * 1000, 2)
                return LlamaIndexQueryResult(**cached)
        
        try:
            engine = self.create_text_to_sql_engine(datastore)
            if engine is None:
                return LlamaIndexQueryResult(
                    success=False,
                    query_type='text_to_sql',
                    answer='',
                    error="Text-to-SQL engine not available. Make sure LlamaIndex is installed."
                )
            
            # Execute query
            response = engine.query(question)
            
            # Extract SQL and results
            sql_query = getattr(response, 'metadata', {}).get('sql_query', '')
            
            # Build result
            result = LlamaIndexQueryResult(
                success=True,
                query_type='text_to_sql',
                answer=str(response),
                sql_query=sql_query,
                metadata={
                    'response_metadata': getattr(response, 'metadata', {}),
                    'datastore_id': str(datastore.id),
                    'question': question,
                },
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
            
            # Cache result
            if use_cache:
                cache.set(cache_key, result.__dict__, timeout=600)
            
            return result
            
        except Exception as e:
            logger.exception("Text-to-SQL query failed")
            return LlamaIndexQueryResult(
                success=False,
                query_type='text_to_sql',
                answer='',
                error=str(e),
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
    
    # ========================================================================
    # 2. VECTOR INDEX FOR SCHEMA SEARCH
    # ========================================================================
    
    def create_schema_index(self, datastore) -> Optional[VectorStoreIndex]:
        """
        Create a vector index over database schema for semantic search.
        
        This indexes:
        - Table names and descriptions
        - Column names, types, and sample values
        - Relationships between tables
        """
        if not LLAMAINDEX_AVAILABLE:
            logger.warning("LlamaIndex not available for schema indexing")
            return None
        
        try:
            cache_key = f"schema_index_{datastore.id}"
            if cache_key in self._index_cache:
                return self._index_cache[cache_key]
            
            # Build documents from schema
            documents = []
            
            for table_profile in datastore.tables.all():
                # Create document for each table
                columns_info = []
                if table_profile.column_details:
                    for col in table_profile.column_details:
                        col_name = col.get('name', 'unknown')
                        col_type = col.get('type', 'unknown')
                        columns_info.append(f"  - {col_name}: {col_type}")
                
                table_doc = f"""Table: {table_profile.table_name}
Rows: {table_profile.row_count or 0}
Columns:
{chr(10).join(columns_info) if columns_info else '  No column information available'}
"""
                
                doc = Document(
                    text=table_doc,
                    metadata={
                        'table_name': table_profile.table_name,
                        'row_count': table_profile.row_count or 0,
                        'column_count': len(table_profile.column_details or []),
                        'datastore_id': str(datastore.id),
                    }
                )
                documents.append(doc)
                
                # Also create documents for each column for fine-grained search
                if table_profile.column_details:
                    for col in table_profile.column_details:
                        col_doc = Document(
                            text=f"Column '{col.get('name')}' of type '{col.get('type')}' in table '{table_profile.table_name}'",
                            metadata={
                                'table_name': table_profile.table_name,
                                'column_name': col.get('name'),
                                'column_type': col.get('type'),
                                'datastore_id': str(datastore.id),
                            }
                        )
                        documents.append(col_doc)
            
            if not documents:
                logger.warning(f"No schema documents to index for datastore {datastore.id}")
                return None
            
            # Create vector index
            index = VectorStoreIndex.from_documents(documents)
            
            # Cache the index
            self._index_cache[cache_key] = index
            logger.info(f"✅ Created schema index with {len(documents)} documents for datastore {datastore.id}")
            return index
            
        except Exception as e:
            logger.error(f"Failed to create schema index: {e}")
            return None
    
    def search_schema(
        self, 
        datastore, 
        query: str, 
        top_k: int = 5
    ) -> List[SchemaSearchResult]:
        """
        Semantic search over database schema.
        
        Args:
            datastore: DataStore model instance
            query: Search query (e.g., "customer orders", "product prices")
            top_k: Number of results to return
            
        Returns:
            List of SchemaSearchResult with relevant tables/columns
        """
        try:
            index = self.create_schema_index(datastore)
            if index is None:
                return []
            
            # Create retriever
            retriever = index.as_retriever(similarity_top_k=top_k)
            nodes = retriever.retrieve(query)
            
            results = []
            for node in nodes:
                result = SchemaSearchResult(
                    table_name=node.metadata.get('table_name', 'unknown'),
                    column_name=node.metadata.get('column_name'),
                    description=node.text,
                    relevance_score=node.score if hasattr(node, 'score') else 0.0,
                    metadata=node.metadata
                )
                results.append(result)
            
            return results
            
        except Exception as e:
            logger.error(f"Schema search failed: {e}")
            return []
    
    # ========================================================================
    # 3. SQL AGENT FOR COMPLEX QUERIES
    # ========================================================================
    
    def create_sql_agent(self, datastore) -> Optional[Any]:
        """
        Create an SQL agent for complex multi-step queries.
        
        The agent can:
        - Break down complex questions into sub-queries
        - Chain multiple SQL operations
        - Reason about query results
        - Self-correct on errors
        """
        if not self.is_available:
            logger.warning("LlamaIndex not available for SQL Agent")
            return None
        
        try:
            # For now, we use a table-based query approach
            # Full agent requires additional setup
            sql_database = self._get_sql_database(datastore)
            if sql_database is None:
                return None
            
            # Get table schemas
            tables = list(datastore.tables.all())
            if not tables:
                return None
            
            # Create table node mapping for intelligent table selection
            table_node_mapping = SQLTableNodeMapping(sql_database)
            table_schema_objs = []
            
            for table in tables:
                context_str = f"Table with {table.row_count or 0} rows. "
                if table.column_details:
                    col_names = [c.get('name', '') for c in table.column_details]
                    context_str += f"Columns: {', '.join(col_names)}"
                
                table_schema_objs.append(
                    SQLTableSchema(
                        table_name=table.table_name,
                        context_str=context_str
                    )
                )
            
            # Create object index for table selection
            obj_index = ObjectIndex.from_objects(
                table_schema_objs,
                table_node_mapping,
                VectorStoreIndex,
            )
            
            # Create query engine with table retrieval
            query_engine = SQLTableRetrieverQueryEngine(
                sql_database=sql_database,
                table_retriever=obj_index.as_retriever(similarity_top_k=3),
                synthesize_response=True,
            )
            
            logger.info(f"✅ Created SQL Agent for datastore {datastore.id}")
            return query_engine
            
        except Exception as e:
            logger.error(f"Failed to create SQL Agent: {e}")
            return None
    
    def agent_query(
        self, 
        datastore, 
        question: str,
        max_iterations: int = 5
    ) -> LlamaIndexQueryResult:
        """
        Execute a complex query using the SQL Agent.
        
        The agent will reason through the question and may execute multiple
        SQL queries to build a comprehensive answer.
        """
        import time
        start_time = time.time()
        
        try:
            agent = self.create_sql_agent(datastore)
            if agent is None:
                return LlamaIndexQueryResult(
                    success=False,
                    query_type='agent',
                    answer='',
                    error="SQL Agent not available"
                )
            
            # Execute query with agent
            response = agent.query(question)
            
            return LlamaIndexQueryResult(
                success=True,
                query_type='agent',
                answer=str(response),
                sql_query=getattr(response, 'metadata', {}).get('sql_query', ''),
                metadata={
                    'response_metadata': getattr(response, 'metadata', {}),
                    'datastore_id': str(datastore.id),
                },
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
            
        except Exception as e:
            logger.exception("Agent query failed")
            return LlamaIndexQueryResult(
                success=False,
                query_type='agent',
                answer='',
                error=str(e),
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
    
    # ========================================================================
    # 4. HYBRID DOCUMENT + SQL QUERIES
    # ========================================================================
    
    def create_hybrid_engine(self, datastore) -> Optional[Any]:
        """
        Create a hybrid query engine that combines:
        - Vector search over schema documentation
        - SQL query execution
        - Natural language synthesis
        
        This is useful when you have additional documentation about your database
        that can help answer questions.
        """
        if not self.is_available:
            return None
        
        try:
            # Get SQL database
            sql_database = self._get_sql_database(datastore)
            if sql_database is None:
                return None
            
            # Get schema index
            schema_index = self.create_schema_index(datastore)
            
            # Create a combined query engine
            # For hybrid, we first search schema to understand context,
            # then use that to guide SQL generation
            
            sql_engine = self.create_text_to_sql_engine(datastore)
            
            # Return composite engine
            return {
                'sql_engine': sql_engine,
                'schema_index': schema_index,
                'sql_database': sql_database,
            }
            
        except Exception as e:
            logger.error(f"Failed to create hybrid engine: {e}")
            return None
    
    def hybrid_query(
        self, 
        datastore, 
        question: str
    ) -> LlamaIndexQueryResult:
        """
        Execute a hybrid query that uses both schema understanding and SQL.
        
        Process:
        1. Search schema index for relevant tables/columns
        2. Use context to guide SQL generation
        3. Execute SQL and synthesize response
        """
        import time
        start_time = time.time()
        
        try:
            # Step 1: Search schema for context
            schema_results = self.search_schema(datastore, question, top_k=3)
            relevant_tables = list(set(r.table_name for r in schema_results))
            
            # Step 2: Build context-aware query
            context = "Based on schema analysis, relevant tables are: " + ", ".join(relevant_tables)
            enhanced_question = f"{context}\n\nUser question: {question}"
            
            # Step 3: Use Text-to-SQL with enhanced context
            engine = self.create_text_to_sql_engine(datastore)
            if engine is None:
                return LlamaIndexQueryResult(
                    success=False,
                    query_type='hybrid',
                    answer='',
                    error="Hybrid engine not available"
                )
            
            response = engine.query(enhanced_question)
            
            return LlamaIndexQueryResult(
                success=True,
                query_type='hybrid',
                answer=str(response),
                sql_query=getattr(response, 'metadata', {}).get('sql_query', ''),
                source_nodes=[
                    {
                        'table': r.table_name,
                        'column': r.column_name,
                        'score': r.relevance_score
                    }
                    for r in schema_results
                ],
                metadata={
                    'relevant_tables': relevant_tables,
                    'schema_context': [r.description for r in schema_results],
                },
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
            
        except Exception as e:
            logger.exception("Hybrid query failed")
            return LlamaIndexQueryResult(
                success=False,
                query_type='hybrid',
                answer='',
                error=str(e),
                execution_time_ms=round((time.time() - start_time) * 1000, 2)
            )
    
    # ========================================================================
    # 5. UNIFIED QUERY INTERFACE
    # ========================================================================
    
    def query(
        self,
        datastore,
        question: str,
        query_type: str = 'auto',
        use_cache: bool = True,
        **kwargs
    ) -> LlamaIndexQueryResult:
        """
        Unified query interface that automatically selects the best approach.
        
        Args:
            datastore: DataStore model instance
            question: Natural language question
            query_type: 'auto', 'text_to_sql', 'agent', 'hybrid', 'schema_search'
            use_cache: Whether to use cached results
            **kwargs: Additional arguments for specific query types
            
        Returns:
            LlamaIndexQueryResult
        """
        if not self.is_available:
            return LlamaIndexQueryResult(
                success=False,
                query_type=query_type,
                answer='',
                error="LlamaIndex is not available. Please install required packages."
            )
        
        # Auto-select query type based on question complexity
        if query_type == 'auto':
            # Simple heuristics for query type selection
            question_lower = question.lower()
            
            if any(word in question_lower for word in ['analyze', 'trend', 'compare', 'complex', 'multiple']):
                query_type = 'hybrid'
            elif any(word in question_lower for word in ['which table', 'what columns', 'schema', 'structure']):
                query_type = 'schema_search'
            else:
                query_type = 'text_to_sql'
        
        # Execute appropriate query type
        if query_type == 'text_to_sql':
            return self.query_text_to_sql(datastore, question, use_cache=use_cache)
        elif query_type == 'agent':
            return self.agent_query(datastore, question)
        elif query_type == 'hybrid':
            return self.hybrid_query(datastore, question)
        elif query_type == 'schema_search':
            results = self.search_schema(datastore, question, top_k=kwargs.get('top_k', 5))
            return LlamaIndexQueryResult(
                success=True,
                query_type='schema_search',
                answer=f"Found {len(results)} relevant schema elements",
                source_nodes=[
                    {
                        'table': r.table_name,
                        'column': r.column_name,
                        'description': r.description,
                        'score': r.relevance_score
                    }
                    for r in results
                ]
            )
        else:
            return LlamaIndexQueryResult(
                success=False,
                query_type=query_type,
                answer='',
                error=f"Unknown query type: {query_type}"
            )
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def _get_cache_key(self, prefix: str, datastore_id: str, question: str) -> str:
        """Generate a cache key for query results."""
        question_hash = hashlib.md5(question.encode()).hexdigest()[:12]
        return f"llamaindex:{prefix}:{datastore_id}:{question_hash}"
    
    def clear_cache(self, datastore_id: str = None):
        """Clear cached engines and indexes for a datastore."""
        if datastore_id:
            # Clear specific datastore caches
            keys_to_remove = [k for k in self._engines_cache if datastore_id in k]
            for key in keys_to_remove:
                del self._engines_cache[key]
            
            keys_to_remove = [k for k in self._index_cache if datastore_id in k]
            for key in keys_to_remove:
                del self._index_cache[key]
                
            logger.info(f"Cleared LlamaIndex cache for datastore {datastore_id}")
        else:
            # Clear all caches
            self._engines_cache.clear()
            self._index_cache.clear()
            logger.info("Cleared all LlamaIndex caches")
    
    def get_status(self) -> Dict[str, Any]:
        """Get the current status of the LlamaIndex service."""
        return {
            'llamaindex_available': LLAMAINDEX_AVAILABLE,
            'gemini_available': LLAMAINDEX_GEMINI_AVAILABLE,
            'embeddings_available': LLAMAINDEX_EMBEDDINGS_AVAILABLE,
            'qdrant_available': LLAMAINDEX_QDRANT_AVAILABLE,
            'sqlalchemy_available': SQLALCHEMY_AVAILABLE,
            'llm_configured': self._llm is not None,
            'embed_model_configured': self._embed_model is not None,
            'cached_engines': len(self._engines_cache),
            'cached_indexes': len(self._index_cache),
        }


# ============================================================================
# SINGLETON INSTANCE
# ============================================================================

# Create singleton instance
llamaindex_service = LlamaIndexService()


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def query_with_llamaindex(
    datastore,
    question: str,
    query_type: str = 'auto',
    **kwargs
) -> LlamaIndexQueryResult:
    """
    Convenience function to query a datastore using LlamaIndex.
    
    Example:
        from .services.llamaindex_service import query_with_llamaindex
        
        result = query_with_llamaindex(datastore, "What are the top 10 customers?")
        if result.success:
            print(result.answer)
            print(f"SQL: {result.sql_query}")
    """
    return llamaindex_service.query(datastore, question, query_type=query_type, **kwargs)


def search_database_schema(datastore, query: str, top_k: int = 5) -> List[SchemaSearchResult]:
    """
    Convenience function for semantic schema search.
    
    Example:
        from .services.llamaindex_service import search_database_schema
        
        results = search_database_schema(datastore, "customer orders")
        for r in results:
            print(f"Table: {r.table_name}, Score: {r.relevance_score}")
    """
    return llamaindex_service.search_schema(datastore, query, top_k=top_k)


def get_llamaindex_status() -> Dict[str, Any]:
    """Get the status of the LlamaIndex integration."""
    return llamaindex_service.get_status()
