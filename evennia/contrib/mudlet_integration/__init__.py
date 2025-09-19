"""
Mudlet Integration Package

This package provides Mudlet-compatible WebSocket protocol extensions,
GUI element management, trigger/alias synchronization, and GMCP support
for Evennia games. It enables seamless integration with Mudlet clients,
providing a rich, interactive gaming experience.
"""

from .websocket_handler import MudletWebSocketClient
from .gmcp_handler import GMCPHandler
from .signals import connect_signals

__version__ = "0.1.0"
__all__ = ["MudletWebSocketClient", "GMCPHandler", "connect_signals"]


def setup():
    """
    Initialize the Mudlet integration package.

    This function should be called during Evennia startup to set up
    signal handlers and prepare the Mudlet integration system.
    """
    connect_signals()