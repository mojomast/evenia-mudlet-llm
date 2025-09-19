"""
LUA Script Manager for Evennia

This module provides a script class that integrates LUA scripting with Evennia's
script system, providing persistent state management and lifecycle control.
"""

import time
import logging
import weakref
from typing import Dict, Any, Optional, List
from evennia.typeclasses.scripts import DefaultScript
from evennia.utils import logger
from .runtime import LuaRuntimeManager, LuaRuntimeError, LuaSecurityError, LuaResourceLimitError, LuaTimeoutError

logger = logging.getLogger(__name__)


class LuaScriptManager(DefaultScript):
    """
    Evennia script that manages LUA execution for a session/player.

    Provides persistent state management, script lifecycle control,
    and integration with Evennia's event system.
    """

    def at_script_creation(self):
        """
        Called when the script is first created.
        Initialize persistent state and runtime manager.
        """
        self.db.lua_state = {}
        self.db.script_version = 1
        self.db.last_execution = None
        self.db.execution_count = 0
        self.db.error_count = 0
        self.db.enabled_modules = set()

        # Get game directory for module loading
        import os
        game_dir = os.path.dirname(os.path.dirname(os.path.dirname(self.__class__.__module__.replace('.', '/'))))
        if not game_dir or not os.path.isdir(game_dir):
            # Fallback to current working directory
            game_dir = os.getcwd()

        # Runtime manager for this script's sessions
        self.runtime_manager = LuaRuntimeManager(game_dir=game_dir)

        # Script metadata
        self.db.script_metadata = {
            'created_at': time.time(),
            'author': getattr(self, 'account', None),
            'description': 'LUA Script Manager'
        }

        logger.info(f"Created LUA Script Manager: {self.key}")

    def at_script_start(self):
        """
        Called when the script starts/restarts.
        Reinitialize runtime manager and restore state.
        """
        if not hasattr(self, 'runtime_manager'):
            import os
            game_dir = os.path.dirname(os.path.dirname(os.path.dirname(self.__class__.__module__.replace('.', '/'))))
            if not game_dir or not os.path.isdir(game_dir):
                game_dir = os.getcwd()
            self.runtime_manager = LuaRuntimeManager(game_dir=game_dir)

        # Start hot reloading if available
        self.runtime_manager.start_hot_reload()

        # Restore enabled modules
        enabled_modules = self.db.enabled_modules or set()
        self._load_enabled_modules(enabled_modules)

        logger.info(f"Started LUA Script Manager: {self.key}")

    def at_script_stop(self):
        """
        Called when the script stops.
        Clean up resources and persist state.
        """
        if hasattr(self, 'runtime_manager'):
            # Stop hot reloading
            self.runtime_manager.stop_hot_reload()

            # Clean up all runtimes for this script
            self._cleanup_all_runtimes()

        logger.info(f"Stopped LUA Script Manager: {self.key}")

    def at_script_delete(self):
        """
        Called when the script is deleted.
        Final cleanup.
        """
        self.at_script_stop()
        logger.info(f"Deleted LUA Script Manager: {self.key}")

    def execute_lua(self, script_code: str, session_id: str = None,
                   context: Optional[Dict[str, Any]] = None) -> Any:
        """
        Execute LUA code with proper error handling.

        Args:
            script_code: LUA script code to execute
            session_id: Session identifier (uses script key if None)
            context: Optional context variables to inject

        Returns:
            Result of script execution

        Raises:
            LuaRuntimeError: For script execution errors
            LuaSecurityError: For security violations
            LuaResourceLimitError: For resource limit violations
            LuaTimeoutError: For execution timeouts
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        try:
            # Execute script
            result = self.runtime_manager.execute_script(session_id, script_code, context)

            # Update statistics
            self.db.execution_count = (self.db.execution_count or 0) + 1
            self.db.last_execution = time.time()

            # Log successful execution
            logger.debug(f"LUA execution successful for {session_id}")

            return result

        except (LuaRuntimeError, LuaSecurityError, LuaResourceLimitError, LuaTimeoutError) as e:
            # Update error statistics
            self.db.error_count = (self.db.error_count or 0) + 1

            # Log error
            logger.error(f"LUA execution error for {session_id}: {e}")

            # Notify administrators if error rate is high
            self._check_error_rate()

            # Re-raise the exception
            raise

        except Exception as e:
            # Unexpected error
            self.db.error_count = (self.db.error_count or 0) + 1
            logger.error(f"Unexpected LUA error for {session_id}: {e}")
            raise LuaRuntimeError(f"Unexpected error: {e}")

    def load_module(self, module_name: str, session_id: str = None) -> bool:
        """
        Load a LUA module for the given session.

        Args:
            module_name: Name of the module to load
            session_id: Session identifier

        Returns:
            True if loaded successfully, False otherwise
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        try:
            # For now, just mark as enabled (module loading to be implemented)
            enabled_modules = self.db.enabled_modules or set()
            enabled_modules.add(module_name)
            self.db.enabled_modules = enabled_modules

            logger.info(f"Loaded LUA module '{module_name}' for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to load LUA module '{module_name}': {e}")
            return False

    def unload_module(self, module_name: str, session_id: str = None) -> bool:
        """
        Unload a LUA module for the given session.

        Args:
            module_name: Name of the module to unload
            session_id: Session identifier

        Returns:
            True if unloaded successfully, False otherwise
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        try:
            enabled_modules = self.db.enabled_modules or set()
            if module_name in enabled_modules:
                enabled_modules.remove(module_name)
                self.db.enabled_modules = enabled_modules

            logger.info(f"Unloaded LUA module '{module_name}' for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to unload LUA module '{module_name}': {e}")
            return False

    def get_lua_state(self, session_id: str = None) -> Dict[str, Any]:
        """
        Get the persistent LUA state for a session.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary of persistent state
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        state_key = f"state_{session_id}"
        return self.db.lua_state.get(state_key, {})

    def set_lua_state(self, session_id: str, state: Dict[str, Any]):
        """
        Set the persistent LUA state for a session.

        Args:
            session_id: Session identifier
            state: State dictionary to persist
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        state_key = f"state_{session_id}"
        current_state = self.db.lua_state or {}
        current_state[state_key] = state
        self.db.lua_state = current_state

        logger.debug(f"Updated LUA state for session {session_id}")

    def clear_lua_state(self, session_id: str = None):
        """
        Clear the persistent LUA state for a session.

        Args:
            session_id: Session identifier
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        state_key = f"state_{session_id}"
        current_state = self.db.lua_state or {}
        if state_key in current_state:
            del current_state[state_key]
            self.db.lua_state = current_state

        logger.info(f"Cleared LUA state for session {session_id}")

    def get_runtime_stats(self, session_id: str = None) -> Optional[Dict[str, Any]]:
        """
        Get runtime statistics for a session.

        Args:
            session_id: Session identifier

        Returns:
            Dictionary with runtime statistics
        """
        if session_id is None:
            session_id = f"script_{self.id}"

        return self.runtime_manager.get_runtime_stats(session_id)

    def cleanup_session(self, session_id: str):
        """
        Clean up resources for a specific session.

        Args:
            session_id: Session identifier
        """
        self.runtime_manager.cleanup_session(session_id)

        # Clear persistent state for the session
        self.clear_lua_state(session_id)

        # Remove from enabled modules if it was a session-specific module
        enabled_modules = self.db.enabled_modules or set()
        session_modules = {mod for mod in enabled_modules if mod.startswith(f"session_{session_id}")}
        enabled_modules -= session_modules
        self.db.enabled_modules = enabled_modules

        logger.info(f"Cleaned up session {session_id}")

    def get_script_info(self) -> Dict[str, Any]:
        """
        Get comprehensive information about this script.

        Returns:
            Dictionary with script information
        """
        return {
            'id': self.id,
            'key': self.key,
            'version': self.db.script_version,
            'execution_count': self.db.execution_count or 0,
            'error_count': self.db.error_count or 0,
            'last_execution': self.db.last_execution,
            'enabled_modules': list(self.db.enabled_modules or set()),
            'metadata': self.db.script_metadata or {},
            'active_sessions': len(self.runtime_manager._runtimes) if hasattr(self.runtime_manager, '_runtimes') else 0
        }

    def _load_enabled_modules(self, enabled_modules: set):
        """Load previously enabled modules."""
        for module in enabled_modules:
            try:
                # Reload module (implementation depends on module system)
                logger.debug(f"Reloading module: {module}")
            except Exception as e:
                logger.error(f"Failed to reload module {module}: {e}")

    def _cleanup_all_runtimes(self):
        """Clean up all runtimes managed by this script."""
        if hasattr(self.runtime_manager, '_runtimes'):
            session_ids = list(self.runtime_manager._runtimes.keys())
            for session_id in session_ids:
                self.runtime_manager.cleanup_session(session_id)

    def _check_error_rate(self):
        """Check error rate and notify administrators if too high."""
        execution_count = self.db.execution_count or 0
        error_count = self.db.error_count or 0

        if execution_count > 10:  # Only check after minimum executions
            error_rate = error_count / execution_count
            if error_rate > 0.5:  # More than 50% errors
                logger.warning(f"High error rate ({error_rate:.1%}) in LUA Script Manager {self.key}")

                # In a real implementation, this could send admin notifications
                # For now, just log it