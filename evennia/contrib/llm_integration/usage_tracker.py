"""
Usage Tracking and Cost Monitoring for LLM Integration

Tracks API usage, costs, and provides analytics for LLM operations.
"""

import time
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import threading

logger = logging.getLogger(__name__)


class UsageTracker:
    """
    Tracks LLM API usage, costs, and provides analytics.

    Monitors token usage, costs, and performance metrics across all providers.
    """

    def __init__(self):
        """Initialize the usage tracker."""
        self.usage_data = defaultdict(list)
        self.user_limits = {}
        self.provider_rates = {}
        self.lock = threading.RLock()

        # Default provider pricing (per 1K tokens)
        self._set_default_rates()

        logger.info("Usage tracker initialized")

    def _set_default_rates(self):
        """Set default pricing rates for providers."""
        self.provider_rates = {
            'openai': {
                'gpt-4': {'input': 0.03, 'output': 0.06},
                'gpt-4-turbo': {'input': 0.01, 'output': 0.03},
                'gpt-3.5-turbo': {'input': 0.0015, 'output': 0.002}
            },
            'anthropic': {
                'claude-3-opus': {'input': 0.015, 'output': 0.075},
                'claude-3-sonnet': {'input': 0.003, 'output': 0.015},
                'claude-3-haiku': {'input': 0.00025, 'output': 0.00125}
            },
            'local': {
                'default': {'input': 0.0, 'output': 0.0}  # No cost for local
            }
        }

    def track_request(self, user_id: str, provider: str, model: str,
                     prompt_tokens: int, completion_tokens: int,
                     cached: bool = False, **metadata):
        """
        Track an LLM API request.

        Args:
            user_id: Identifier for the user making the request
            provider: LLM provider name
            model: Model name used
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens
            cached: Whether response was from cache
            **metadata: Additional tracking metadata
        """
        with self.lock:
            request_data = {
                'timestamp': time.time(),
                'user_id': user_id,
                'provider': provider,
                'model': model,
                'prompt_tokens': prompt_tokens,
                'completion_tokens': completion_tokens,
                'cached': cached,
                'cost': self._calculate_cost(provider, model, prompt_tokens, completion_tokens),
                'metadata': metadata
            }

            self.usage_data[user_id].append(request_data)

            # Log the request
            logger.debug(f"Tracked request: {user_id} - {provider}/{model} - "
                        f"{prompt_tokens + completion_tokens} tokens - ${request_data['cost']:.4f}")

            # Clean old data periodically
            self._cleanup_old_data(user_id)

    def _calculate_cost(self, provider: str, model: str,
                       prompt_tokens: int, completion_tokens: int) -> float:
        """
        Calculate the cost of a request.

        Args:
            provider: Provider name
            model: Model name
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Cost in USD
        """
        rates = self.provider_rates.get(provider, {}).get(model)

        if not rates:
            # Try to find default rates for provider
            rates = self.provider_rates.get(provider, {}).get('default')

        if not rates:
            logger.warning(f"No pricing data for {provider}/{model}")
            return 0.0

        prompt_cost = (prompt_tokens / 1000) * rates['input']
        completion_cost = (completion_tokens / 1000) * rates['output']

        return prompt_cost + completion_cost

    def _cleanup_old_data(self, user_id: str, max_age_days: int = 30):
        """
        Clean up old usage data for a user.

        Args:
            user_id: User identifier
            max_age_days: Maximum age of data to keep
        """
        cutoff_time = time.time() - (max_age_days * 24 * 60 * 60)

        user_data = self.usage_data[user_id]
        self.usage_data[user_id] = [
            request for request in user_data
            if request['timestamp'] > cutoff_time
        ]

    def get_user_stats(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """
        Get usage statistics for a specific user.

        Args:
            user_id: User identifier
            days: Number of days to look back

        Returns:
            Dictionary with usage statistics
        """
        with self.lock:
            cutoff_time = time.time() - (days * 24 * 60 * 60)

            user_requests = [
                req for req in self.usage_data.get(user_id, [])
                if req['timestamp'] > cutoff_time
            ]

            if not user_requests:
                return self._empty_stats()

            # Calculate statistics
            total_requests = len(user_requests)
            total_tokens = sum(req['prompt_tokens'] + req['completion_tokens'] for req in user_requests)
            total_cost = sum(req['cost'] for req in user_requests)
            cached_requests = sum(1 for req in user_requests if req['cached'])
            cache_hit_rate = cached_requests / total_requests if total_requests > 0 else 0

            # Group by provider and model
            provider_stats = defaultdict(lambda: {'requests': 0, 'tokens': 0, 'cost': 0})
            for req in user_requests:
                key = f"{req['provider']}/{req['model']}"
                provider_stats[key]['requests'] += 1
                provider_stats[key]['tokens'] += req['prompt_tokens'] + req['completion_tokens']
                provider_stats[key]['cost'] += req['cost']

            return {
                'user_id': user_id,
                'period_days': days,
                'total_requests': total_requests,
                'total_tokens': total_tokens,
                'total_cost': round(total_cost, 4),
                'cache_hit_rate': round(cache_hit_rate, 3),
                'avg_cost_per_request': round(total_cost / total_requests, 4) if total_requests > 0 else 0,
                'provider_breakdown': dict(provider_stats),
                'last_request': max(req['timestamp'] for req in user_requests) if user_requests else None
            }

    def get_global_stats(self, days: int = 30) -> Dict[str, Any]:
        """
        Get global usage statistics across all users.

        Args:
            days: Number of days to look back

        Returns:
            Dictionary with global statistics
        """
        with self.lock:
            cutoff_time = time.time() - (days * 24 * 60 * 60)

            all_requests = []
            for user_requests in self.usage_data.values():
                all_requests.extend([
                    req for req in user_requests
                    if req['timestamp'] > cutoff_time
                ])

            if not all_requests:
                return self._empty_stats()

            # Calculate global statistics
            total_requests = len(all_requests)
            total_users = len(set(req['user_id'] for req in all_requests))
            total_tokens = sum(req['prompt_tokens'] + req['completion_tokens'] for req in all_requests)
            total_cost = sum(req['cost'] for req in all_requests)
            cached_requests = sum(1 for req in all_requests if req['cached'])

            # Provider breakdown
            provider_stats = defaultdict(lambda: {'requests': 0, 'tokens': 0, 'cost': 0})
            for req in all_requests:
                provider_stats[req['provider']]['requests'] += 1
                provider_stats[req['provider']]['tokens'] += req['prompt_tokens'] + req['completion_tokens']
                provider_stats[req['provider']]['cost'] += req['cost']

            return {
                'period_days': days,
                'total_users': total_users,
                'total_requests': total_requests,
                'total_tokens': total_tokens,
                'total_cost': round(total_cost, 4),
                'cache_hit_rate': round(cached_requests / total_requests, 3) if total_requests > 0 else 0,
                'avg_cost_per_request': round(total_cost / total_requests, 4) if total_requests > 0 else 0,
                'provider_breakdown': dict(provider_stats)
            }

    def _empty_stats(self) -> Dict[str, Any]:
        """Return empty statistics structure."""
        return {
            'total_requests': 0,
            'total_tokens': 0,
            'total_cost': 0.0,
            'cache_hit_rate': 0.0,
            'avg_cost_per_request': 0.0,
            'provider_breakdown': {}
        }

    def set_user_limits(self, user_id: str, limits: Dict[str, Any]):
        """
        Set usage limits for a user.

        Args:
            user_id: User identifier
            limits: Dictionary with limit settings
        """
        with self.lock:
            self.user_limits[user_id] = limits
            logger.info(f"Set limits for user {user_id}: {limits}")

    def check_user_limits(self, user_id: str) -> Dict[str, Any]:
        """
        Check if user is within their usage limits.

        Args:
            user_id: User identifier

        Returns:
            Dictionary with limit check results
        """
        with self.lock:
            limits = self.user_limits.get(user_id, {})
            if not limits:
                return {'within_limits': True, 'limits': {}}

            stats = self.get_user_stats(user_id, days=limits.get('period_days', 30))

            results = {
                'within_limits': True,
                'limits': limits,
                'current_usage': {
                    'requests': stats['total_requests'],
                    'tokens': stats['total_tokens'],
                    'cost': stats['total_cost']
                },
                'violations': []
            }

            # Check each limit
            if 'max_requests' in limits and stats['total_requests'] >= limits['max_requests']:
                results['within_limits'] = False
                results['violations'].append('max_requests')

            if 'max_tokens' in limits and stats['total_tokens'] >= limits['max_tokens']:
                results['within_limits'] = False
                results['violations'].append('max_tokens')

            if 'max_cost' in limits and stats['total_cost'] >= limits['max_cost']:
                results['within_limits'] = False
                results['violations'].append('max_cost')

            return results

    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive usage statistics."""
        return self.get_global_stats()

    def export_data(self, user_id: Optional[str] = None, format: str = 'json') -> str:
        """
        Export usage data.

        Args:
            user_id: Specific user to export (None for all users)
            format: Export format ('json' or 'csv')

        Returns:
            Exported data as string
        """
        with self.lock:
            if user_id:
                data = self.usage_data.get(user_id, [])
            else:
                data = []
                for user_requests in self.usage_data.values():
                    data.extend(user_requests)

            if format == 'json':
                import json
                return json.dumps(data, indent=2, default=str)
            elif format == 'csv':
                if not data:
                    return "No data to export"

                import csv
                import io
                output = io.StringIO()
                if data:
                    writer = csv.DictWriter(output, fieldnames=data[0].keys())
                    writer.writeheader()
                    for row in data:
                        # Convert nested dicts to strings for CSV
                        csv_row = {}
                        for key, value in row.items():
                            if isinstance(value, dict):
                                csv_row[key] = str(value)
                            else:
                                csv_row[key] = value
                        writer.writerow(csv_row)
                return output.getvalue()
            else:
                raise ValueError(f"Unsupported export format: {format}")

    def clear_data(self, user_id: Optional[str] = None, before_timestamp: Optional[float] = None):
        """
        Clear usage data.

        Args:
            user_id: Specific user to clear (None for all users)
            before_timestamp: Clear data before this timestamp (None for all data)
        """
        with self.lock:
            if user_id:
                if before_timestamp:
                    self.usage_data[user_id] = [
                        req for req in self.usage_data[user_id]
                        if req['timestamp'] >= before_timestamp
                    ]
                else:
                    self.usage_data[user_id] = []
                logger.info(f"Cleared data for user {user_id}")
            else:
                if before_timestamp:
                    for uid in self.usage_data:
                        self.usage_data[uid] = [
                            req for req in self.usage_data[uid]
                            if req['timestamp'] >= before_timestamp
                        ]
                else:
                    self.usage_data.clear()
                logger.info("Cleared all usage data")