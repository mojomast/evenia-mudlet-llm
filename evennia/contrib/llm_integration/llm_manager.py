"""
LLM Manager for Evennia
Provides multi-provider LLM support with fallback, load balancing, and caching.
"""

import asyncio
import time
import logging
import hashlib
import json
from typing import Dict, Any, Optional, List, Callable, Union
from concurrent.futures import ThreadPoolExecutor
import threading

try:
    from .providers import OpenAIProvider, AnthropicProvider, LocalProvider
    from .cache import LLMCache
    from .prompt_templates import PromptTemplateManager
    from .usage_tracker import UsageTracker
except ImportError as e:
    logger.warning(f"LLM components not available: {e}")
    OpenAIProvider = None
    AnthropicProvider = None
    LocalProvider = None
    LLMCache = None
    PromptTemplateManager = None
    UsageTracker = None

logger = logging.getLogger(__name__)


class LLMProviderError(Exception):
    """Exception raised when LLM provider operations fail."""
    pass


class LLMManager:
    """
    Manages multiple LLM providers with fallback and load balancing.

    Supports multiple LLM providers (OpenAI, Anthropic, local models),
    automatic failover, usage tracking, and response caching.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the LLM manager.

        Args:
            config: Configuration dictionary containing provider settings
        """
        self.config = config
        self.providers: Dict[str, Any] = {}
        self.default_provider = None
        self.cache = None
        self.template_manager = None
        self.usage_tracker = None

        # Thread pool for async operations
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.lock = threading.RLock()

        # Initialize components
        if OpenAIProvider and AnthropicProvider and LocalProvider:
            self._initialize_providers()
        else:
            logger.warning("LLM providers not available")
            self.providers = {}
            self.default_provider = None

        if LLMCache:
            self._initialize_cache()
        else:
            logger.warning("LLM cache not available")
            self.cache = None

        if PromptTemplateManager:
            self._initialize_templates()
        else:
            logger.warning("Prompt template system not available")
            self.template_manager = None

        if UsageTracker:
            self._initialize_usage_tracking()
        else:
            logger.warning("Usage tracking not available")
            self.usage_tracker = None

        logger.info(f"LLM Manager initialized with providers: {list(self.providers.keys())}")

    def _initialize_providers(self):
        """Initialize LLM providers based on configuration."""
        provider_configs = self.config.get('providers', {})

        # Initialize OpenAI provider
        if 'openai' in provider_configs:
            try:
                self.providers['openai'] = OpenAIProvider(provider_configs['openai'])
                if self.default_provider is None:
                    self.default_provider = 'openai'
                logger.info("OpenAI provider initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI provider: {e}")

        # Initialize Anthropic provider
        if 'anthropic' in provider_configs:
            try:
                self.providers['anthropic'] = AnthropicProvider(provider_configs['anthropic'])
                if self.default_provider is None:
                    self.default_provider = 'anthropic'
                logger.info("Anthropic provider initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Anthropic provider: {e}")

        # Initialize local provider
        if 'local' in provider_configs:
            try:
                self.providers['local'] = LocalProvider(provider_configs['local'])
                if self.default_provider is None:
                    self.default_provider = 'local'
                logger.info("Local provider initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize local provider: {e}")

        if not self.providers:
            logger.warning("No LLM providers available")

    def _initialize_cache(self):
        """Initialize response caching system."""
        cache_config = self.config.get('cache', {})
        if cache_config.get('enabled', True):
            try:
                self.cache = LLMCache(
                    redis_url=cache_config.get('redis_url', 'redis://localhost:6379'),
                    default_ttl=cache_config.get('default_ttl', 3600)
                )
                logger.info("LLM response caching enabled")
            except Exception as e:
                logger.warning(f"Failed to initialize cache: {e}")

    def _initialize_templates(self):
        """Initialize prompt template system."""
        try:
            template_dir = self.config.get('templates', {}).get('directory', 'evennia/contrib/llm_integration/templates')
            self.template_manager = PromptTemplateManager(template_dir)
            logger.info("Prompt template system initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize template system: {e}")

    def _initialize_usage_tracking(self):
        """Initialize usage tracking and cost monitoring."""
        try:
            self.usage_tracker = UsageTracker()
            logger.info("Usage tracking initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize usage tracking: {e}")

    async def generate_response(self, prompt: str, provider: str = None, model: str = None,
                              **kwargs) -> str:
        """
        Generate a response using the specified or default provider.

        Args:
            prompt: The input prompt
            provider: Provider to use ('openai', 'anthropic', 'local')
            model: Specific model to use
            **kwargs: Additional parameters for the provider

        Returns:
            Generated response text

        Raises:
            LLMProviderError: If response generation fails
        """
        start_time = time.time()

        try:
            # Determine provider and model
            provider_name = provider or self.default_provider
            if not provider_name:
                raise LLMProviderError("No provider available")

            # Check cache first
            cache_key = None
            if self.cache:
                cache_key = self._generate_cache_key(prompt, provider_name, model, kwargs)
                cached_response = await self.cache.get_cached_response_async(cache_key)
                if cached_response:
                    logger.debug(f"Cache hit for prompt: {prompt[:50]}...")
                    self._record_usage(provider_name, model, 0, 0, cached=True)
                    return cached_response

            # Get provider instance
            provider_instance = self.providers.get(provider_name)
            if not provider_instance:
                raise LLMProviderError(f"Provider '{provider_name}' not available")

            # Generate response
            response = await provider_instance.generate(prompt, model=model, **kwargs)

            # Cache response
            if self.cache and cache_key:
                await self.cache.cache_response_async(
                    cache_key,
                    response,
                    ttl=kwargs.get('cache_ttl', self.cache.default_ttl)
                )

            # Record usage
            if self.usage_tracker:
                # Estimate token usage (simplified)
                prompt_tokens = len(prompt.split()) * 1.3  # Rough estimate
                completion_tokens = len(response.split()) * 1.3
                self._record_usage(provider_name, model, prompt_tokens, completion_tokens)

            # Log performance
            duration = time.time() - start_time
            logger.debug(f"LLM response generated in {duration:.2f}s using {provider_name}")

            return response

        except Exception as e:
            logger.error(f"Error generating LLM response: {e}")
            raise LLMProviderError(f"Failed to generate response: {e}")

    async def generate_with_fallback(self, prompt: str, providers: List[str] = None,
                                   model: str = None, **kwargs) -> str:
        """
        Generate response with automatic fallback to other providers.

        Args:
            prompt: The input prompt
            providers: List of providers to try in order
            model: Specific model to use
            **kwargs: Additional parameters

        Returns:
            Generated response text
        """
        if providers is None:
            providers = list(self.providers.keys())

        last_error = None

        for provider_name in providers:
            try:
                return await self.generate_response(prompt, provider=provider_name,
                                                  model=model, **kwargs)
            except Exception as e:
                logger.warning(f"Provider {provider_name} failed: {e}")
                last_error = e
                continue

        raise LLMProviderError(f"All providers failed. Last error: {last_error}")

    def render_template(self, template_name: str, **context) -> str:
        """
        Render a prompt template with context variables.

        Args:
            template_name: Name of the template to render
            **context: Context variables for template rendering

        Returns:
            Rendered template string
        """
        if not self.template_manager:
            raise LLMProviderError("Template system not available")

        return self.template_manager.render_template(template_name, **context)

    def get_available_providers(self) -> List[str]:
        """Get list of available providers."""
        return list(self.providers.keys())

    def get_provider_info(self, provider_name: str) -> Optional[Dict[str, Any]]:
        """Get information about a specific provider."""
        provider = self.providers.get(provider_name)
        if not provider:
            return None

        return {
            'name': provider_name,
            'available': True,
            'models': provider.get_available_models() if hasattr(provider, 'get_available_models') else [],
            'capabilities': provider.get_capabilities() if hasattr(provider, 'get_capabilities') else {}
        }

    def _generate_cache_key(self, prompt: str, provider: str, model: str = None,
                           kwargs: Dict[str, Any] = None) -> str:
        """Generate a cache key for the given parameters."""
        key_data = {
            'prompt': prompt,
            'provider': provider,
            'model': model or 'default',
            'kwargs': json.dumps(kwargs or {}, sort_keys=True)
        }
        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_string.encode()).hexdigest()

    def _record_usage(self, provider: str, model: str, prompt_tokens: int,
                     completion_tokens: int, cached: bool = False):
        """Record usage statistics."""
        if self.usage_tracker:
            try:
                self.usage_tracker.track_request(
                    user_id='system',  # Could be enhanced to track per user
                    provider=provider,
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cached=cached
                )
            except Exception as e:
                logger.warning(f"Failed to record usage: {e}")

    # Context and conversation management
    def create_conversation_context(self, conversation_id: str) -> Dict[str, Any]:
        """
        Create a new conversation context for tracking conversation history.

        Args:
            conversation_id: Unique identifier for the conversation

        Returns:
            Conversation context dictionary
        """
        return {
            'id': conversation_id,
            'messages': [],
            'created_at': time.time(),
            'last_updated': time.time(),
            'metadata': {}
        }

    def add_message_to_context(self, context: Dict[str, Any], role: str,
                              content: str, **metadata):
        """
        Add a message to the conversation context.

        Args:
            context: Conversation context dictionary
            role: Message role ('user', 'assistant', 'system')
            content: Message content
            **metadata: Additional metadata for the message
        """
        message = {
            'role': role,
            'content': content,
            'timestamp': time.time(),
            'metadata': metadata
        }

        context['messages'].append(message)
        context['last_updated'] = time.time()

        # Limit context size (keep last 50 messages)
        if len(context['messages']) > 50:
            context['messages'] = context['messages'][-50:]

    def get_context_messages(self, context: Dict[str, Any],
                           max_tokens: int = 4000) -> List[Dict[str, Any]]:
        """
        Get messages from context, truncated to fit within token limit.

        Args:
            context: Conversation context dictionary
            max_tokens: Maximum token count for context

        Returns:
            List of messages within token limit
        """
        messages = context['messages']
        if not messages:
            return []

        # Simple token estimation (can be enhanced with actual token counting)
        total_tokens = 0
        result = []

        for message in reversed(messages):
            message_tokens = len(message['content'].split()) * 1.3  # Rough estimate
            if total_tokens + message_tokens > max_tokens:
                break
            result.insert(0, message)
            total_tokens += message_tokens

        return result

    def clear_context(self, context: Dict[str, Any]):
        """Clear all messages from conversation context."""
        context['messages'] = []
        context['last_updated'] = time.time()

    # Utility methods
    def estimate_cost(self, provider: str, prompt_tokens: int,
                     completion_tokens: int) -> float:
        """
        Estimate cost for token usage.

        Args:
            provider: Provider name
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in USD
        """
        provider_instance = self.providers.get(provider)
        if provider_instance and hasattr(provider_instance, 'estimate_cost'):
            return provider_instance.estimate_cost(prompt_tokens, completion_tokens)
        return 0.0

    def get_usage_stats(self) -> Dict[str, Any]:
        """Get usage statistics."""
        if not self.usage_tracker:
            return {}

        return self.usage_tracker.get_stats()

    def cleanup(self):
        """Clean up resources."""
        if self.executor:
            self.executor.shutdown(wait=True)

        if self.cache:
            # Cache cleanup would be handled by the cache implementation
            pass

        logger.info("LLM Manager cleanup completed")