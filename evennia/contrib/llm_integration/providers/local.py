"""
Local LLM Provider Implementation

This module provides support for local LLM models running on the same machine.
"""

import logging
import asyncio
import subprocess
import json
from typing import Dict, Any, Optional, List
import aiohttp

from .base import LLMProvider

logger = logging.getLogger(__name__)


class LocalProvider(LLMProvider):
    """
    Local provider implementation for locally-hosted LLM models.
    Supports various backends like Ollama, llama.cpp, etc.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize local provider.

        Args:
            config: Configuration dictionary with backend settings
        """
        super().__init__(config)

        self.backend = config.get('backend', 'ollama')  # 'ollama', 'llamacpp', 'custom'
        self.endpoint = config.get('endpoint', 'http://localhost:11434')
        self.model = config.get('model', 'llama2')
        self.timeout = config.get('timeout', 60)

        # Validate backend
        supported_backends = ['ollama', 'llamacpp', 'custom']
        if self.backend not in supported_backends:
            raise ValueError(f"Unsupported backend: {self.backend}. Supported: {supported_backends}")

        logger.info(f"Local provider initialized with backend: {self.backend}, model: {self.model}")

    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """
        Generate a response using local LLM.

        Args:
            prompt: The input prompt
            model: Model to use (optional)
            **kwargs: Additional parameters

        Returns:
            Generated response text
        """
        model = model or self.model

        try:
            if self.backend == 'ollama':
                return await self._generate_ollama(prompt, model, **kwargs)
            elif self.backend == 'llamacpp':
                return await self._generate_llamacpp(prompt, model, **kwargs)
            elif self.backend == 'custom':
                return await self._generate_custom(prompt, model, **kwargs)
            else:
                raise ValueError(f"Unsupported backend: {self.backend}")

        except Exception as e:
            logger.error(f"Local LLM generation failed: {e}")
            raise Exception(f"Local LLM request failed: {e}")

    async def _generate_ollama(self, prompt: str, model: str, **kwargs) -> str:
        """Generate using Ollama API."""
        url = f"{self.endpoint}/api/generate"

        data = {
            'model': model,
            'prompt': prompt,
            'stream': False,
            'options': {
                'temperature': kwargs.get('temperature', 0.7),
                'top_p': kwargs.get('top_p', 1.0),
                'num_predict': kwargs.get('max_tokens', 100),
            }
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, timeout=self.timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Ollama API error: {response.status} - {error_text}")

                result = await response.json()
                return result.get('response', '')

    async def _generate_llamacpp(self, prompt: str, model: str, **kwargs) -> str:
        """Generate using llama.cpp server."""
        url = f"{self.endpoint}/completion"

        data = {
            'prompt': prompt,
            'temperature': kwargs.get('temperature', 0.7),
            'top_p': kwargs.get('top_p', 1.0),
            'max_tokens': kwargs.get('max_tokens', 100),
            'stream': False
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, timeout=self.timeout) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"llama.cpp API error: {response.status} - {error_text}")

                result = await response.json()
                return result.get('content', '')

    async def _generate_custom(self, prompt: str, model: str, **kwargs) -> str:
        """Generate using custom backend."""
        # This is a placeholder for custom implementations
        # You would implement your specific API calls here
        raise NotImplementedError("Custom backend not implemented")

    def get_available_models(self) -> List[str]:
        """Get list of available local models."""
        # For local models, we return configured models
        # In practice, you might query the backend for available models
        return [self.model]

    def get_capabilities(self) -> Dict[str, Any]:
        """Get local provider capabilities."""
        return {
            'supports_streaming': False,  # Most local setups don't support streaming
            'max_tokens': 4096,  # Conservative default
            'supports_functions': False,
            'rate_limit_requests': 10,  # Local models are slower
            'rate_limit_window': 60,
            'supported_models': self.get_available_models(),
            'backend': self.backend
        }

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Estimate cost for local LLM usage.

        Args:
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in USD (0 for local models)
        """
        # Local models have no API costs
        return 0.0

    async def validate_connection(self) -> bool:
        """Validate local LLM connection."""
        try:
            # Try a minimal generation to test connection
            await self.generate("test", max_tokens=1)
            return True
        except Exception as e:
            logger.error(f"Local LLM connection validation failed: {e}")
            return False

    def get_model_info(self, model: str = None) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific model.

        Args:
            model: Model name (optional, uses default if not provided)

        Returns:
            Model information dictionary
        """
        model = model or self.model

        return {
            'name': model,
            'backend': self.backend,
            'endpoint': self.endpoint,
            'max_tokens': 4096,
            'capabilities': ['chat', 'completion'],
            'local': True
        }