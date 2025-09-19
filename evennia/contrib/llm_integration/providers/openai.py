"""
OpenAI LLM Provider Implementation

This module provides integration with OpenAI's GPT models through their API.
"""

import logging
from typing import Dict, Any, Optional, List
import tiktoken

try:
    from openai import AsyncOpenAI, APIError, RateLimitError, AuthenticationError
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    AsyncOpenAI = None

from .base import LLMProvider

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):
    """
    OpenAI provider implementation using the OpenAI API.
    """

    # OpenAI model configurations
    MODELS = {
        'gpt-4': {
            'max_tokens': 8192,
            'input_cost_per_1k': 0.03,
            'output_cost_per_1k': 0.06
        },
        'gpt-4-turbo': {
            'max_tokens': 128000,
            'input_cost_per_1k': 0.01,
            'output_cost_per_1k': 0.03
        },
        'gpt-4-turbo-preview': {
            'max_tokens': 128000,
            'input_cost_per_1k': 0.01,
            'output_cost_per_1k': 0.03
        },
        'gpt-3.5-turbo': {
            'max_tokens': 16384,
            'input_cost_per_1k': 0.0015,
            'output_cost_per_1k': 0.002
        },
        'gpt-3.5-turbo-16k': {
            'max_tokens': 16384,
            'input_cost_per_1k': 0.003,
            'output_cost_per_1k': 0.004
        }
    }

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize OpenAI provider.

        Args:
            config: Configuration dictionary with API key and settings
        """
        if not OPENAI_AVAILABLE:
            raise ImportError("OpenAI package not available. Install with: pip install openai")

        super().__init__(config)

        api_key = config.get('api_key')
        if not api_key:
            raise ValueError("OpenAI API key not provided")

        base_url = config.get('base_url')
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=config.get('timeout', 30)
        )

        # Default model
        self.default_model = config.get('default_model', 'gpt-4')

        # Token encoder for cost estimation
        self.encoders = {}
        for model in self.MODELS.keys():
            try:
                self.encoders[model] = tiktoken.encoding_for_model(model)
            except KeyError:
                # Fallback to GPT-3.5 encoder
                self.encoders[model] = tiktoken.encoding_for_model('gpt-3.5-turbo')

        logger.info(f"OpenAI provider initialized with model: {self.default_model}")

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """
        Generate a response using OpenAI API.

        Args:
            prompt: The input prompt
            model: Model to use (optional)
            **kwargs: Additional parameters

        Returns:
            Generated response text
        """
        model = model or self.default_model
        if model not in self.MODELS:
            logger.warning(f"Unknown model {model}, using {self.default_model}")
            model = self.default_model

        # Check rate limit
        if not await self.check_rate_limit():
            await self.wait_for_rate_limit()

        try:
            # Prepare messages
            messages = [{"role": "user", "content": prompt}]

            # Handle conversation history if provided
            if 'conversation' in kwargs:
                messages = kwargs['conversation']

            # Set default parameters
            request_params = {
                'model': model,
                'messages': messages,
                'max_tokens': kwargs.get('max_tokens', 1000),
                'temperature': kwargs.get('temperature', 0.7),
                'top_p': kwargs.get('top_p', 1.0),
                'frequency_penalty': kwargs.get('frequency_penalty', 0.0),
                'presence_penalty': kwargs.get('presence_penalty', 0.0),
            }

            # Add optional parameters
            if 'stop' in kwargs:
                request_params['stop'] = kwargs['stop']
            if 'stream' in kwargs and kwargs['stream']:
                request_params['stream'] = True

            # Make API request
            response = await self.client.chat.completions.create(**request_params)

            # Handle streaming response
            if kwargs.get('stream'):
                full_response = ""
                async for chunk in response:
                    if chunk.choices[0].delta.content:
                        full_response += chunk.choices[0].delta.content
                response_text = full_response
                usage = None  # Streaming doesn't provide usage info
            else:
                response_text = response.choices[0].message.content
                usage = response.usage

            # Record request for rate limiting
            self.record_request()

            # Log usage if available
            if usage:
                logger.debug(f"OpenAI usage - Prompt: {usage.prompt_tokens}, "
                           f"Completion: {usage.completion_tokens}, "
                           f"Total: {usage.total_tokens}")

            return response_text

        except AuthenticationError as e:
            logger.error(f"OpenAI authentication error: {e}")
            raise Exception(f"OpenAI authentication failed: {e}")
        except RateLimitError as e:
            logger.warning(f"OpenAI rate limit exceeded: {e}")
            # Wait and retry once
            await asyncio.sleep(5)
            return await self.generate(prompt, model, **kwargs)
        except APIError as e:
            logger.error(f"OpenAI API error: {e}")
            raise Exception(f"OpenAI API error: {e}")
        except Exception as e:
            logger.error(f"Unexpected OpenAI error: {e}")
            raise Exception(f"OpenAI request failed: {e}")

    def get_available_models(self) -> List[str]:
        """Get list of available OpenAI models."""
        return list(self.MODELS.keys())

    def get_capabilities(self) -> Dict[str, Any]:
        """Get OpenAI provider capabilities."""
        return {
            'supports_streaming': True,
            'max_tokens': 128000,  # GPT-4 Turbo limit
            'supports_functions': True,
            'rate_limit_requests': 60,  # Conservative limit
            'rate_limit_window': 60,
            'supported_models': self.get_available_models()
        }

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Estimate cost for OpenAI API usage.

        Args:
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in USD
        """
        model_config = self.MODELS.get(self.default_model, self.MODELS['gpt-4'])

        prompt_cost = (prompt_tokens / 1000) * model_config['input_cost_per_1k']
        completion_cost = (completion_tokens / 1000) * model_config['output_cost_per_1k']

        return prompt_cost + completion_cost

    def count_tokens(self, text: str, model: str = None) -> int:
        """
        Count tokens in text using OpenAI's tokenizer.

        Args:
            text: Text to count tokens for
            model: Model to use for tokenization

        Returns:
            Number of tokens
        """
        model = model or self.default_model
        encoder = self.encoders.get(model, self.encoders[self.default_model])

        try:
            tokens = encoder.encode(text)
            return len(tokens)
        except Exception as e:
            logger.warning(f"Token counting failed: {e}")
            # Fallback to rough character-based estimation
            return len(text) // 4

    async def validate_connection(self) -> bool:
        """Validate OpenAI API connection."""
        try:
            # Make a minimal request to test the connection
            await self.generate("Hello", max_tokens=1)
            return True
        except Exception as e:
            logger.error(f"OpenAI connection validation failed: {e}")
            return False

    def get_model_info(self, model: str = None) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific model.

        Args:
            model: Model name (optional, uses default if not provided)

        Returns:
            Model information dictionary or None if model not found
        """
        model = model or self.default_model
        config = self.MODELS.get(model)

        if not config:
            return None

        return {
            'name': model,
            'max_tokens': config['max_tokens'],
            'input_cost_per_1k': config['input_cost_per_1k'],
            'output_cost_per_1k': config['output_cost_per_1k'],
            'capabilities': ['chat', 'completion', 'streaming']
        }