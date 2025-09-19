"""
Anthropic LLM Provider Implementation

This module provides integration with Anthropic's Claude models through their API.
"""

import logging
from typing import Dict, Any, Optional, List

try:
    import anthropic
    from anthropic import AsyncAnthropic, APIError, RateLimitError, AuthenticationError
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    AsyncAnthropic = None

from .base import LLMProvider

logger = logging.getLogger(__name__)


class AnthropicProvider(LLMProvider):
    """
    Anthropic provider implementation using the Anthropic API.
    """

    # Anthropic model configurations
    MODELS = {
        'claude-3-opus': {
            'max_tokens': 200000,
            'input_cost_per_1k': 0.015,
            'output_cost_per_1k': 0.075
        },
        'claude-3-sonnet': {
            'max_tokens': 200000,
            'input_cost_per_1k': 0.003,
            'output_cost_per_1k': 0.015
        },
        'claude-3-haiku': {
            'max_tokens': 200000,
            'input_cost_per_1k': 0.00025,
            'output_cost_per_1k': 0.00125
        },
        'claude-3-5-sonnet': {
            'max_tokens': 200000,
            'input_cost_per_1k': 0.003,
            'output_cost_per_1k': 0.015
        },
        'claude-2': {
            'max_tokens': 100000,
            'input_cost_per_1k': 0.008,
            'output_cost_per_1k': 0.024
        }
    }

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Anthropic provider.

        Args:
            config: Configuration dictionary with API key and settings
        """
        if not ANTHROPIC_AVAILABLE:
            raise ImportError("Anthropic package not available. Install with: pip install anthropic")

        super().__init__(config)

        api_key = config.get('api_key')
        if not api_key:
            raise ValueError("Anthropic API key not provided")

        self.client = AsyncAnthropic(
            api_key=api_key,
            timeout=config.get('timeout', 30)
        )

        # Default model
        self.default_model = config.get('default_model', 'claude-3-sonnet')

        logger.info(f"Anthropic provider initialized with model: {self.default_model}")

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """
        Generate a response using Anthropic API.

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
            # Prepare messages for Claude
            messages = []

            # Handle conversation history if provided
            if 'conversation' in kwargs:
                # Convert conversation format to Anthropic format
                for msg in kwargs['conversation']:
                    if msg['role'] in ['user', 'assistant']:
                        messages.append({
                            'role': msg['role'],
                            'content': msg['content']
                        })
            else:
                messages = [{"role": "user", "content": prompt}]

            # Handle system message
            system_message = None
            if 'system' in kwargs:
                system_message = kwargs['system']

            # Set default parameters
            request_params = {
                'model': model,
                'messages': messages,
                'max_tokens': kwargs.get('max_tokens', 1000),
                'temperature': kwargs.get('temperature', 0.7),
                'top_p': kwargs.get('top_p', 1.0),
            }

            # Add system message if provided
            if system_message:
                request_params['system'] = system_message

            # Add optional parameters
            if 'stop_sequences' in kwargs:
                request_params['stop_sequences'] = kwargs['stop_sequences']
            if 'stream' in kwargs and kwargs['stream']:
                request_params['stream'] = True

            # Make API request
            response = await self.client.messages.create(**request_params)

            # Handle streaming response
            if kwargs.get('stream'):
                full_response = ""
                async for chunk in response:
                    if hasattr(chunk, 'delta') and hasattr(chunk.delta, 'text'):
                        full_response += chunk.delta.text
                response_text = full_response
                usage = None  # Streaming doesn't provide usage info
            else:
                response_text = response.content[0].text
                usage = response.usage

            # Record request for rate limiting
            self.record_request()

            # Log usage if available
            if usage:
                logger.debug(f"Anthropic usage - Input: {usage.input_tokens}, "
                           f"Output: {usage.output_tokens}")

            return response_text

        except AuthenticationError as e:
            logger.error(f"Anthropic authentication error: {e}")
            raise Exception(f"Anthropic authentication failed: {e}")
        except RateLimitError as e:
            logger.warning(f"Anthropic rate limit exceeded: {e}")
            # Wait and retry once
            await asyncio.sleep(5)
            return await self.generate(prompt, model, **kwargs)
        except APIError as e:
            logger.error(f"Anthropic API error: {e}")
            raise Exception(f"Anthropic API error: {e}")
        except Exception as e:
            logger.error(f"Unexpected Anthropic error: {e}")
            raise Exception(f"Anthropic request failed: {e}")

    def get_available_models(self) -> List[str]:
        """Get list of available Anthropic models."""
        return list(self.MODELS.keys())

    def get_capabilities(self) -> Dict[str, Any]:
        """Get Anthropic provider capabilities."""
        return {
            'supports_streaming': True,
            'max_tokens': 200000,  # Claude 3 limit
            'supports_functions': False,  # Claude doesn't have function calling yet
            'rate_limit_requests': 50,  # Conservative limit
            'rate_limit_window': 60,
            'supported_models': self.get_available_models()
        }

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Estimate cost for Anthropic API usage.

        Args:
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in USD
        """
        model_config = self.MODELS.get(self.default_model, self.MODELS['claude-3-sonnet'])

        # Anthropic charges per token for both input and output
        total_tokens = prompt_tokens + completion_tokens
        total_cost = (total_tokens / 1000) * (
            model_config['input_cost_per_1k'] +
            model_config['output_cost_per_1k']
        ) / 2  # Average of input and output rates

        return total_cost

    async def validate_connection(self) -> bool:
        """Validate Anthropic API connection."""
        try:
            # Make a minimal request to test the connection
            await self.generate("Hello", max_tokens=1)
            return True
        except Exception as e:
            logger.error(f"Anthropic connection validation failed: {e}")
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