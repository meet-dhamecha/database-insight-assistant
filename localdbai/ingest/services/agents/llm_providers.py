"""
Multi-LLM Provider System.

Supports multiple LLM backends with automatic failover:
- Gemini (Google)
- Groq (OpenAI-compatible, FREE)
- HuggingFace (Inference API)
- OpenRouter (Multi-model gateway)

Each provider is abstracted behind a common interface allowing
agents to use any LLM seamlessly.
"""

from __future__ import annotations

import json
import logging
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, Generator, List, Optional, Union

from django.conf import settings

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS AND DATA CLASSES
# =============================================================================

class LLMProvider(Enum):
    """Supported LLM providers."""
    GEMINI = "gemini"
    GROQ = "groq"
    HUGGINGFACE = "huggingface"
    OPENROUTER = "openrouter"


class MessageRole(Enum):
    """Standard message roles."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass
class Message:
    """A single message in a conversation."""
    role: MessageRole
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict]] = None
    tool_call_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API calls."""
        result = {
            "role": self.role.value,
            "content": self.content,
        }
        if self.name:
            result["name"] = self.name
        if self.tool_calls:
            result["tool_calls"] = self.tool_calls
        if self.tool_call_id:
            result["tool_call_id"] = self.tool_call_id
        return result


@dataclass
class LLMResponse:
    """Unified response from any LLM provider."""
    content: str
    raw_response: Any = None
    model: str = ""
    provider: str = ""
    usage: Dict[str, int] = field(default_factory=dict)
    finish_reason: str = ""
    tool_calls: Optional[List[Dict]] = None
    
    def to_json(self) -> Dict[str, Any]:
        """Parse content as JSON if possible."""
        try:
            # Try to extract JSON from markdown code blocks
            text = self.content
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                text = text.split("```")[1].split("```")[0].strip()
            return json.loads(text)
        except (json.JSONDecodeError, IndexError):
            return {"raw": self.content}


@dataclass
class LLMConfig:
    """Configuration for LLM calls."""
    model: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 4096
    top_p: float = 1.0
    stream: bool = False
    tools: Optional[List[Dict]] = None
    tool_choice: Optional[str] = None  # "auto", "none", or specific tool
    response_format: Optional[Dict] = None  # {"type": "json_object"}


# =============================================================================
# BASE LLM CLIENT
# =============================================================================

class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""
    
    provider: LLMProvider
    
    @abstractmethod
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> LLMResponse:
        """Send a chat completion request."""
        pass
    
    @abstractmethod
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> Generator[str, None, None]:
        """Stream a chat completion response."""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if the provider is available (has API key, etc.)."""
        pass
    
    def _prepare_messages(self, messages: List[Message]) -> List[Dict]:
        """Convert Message objects to dictionaries."""
        return [msg.to_dict() for msg in messages]


# =============================================================================
# GEMINI CLIENT
# =============================================================================

class GeminiLLMClient(BaseLLMClient):
    """Google Gemini LLM client."""
    
    provider = LLMProvider.GEMINI
    
    def __init__(self):
        self._model = None
        self._initialized = False
        
    def _initialize(self):
        """Lazy initialization of Gemini client."""
        if self._initialized:
            return
            
        try:
            import google.generativeai as genai
            
            api_key = getattr(settings, 'GEMINI_API_KEY', None) or os.getenv('GEMINI_API_KEY')
            if not api_key:
                raise ValueError("GEMINI_API_KEY not configured")
                
            genai.configure(api_key=api_key)
            model_name = getattr(settings, 'GEMINI_MODEL_NAME', 'models/gemini-2.0-flash')
            self._model = genai.GenerativeModel(model_name)
            self._model_name = model_name
            self._initialized = True
            logger.info(f"Gemini client initialized with model: {model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Gemini client: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if Gemini is available."""
        api_key = getattr(settings, 'GEMINI_API_KEY', None) or os.getenv('GEMINI_API_KEY')
        return bool(api_key)
    
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> LLMResponse:
        """Send a chat completion to Gemini."""
        self._initialize()
        config = config or LLMConfig()
        
        # Convert messages to Gemini format
        # Gemini uses a different format - combine into a single prompt
        prompt_parts = []
        for msg in messages:
            prefix = ""
            if msg.role == MessageRole.SYSTEM:
                prefix = "[SYSTEM]: "
            elif msg.role == MessageRole.USER:
                prefix = "[USER]: "
            elif msg.role == MessageRole.ASSISTANT:
                prefix = "[ASSISTANT]: "
            prompt_parts.append(f"{prefix}{msg.content}")
        
        full_prompt = "\n\n".join(prompt_parts)
        
        try:
            generation_config = {
                "temperature": config.temperature,
                "max_output_tokens": config.max_tokens,
                "top_p": config.top_p,
            }
            
            response = self._model.generate_content(
                full_prompt,
                generation_config=generation_config,
            )
            
            return LLMResponse(
                content=response.text or "",
                raw_response=response,
                model=self._model_name,
                provider=self.provider.value,
                finish_reason="stop",
            )
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise
    
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> Generator[str, None, None]:
        """Stream response from Gemini."""
        self._initialize()
        config = config or LLMConfig()
        
        prompt_parts = []
        for msg in messages:
            prefix = ""
            if msg.role == MessageRole.SYSTEM:
                prefix = "[SYSTEM]: "
            elif msg.role == MessageRole.USER:
                prefix = "[USER]: "
            elif msg.role == MessageRole.ASSISTANT:
                prefix = "[ASSISTANT]: "
            prompt_parts.append(f"{prefix}{msg.content}")
        
        full_prompt = "\n\n".join(prompt_parts)
        
        try:
            response = self._model.generate_content(
                full_prompt,
                stream=True,
                generation_config={
                    "temperature": config.temperature,
                    "max_output_tokens": config.max_tokens,
                },
            )
            
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            logger.error(f"Gemini streaming error: {e}")
            raise


# =============================================================================
# GROQ CLIENT (OpenAI-compatible)
# =============================================================================

class GroqLLMClient(BaseLLMClient):
    """Groq LLM client using OpenAI-compatible API."""
    
    provider = LLMProvider.GROQ
    BASE_URL = "https://api.groq.com/openai/v1"
    
    def __init__(self):
        self._client = None
        self._initialized = False
        
    def _initialize(self):
        """Lazy initialization of Groq client."""
        if self._initialized:
            return
            
        try:
            from openai import OpenAI
            
            api_key = getattr(settings, 'GROQ_API_KEY', None) or os.getenv('GROQ_API_KEY')
            if not api_key:
                raise ValueError("GROQ_API_KEY not configured")
            
            self._client = OpenAI(
                api_key=api_key,
                base_url=self.BASE_URL,
            )
            self._model_name = getattr(settings, 'GROQ_MODEL_NAME', None) or os.getenv('GROQ_MODEL_NAME', 'openai/gpt-oss-120b')
            self._initialized = True
            logger.info(f"Groq client initialized with model: {self._model_name}")
        except ImportError:
            raise ImportError("openai package required for Groq. Install with: pip install openai")
        except Exception as e:
            logger.error(f"Failed to initialize Groq client: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if Groq is available."""
        api_key = getattr(settings, 'GROQ_API_KEY', None) or os.getenv('GROQ_API_KEY')
        return bool(api_key)
    
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> LLMResponse:
        """Send a chat completion to Groq."""
        self._initialize()
        config = config or LLMConfig()
        
        model = config.model or self._model_name
        
        try:
            kwargs = {
                "model": model,
                "messages": self._prepare_messages(messages),
                "temperature": config.temperature,
                "max_tokens": config.max_tokens,
                "top_p": config.top_p,
            }
            
            if config.tools:
                kwargs["tools"] = config.tools
                kwargs["tool_choice"] = config.tool_choice or "auto"
            
            if config.response_format:
                kwargs["response_format"] = config.response_format
            
            response = self._client.chat.completions.create(**kwargs)
            
            choice = response.choices[0]
            tool_calls = None
            if hasattr(choice.message, 'tool_calls') and choice.message.tool_calls:
                tool_calls = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        }
                    }
                    for tc in choice.message.tool_calls
                ]
            
            return LLMResponse(
                content=choice.message.content or "",
                raw_response=response,
                model=model,
                provider=self.provider.value,
                usage={
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                    "total_tokens": response.usage.total_tokens if response.usage else 0,
                },
                finish_reason=choice.finish_reason or "",
                tool_calls=tool_calls,
            )
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise
    
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> Generator[str, None, None]:
        """Stream response from Groq."""
        self._initialize()
        config = config or LLMConfig()
        
        model = config.model or self._model_name
        
        try:
            stream = self._client.chat.completions.create(
                model=model,
                messages=self._prepare_messages(messages),
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                stream=True,
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"Groq streaming error: {e}")
            raise


# =============================================================================
# HUGGINGFACE CLIENT
# =============================================================================

class HuggingFaceLLMClient(BaseLLMClient):
    """HuggingFace Inference API client."""
    
    provider = LLMProvider.HUGGINGFACE
    DEFAULT_MODEL = "deepseek-ai/DeepSeek-V3.2"
    
    def __init__(self):
        self._client = None
        self._initialized = False
        
    def _initialize(self):
        """Lazy initialization of HuggingFace client."""
        if self._initialized:
            return
            
        try:
            from huggingface_hub import InferenceClient
            
            api_key = os.getenv('HUGGINGFACE_API_KEY')
            if not api_key:
                raise ValueError("HUGGINGFACE_API_KEY not configured")
            
            model = os.getenv('HUGGINGFACE_MODEL_NAME', self.DEFAULT_MODEL)
            self._client = InferenceClient(
                model=model,
                token=api_key,
            )
            self._model_name = model
            self._initialized = True
            logger.info(f"HuggingFace client initialized with model: {model}")
        except ImportError:
            raise ImportError("huggingface_hub package required. Install with: pip install huggingface_hub")
        except Exception as e:
            logger.error(f"Failed to initialize HuggingFace client: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if HuggingFace is available."""
        api_key = os.getenv('HUGGINGFACE_API_KEY')
        return bool(api_key)
    
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> LLMResponse:
        """Send a chat completion to HuggingFace."""
        self._initialize()
        config = config or LLMConfig()
        
        try:
            response = self._client.chat_completion(
                messages=self._prepare_messages(messages),
                max_tokens=config.max_tokens,
                temperature=config.temperature,
            )
            
            return LLMResponse(
                content=response.choices[0].message.content or "",
                raw_response=response,
                model=self._model_name,
                provider=self.provider.value,
                usage={
                    "prompt_tokens": getattr(response.usage, 'prompt_tokens', 0) if response.usage else 0,
                    "completion_tokens": getattr(response.usage, 'completion_tokens', 0) if response.usage else 0,
                },
                finish_reason=response.choices[0].finish_reason or "",
            )
        except Exception as e:
            logger.error(f"HuggingFace API error: {e}")
            raise
    
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> Generator[str, None, None]:
        """Stream response from HuggingFace."""
        self._initialize()
        config = config or LLMConfig()
        
        try:
            stream = self._client.chat_completion(
                messages=self._prepare_messages(messages),
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                stream=True,
            )
            
            for chunk in stream:
                if chunk.choices and len(chunk.choices) > 0:
                    delta_content = chunk.choices[0].delta.content
                    if delta_content:
                        yield delta_content
        except Exception as e:
            logger.error(f"HuggingFace streaming error: {e}")
            raise


# =============================================================================
# OPENROUTER CLIENT
# =============================================================================

class OpenRouterLLMClient(BaseLLMClient):
    """OpenRouter multi-model gateway client."""
    
    provider = LLMProvider.OPENROUTER
    BASE_URL = "https://openrouter.ai/api/v1"
    DEFAULT_MODEL = "nvidia/nemotron-3-nano-30b-a3b:free"
    
    def __init__(self):
        self._client = None
        self._initialized = False
        
    def _initialize(self):
        """Lazy initialization of OpenRouter client."""
        if self._initialized:
            return
            
        try:
            from openai import OpenAI
            
            api_key = os.getenv('OPENROUTER_API_KEY')
            if not api_key:
                raise ValueError("OPENROUTER_API_KEY not configured")
            
            self._client = OpenAI(
                base_url=self.BASE_URL,
                api_key=api_key,
            )
            self._model_name = os.getenv('OPENROUTER_MODEL_NAME', self.DEFAULT_MODEL)
            self._initialized = True
            logger.info(f"OpenRouter client initialized with model: {self._model_name}")
        except ImportError:
            raise ImportError("openai package required for OpenRouter. Install with: pip install openai")
        except Exception as e:
            logger.error(f"Failed to initialize OpenRouter client: {e}")
            raise
    
    def is_available(self) -> bool:
        """Check if OpenRouter is available."""
        api_key = os.getenv('OPENROUTER_API_KEY')
        return bool(api_key)
    
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> LLMResponse:
        """Send a chat completion to OpenRouter."""
        self._initialize()
        config = config or LLMConfig()
        
        model = config.model or self._model_name
        
        try:
            kwargs = {
                "model": model,
                "messages": self._prepare_messages(messages),
                "temperature": config.temperature,
                "max_tokens": config.max_tokens,
            }
            
            if config.tools:
                kwargs["tools"] = config.tools
                kwargs["tool_choice"] = config.tool_choice or "auto"
            
            response = self._client.chat.completions.create(**kwargs)
            
            choice = response.choices[0]
            tool_calls = None
            if hasattr(choice.message, 'tool_calls') and choice.message.tool_calls:
                tool_calls = [
                    {
                        "id": tc.id,
                        "type": tc.type,
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        }
                    }
                    for tc in choice.message.tool_calls
                ]
            
            return LLMResponse(
                content=choice.message.content or "",
                raw_response=response,
                model=model,
                provider=self.provider.value,
                usage={
                    "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                },
                finish_reason=choice.finish_reason or "",
                tool_calls=tool_calls,
            )
        except Exception as e:
            logger.error(f"OpenRouter API error: {e}")
            raise
    
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
    ) -> Generator[str, None, None]:
        """Stream response from OpenRouter."""
        self._initialize()
        config = config or LLMConfig()
        
        model = config.model or self._model_name
        
        try:
            stream = self._client.chat.completions.create(
                model=model,
                messages=self._prepare_messages(messages),
                temperature=config.temperature,
                max_tokens=config.max_tokens,
                stream=True,
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            logger.error(f"OpenRouter streaming error: {e}")
            raise


# =============================================================================
# UNIFIED LLM MANAGER
# =============================================================================

class LLMManager:
    """
    Unified LLM Manager with automatic failover.
    
    Provides a single interface to all LLM providers with:
    - Automatic provider selection based on availability
    - Failover to backup providers on errors
    - Consistent response format across providers
    
    Usage:
        manager = LLMManager()
        response = manager.chat([
            Message(role=MessageRole.SYSTEM, content="You are helpful."),
            Message(role=MessageRole.USER, content="Hello!"),
        ])
    """
    
    # Provider priority order (first available is used by default)
    DEFAULT_PRIORITY = [
        LLMProvider.GEMINI,
        LLMProvider.GROQ,
        LLMProvider.HUGGINGFACE,
        LLMProvider.OPENROUTER,
    ]
    
    def __init__(self):
        self._clients: Dict[LLMProvider, BaseLLMClient] = {}
        self._register_clients()
    
    def _register_clients(self):
        """Register all available LLM clients."""
        client_classes = {
            LLMProvider.GEMINI: GeminiLLMClient,
            LLMProvider.GROQ: GroqLLMClient,
            LLMProvider.HUGGINGFACE: HuggingFaceLLMClient,
            LLMProvider.OPENROUTER: OpenRouterLLMClient,
        }
        
        for provider, client_class in client_classes.items():
            try:
                client = client_class()
                if client.is_available():
                    self._clients[provider] = client
                    logger.info(f"Registered LLM provider: {provider.value}")
            except Exception as e:
                logger.warning(f"Failed to register {provider.value}: {e}")
    
    def get_available_providers(self) -> List[LLMProvider]:
        """Get list of available providers."""
        return list(self._clients.keys())
    
    def get_client(self, provider: Optional[LLMProvider] = None) -> BaseLLMClient:
        """Get a specific client or the first available one."""
        if provider:
            if provider not in self._clients:
                raise ValueError(f"Provider {provider.value} is not available")
            return self._clients[provider]
        
        # Return first available in priority order
        for p in self.DEFAULT_PRIORITY:
            if p in self._clients:
                return self._clients[p]
        
        raise ValueError("No LLM providers available. Check your API keys in .env")
    
    def chat(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
        provider: Optional[LLMProvider] = None,
        fallback: bool = True,
    ) -> LLMResponse:
        """
        Send a chat completion with automatic failover.
        
        Args:
            messages: List of messages
            config: LLM configuration
            provider: Specific provider to use (default: auto-select)
            fallback: If True, try other providers on failure
        
        Returns:
            LLMResponse from the successful provider
        """
        errors = []
        
        # Determine which providers to try
        if provider:
            providers_to_try = [provider]
            if fallback:
                providers_to_try.extend([p for p in self.DEFAULT_PRIORITY if p != provider])
        else:
            providers_to_try = self.DEFAULT_PRIORITY
        
        for p in providers_to_try:
            if p not in self._clients:
                continue
            
            try:
                client = self._clients[p]
                logger.info(f"Attempting chat with provider: {p.value}")
                return client.chat(messages, config)
            except Exception as e:
                error_msg = f"{p.value}: {str(e)}"
                errors.append(error_msg)
                logger.warning(f"Provider {p.value} failed: {e}")
                
                if not fallback:
                    raise
        
        raise RuntimeError(f"All LLM providers failed. Errors: {'; '.join(errors)}")
    
    def chat_stream(
        self,
        messages: List[Message],
        config: Optional[LLMConfig] = None,
        provider: Optional[LLMProvider] = None,
    ) -> Generator[str, None, None]:
        """Stream a chat completion."""
        client = self.get_client(provider)
        yield from client.chat_stream(messages, config)


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

# Global LLM manager instance
_llm_manager: Optional[LLMManager] = None


def get_llm_manager() -> LLMManager:
    """Get the global LLM manager instance."""
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager
