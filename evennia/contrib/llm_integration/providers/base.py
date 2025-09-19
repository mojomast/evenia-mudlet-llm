"""
Base LLM Provider Interface

This module defines the base interface that all LLM providers must implement.
"""

import asyncio
import time
import logging
from typing import Dict, Any, Optional, List
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    All LLM providers must inherit from this class and implement
    the required methods.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the provider.

        Args:
            config: Provider-specific configuration
        """
        self.config = config
        self.name = self.__class__.__name__.replace('Provider', '').lower()
        self.last_request_time = 0
        self.request_count = 0

    @abstractmethod
    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """
        Generate a response from the LLM.

        Args:
            prompt: The input prompt
            model: Specific model to use (optional)
            **kwargs: Additional provider-specific parameters

        Returns:
            Generated response text

        Raises:
            Exception: If generation fails
        """
        pass

    @abstractmethod
    def get_available_models(self) -> List[str]:
        """
        Get list of available models for this provider.

        Returns:
            List of model names/identifiers
        """
        pass

    def get_capabilities(self) -> Dict[str, Any]:
        """
        Get provider capabilities and limits.

        Returns:
            Dictionary of capabilities
        """
        return {
            'supports_streaming': False,
            'max_tokens': 4096,
            'supports_functions': False,
            'rate_limit_requests': 60,
            'rate_limit_window': 60,  # seconds
        }

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Estimate cost for token usage.

        Args:
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in USD
        """
        # Base implementation returns 0 - override in subclasses
        return 0.0

    async def check_rate_limit(self) -> bool:
        """
        Check if we're within rate limits.

        Returns:
            True if within limits, False if rate limited
        """
        # Simple rate limiting based on capabilities
        capabilities = self.get_capabilities()
        if not capabilities.get('rate_limit_requests'):
            return True

        current_time = time.time()
        window_start = current_time - capabilities.get('rate_limit_window', 60)

        # Reset counter if outside window
        if self.last_request_time < window_start:
            self.request_count = 0

        if self.request_count >= capabilities['rate_limit_requests']:
            return False

        return True

    async def wait_for_rate_limit(self):
        """Wait until rate limit resets if necessary."""
        capabilities = self.get_capabilities()
        if not capabilities.get('rate_limit_requests'):
            return

        current_time = time.time()
        window_start = current_time - capabilities.get('rate_limit_window', 60)

        if self.last_request_time >= window_start and self.request_count >= capabilities['rate_limit_requests']:
            # Wait until the next window
            sleep_time = (self.last_request_time + capabilities['rate_limit_window']) - current_time
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
                self.request_count = 0

    def record_request(self):
        """Record that a request was made for rate limiting."""
        self.last_request_time = time.time()
        self.request_count += 1

    def get_status(self) -> Dict[str, Any]:
        """
        Get current status of the provider.

        Returns:
            Status information
        """
        return {
            'name': self.name,
            'available': True,
            'last_request': self.last_request_time,
            'request_count': self.request_count,
            'capabilities': self.get_capabilities()
        }

    async def validate_connection(self) -> bool:
        """
        Validate that the provider connection is working.

        Returns:
            True if connection is valid, False otherwise
        """
        try:
            # Simple validation by making a minimal request
            await self.generate("test", max_tokens=1)
            return True
        except Exception as e:
            logger.warning(f"Provider {self.name} validation failed: {e}")
            return False