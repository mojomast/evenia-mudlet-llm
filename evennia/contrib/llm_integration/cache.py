"""
LLM Response Caching System

Provides intelligent caching for LLM responses to reduce API costs and latency.
"""

import asyncio
import hashlib
import json
import time
import logging
from typing import Optional, Dict, Any

try:
    import redis
    from redis.asyncio import Redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    Redis = None

logger = logging.getLogger(__name__)


class LLMCache:
    """
    Intelligent caching system for LLM responses.

    Supports Redis backend with TTL and semantic similarity matching.
    """

    def __init__(self, redis_url: str = 'redis://localhost:6379', default_ttl: int = 3600):
        """
        Initialize the cache.

        Args:
            redis_url: Redis connection URL
            default_ttl: Default time-to-live for cached responses (seconds)
        """
        self.redis_url = redis_url
        self.default_ttl = default_ttl
        self.redis_client = None
        self.enabled = False

        if REDIS_AVAILABLE:
            try:
                self.redis_client = Redis.from_url(redis_url)
                self.enabled = True
                logger.info("LLM cache initialized with Redis backend")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}")
        else:
            logger.warning("Redis not available, caching disabled")

    async def get_cached_response(self, cache_key: str) -> Optional[str]:
        """
        Retrieve a cached response.

        Args:
            cache_key: Cache key for the response

        Returns:
            Cached response text or None if not found
        """
        if not self.enabled or not self.redis_client:
            return None

        try:
            cached_data = await self.redis_client.get(cache_key)
            if cached_data:
                data = json.loads(cached_data)
                response = data.get('response')

                # Update access time for LRU-style eviction
                await self.redis_client.expire(cache_key, self.default_ttl)

                logger.debug(f"Cache hit for key: {cache_key[:16]}...")
                return response
        except Exception as e:
            logger.warning(f"Cache retrieval error: {e}")

        return None

    async def cache_response(self, cache_key: str, response: str, ttl: Optional[int] = None):
        """
        Cache a response.

        Args:
            cache_key: Cache key for the response
            response: Response text to cache
            ttl: Time-to-live in seconds (uses default if None)
        """
        if not self.enabled or not self.redis_client:
            return

        ttl = ttl or self.default_ttl

        try:
            cache_data = {
                'response': response,
                'cached_at': time.time(),
                'ttl': ttl
            }

            await self.redis_client.setex(cache_key, ttl, json.dumps(cache_data))
            logger.debug(f"Cached response for key: {cache_key[:16]}...")
        except Exception as e:
            logger.warning(f"Cache storage error: {e}")

    async def get_cached_response_async(self, cache_key: str) -> Optional[str]:
        """Async version of get_cached_response for compatibility."""
        return await self.get_cached_response(cache_key)

    async def cache_response_async(self, cache_key: str, response: str, ttl: Optional[int] = None):
        """Async version of cache_response for compatibility."""
        return await self.cache_response(cache_key, response, ttl)

    def generate_cache_key(self, prompt: str, provider: str, model: str = None,
                          kwargs: Optional[Dict[str, Any]] = None) -> str:
        """
        Generate a cache key from request parameters.

        Args:
            prompt: The input prompt
            provider: Provider name
            model: Model name
            kwargs: Additional parameters

        Returns:
            Cache key string
        """
        key_data = {
            'prompt': prompt.strip(),
            'provider': provider,
            'model': model or 'default',
            'kwargs': json.dumps(kwargs or {}, sort_keys=True)
        }

        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_string.encode()).hexdigest()

    async def clear_cache(self, pattern: str = "*"):
        """
        Clear cache entries matching a pattern.

        Args:
            pattern: Redis key pattern to match
        """
        if not self.enabled or not self.redis_client:
            return

        try:
            keys = await self.redis_client.keys(pattern)
            if keys:
                await self.redis_client.delete(*keys)
                logger.info(f"Cleared {len(keys)} cache entries")
        except Exception as e:
            logger.warning(f"Cache clear error: {e}")

    async def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache statistics
        """
        if not self.enabled or not self.redis_client:
            return {'enabled': False}

        try:
            info = await self.redis_client.info()
            return {
                'enabled': True,
                'connected': True,
                'keys': info.get('db0', {}).get('keys', 0),
                'memory_used': info.get('memory', {}).get('used_memory_human', 'unknown'),
                'hit_rate': 'unknown'  # Would need additional tracking
            }
        except Exception as e:
            logger.warning(f"Failed to get cache stats: {e}")
            return {'enabled': True, 'connected': False, 'error': str(e)}

    async def close(self):
        """Close the cache connection."""
        if self.redis_client:
            await self.redis_client.close()
            logger.info("LLM cache connection closed")