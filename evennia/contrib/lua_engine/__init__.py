"""
LUA Scripting Engine Package

This package provides a modular LUA scripting system for Evennia games,
enabling players to write and execute LUA scripts for automation,
custom interfaces, and game logic. It includes a secure sandbox environment,
hot-reloading capabilities, and integration with Evennia's event system.
"""

from .runtime import LuaRuntimeManager
from .script_manager import LuaScriptManager
from .module_loader import LuaModuleLoader, DependencyResolver
from .hot_reload import HotReloader
from .state_persistence import LuaStatePersistence
from .evennia_api import EvenniaAPI, LuaEventManager, LuaMessageManager

__version__ = "0.1.0"