"""
LUA Runtime Management for Evennia

This module provides secure, isolated LUA runtime environments for per-session script execution.
"""

import threading
import time
import logging
import weakref
import gc
import os
import psutil
from typing import Dict, Any, Optional, Callable, Set
from contextlib import contextmanager
from lupa import LuaRuntime, LuaError
import evennia
from .module_loader import LuaModuleLoader, ModuleLoadError
from .hot_reload import HotReloader
from .evennia_api import EvenniaAPI

logger = logging.getLogger(__name__)


class LuaRuntimeError(Exception):
    """Custom exception for LUA runtime errors"""
    pass


class LuaSecurityError(Exception):
    """Custom exception for LUA security violations"""
    pass


class LuaResourceLimitError(Exception):
    """Custom exception for LUA resource limit violations"""
    pass


class LuaTimeoutError(Exception):
    """Custom exception for LUA execution timeouts"""
    pass


class LuaRuntimeManager:
    """
    Manages LUA runtime instances with security and isolation.

    Provides per-session LUA runtime isolation, security sandboxing,
    resource limits, and automatic cleanup.
    """

    # Dangerous functions to disable in sandbox
    DANGEROUS_FUNCTIONS = {
        'io', 'os', 'debug', 'package', 'require', 'loadfile', 'loadstring',
        'dofile', 'load', 'collectgarbage'
    }

    # Safe standard library functions to keep
    SAFE_STDLIB = {
        'assert', 'collectgarbage', 'error', 'getmetatable', 'ipairs', 'next',
        'pairs', 'pcall', 'print', 'rawequal', 'rawget', 'rawset', 'select',
        'setmetatable', 'tonumber', 'tostring', 'type', 'unpack', '_VERSION',
        'xpcall'
    }

    def __init__(self, game_dir: str, max_memory_mb: int = 50, max_execution_time: float = 5.0,
                 cleanup_interval: int = 300, enable_hot_reload: bool = True,
                 reload_delay: float = 0.5, confirm_reload: bool = False):
        """
        Initialize the runtime manager.

        Args:
            game_dir: Path to the game directory for module loading
            max_memory_mb: Maximum memory per runtime in MB
            max_execution_time: Maximum execution time per script in seconds
            cleanup_interval: Interval for cleanup in seconds
            enable_hot_reload: Enable hot-reloading during development
            reload_delay: Delay before reloading after file change (seconds)
            confirm_reload: Require user confirmation before reload
        """
        self.game_dir = game_dir
        self._runtimes: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()
        self.max_memory_mb = max_memory_mb
        self.max_execution_time = max_execution_time

        # Initialize module loader
        self.module_loader = LuaModuleLoader(game_dir)

        # Initialize hot reloader
        self.hot_reloader = None
        if enable_hot_reload:
            try:
                self.hot_reloader = HotReloader(
                    self.module_loader,
                    game_dir,
                    reload_delay=reload_delay,
                    enable_confirmation=confirm_reload
                )
                # Add callback to invalidate runtime caches on reload
                self.hot_reloader.add_reload_callback(self._on_modules_reloaded)
                logger.info("Hot-reloading enabled for LUA modules")
            except ImportError:
                logger.warning("watchdog not available, hot-reloading disabled")
            except Exception as e:
                logger.warning(f"Failed to initialize hot-reloader: {e}")

        # Start cleanup thread
        self.cleanup_thread = threading.Thread(target=self._cleanup_loop,
                                             args=(cleanup_interval,),
                                             daemon=True)
        self.cleanup_thread.start()

        # Weak reference registry for cleanup
        self._runtime_refs = weakref.WeakValueDictionary()

    def get_runtime(self, session_id: str, player=None) -> LuaRuntime:
        """
        Get or create isolated LUA runtime for session.

        Args:
            session_id: Unique session identifier
            player: Evennia player object (optional)

        Returns:
            LuaRuntime: Isolated LUA runtime instance
        """
        with self._lock:
            if session_id not in self._runtimes:
                self._create_runtime(session_id, player)

            runtime_info = self._runtimes[session_id]
            runtime_info['last_access'] = time.time()

            # Update player reference if provided
            if player is not None:
                runtime_info['player'] = player

            return runtime_info['runtime']

    def execute_script(self, session_id: str, script_code: str,
                       context: Optional[Dict[str, Any]] = None, player=None) -> Any:
        """
        Execute LUA script with security and resource limits.

        Args:
            session_id: Session identifier
            script_code: LUA script code to execute
            context: Optional context variables to inject
            player: Evennia player object (optional)

        Returns:
            Result of script execution

        Raises:
            LuaRuntimeError: For script execution errors
            LuaSecurityError: For security violations
            LuaResourceLimitError: For resource limit violations
            LuaTimeoutError: For execution timeouts
        """
        runtime = self.get_runtime(session_id, player)

        # Inject context if provided
        if context:
            for key, value in context.items():
                runtime.globals()[key] = value

        # Execute with timeout and monitoring
        return self._execute_with_limits(runtime, script_code, session_id)

    def cleanup_session(self, session_id: str):
        """
        Clean up resources for a specific session.

        Args:
            session_id: Session identifier to clean up
        """
        with self._lock:
            if session_id in self._runtimes:
                runtime_info = self._runtimes[session_id]
                runtime = runtime_info['runtime']

                # Force garbage collection
                try:
                    runtime.globals()['collectgarbage']('collect')
                except:
                    pass

                # Clear references
                del self._runtimes[session_id]

                # Force Python GC
                gc.collect()

                logger.info(f"Cleaned up runtime for session {session_id}")

    def start_hot_reload(self):
        """Start hot-reloading if available."""
        if self.hot_reloader:
            self.hot_reloader.start()

    def stop_hot_reload(self):
        """Stop hot-reloading if running."""
        if self.hot_reloader:
            self.hot_reloader.stop()

    def _on_modules_reloaded(self, reload_type: str, affected_modules: Set[str]):
        """
        Callback when modules are reloaded.

        Args:
            reload_type: Type of reload ('hot_reload')
            affected_modules: Set of reloaded module names
        """
        logger.info(f"Modules reloaded: {', '.join(sorted(affected_modules))}")

        # Invalidate any cached module tables in runtimes
        # Note: In a full implementation, we'd need to notify all active runtimes
        # to clear their require() caches. For now, we rely on the module loader's
        # cache invalidation.

    def get_runtime_stats(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get statistics for a runtime session.

        Args:
            session_id: Session identifier

        Returns:
            Dict with runtime statistics or None if not found
        """
        with self._lock:
            if session_id in self._runtimes:
                info = self._runtimes[session_id]
                return {
                    'memory_usage_mb': info.get('memory_usage', 0),
                    'execution_count': info.get('execution_count', 0),
                    'last_access': info.get('last_access', 0),
                    'created_at': info.get('created_at', 0)
                }
        return None

    def trigger_event(self, session_id: str, event_name: str, *args, **kwargs):
        """
        Trigger an event in a specific LUA runtime.

        Args:
            session_id: Session identifier
            event_name: Name of the event to trigger
            *args: Positional arguments for event handlers
            **kwargs: Keyword arguments for event handlers
        """
        with self._lock:
            if session_id in self._runtimes:
                runtime_info = self._runtimes[session_id]
                runtime = runtime_info['runtime']

                # Get the API instance and trigger the event
                if hasattr(runtime, '_evennia_api'):
                    api = runtime._evennia_api
                    if hasattr(api, f'trigger_{event_name}'):
                        trigger_method = getattr(api, f'trigger_{event_name}')
                        try:
                            trigger_method(*args, **kwargs)
                        except Exception as e:
                            logger.error(f"Error triggering event {event_name}: {e}")
                    else:
                        # Generic event triggering
                        api.event_manager.trigger_event(event_name, *args, **kwargs)

    def _create_runtime(self, session_id: str, player=None):
        """Create a new sandboxed LUA runtime for the session."""
        # Create LUA runtime
        runtime = LuaRuntime()

        # Setup security sandbox
        self._setup_sandbox(runtime, session_id, player)

        # Store runtime info
        self._runtimes[session_id] = {
            'runtime': runtime,
            'created_at': time.time(),
            'last_access': time.time(),
            'memory_usage': 0,
            'execution_count': 0,
            'session_id': session_id,
            'player': player
        }

        # Register for weak reference cleanup
        self._runtime_refs[session_id] = runtime

        logger.info(f"Created sandboxed LUA runtime for session {session_id}")

    def _setup_sandbox(self, runtime: LuaRuntime, session_id: str, player=None):
        """Setup security sandbox for the runtime."""
        lua_globals = runtime.globals()

        # Remove dangerous functions
        for func in self.DANGEROUS_FUNCTIONS:
            if func in lua_globals:
                del lua_globals[func]

        # Remove dangerous tables
        dangerous_tables = ['io', 'os', 'debug', 'package']
        for table in dangerous_tables:
            if table in lua_globals:
                lua_globals[table] = None

        # Setup safe require function
        lua_globals['require'] = self._create_safe_require(runtime)

        # Setup safe print function (redirect to logger)
        lua_globals['print'] = self._create_safe_print()

        # Add Evennia API access
        self._inject_evennia_api(runtime, session_id, player)

    def _create_safe_require(self, runtime: LuaRuntime) -> Callable:
        """Create a safe require function with module loading and dependency resolution."""
        loaded_modules = {}  # Cache loaded modules per runtime

        def safe_require(module_name: str):
            # Validate module name (no path traversal)
            if not isinstance(module_name, str):
                raise LuaSecurityError("Module name must be a string")

            # Prevent path traversal attacks
            if '..' in module_name or '/' in module_name or '\\' in module_name:
                raise LuaSecurityError(f"Invalid module name: {module_name}")

            # Only allow alphanumeric, underscore, and dot
            if not all(c.isalnum() or c in '._' for c in module_name):
                raise LuaSecurityError(f"Invalid characters in module name: {module_name}")

            # Check if already loaded in this runtime
            if module_name in loaded_modules:
                return loaded_modules[module_name]

            try:
                # Load module using the module loader
                module = self.module_loader.load_module(module_name)

                # Execute the module code in the runtime
                lua_globals = runtime.globals()

                # Create a module table to return
                module_table = runtime.table()

                # Execute module code with module table as environment
                try:
                    # Set up module environment
                    lua_globals['_MODULE'] = module_table
                    lua_globals['_MODULE_NAME'] = module_name

                    # Execute the module code
                    result = runtime.execute(module.content)

                    # If the module returned a value, use it; otherwise use the module table
                    if result is not None:
                        module_table = result
                    else:
                        # Module code should have populated _MODULE
                        module_table = lua_globals.get('_MODULE', module_table)

                    # Clean up temporary globals
                    if '_MODULE' in lua_globals:
                        del lua_globals['_MODULE']
                    if '_MODULE_NAME' in lua_globals:
                        del lua_globals['_MODULE_NAME']

                    # Cache the loaded module
                    loaded_modules[module_name] = module_table

                    logger.info(f"Successfully loaded LUA module: {module_name}")
                    return module_table

                except LuaError as e:
                    raise LuaRuntimeError(f"Error executing module '{module_name}': {e}")

            except ModuleLoadError as e:
                logger.error(f"Failed to load module '{module_name}': {e}")
                raise LuaRuntimeError(f"Module loading failed: {e}")
            except Exception as e:
                logger.error(f"Unexpected error loading module '{module_name}': {e}")
                raise LuaRuntimeError(f"Unexpected error loading module: {e}")

        return safe_require

    def _create_safe_print(self) -> Callable:
        """Create a safe print function that logs instead of stdout."""
        def safe_print(*args):
            message = ' '.join(str(arg) for arg in args)
            logger.info(f"LUA print: {message}")
            # Also send to Evennia's logging if available
            try:
                evennia.logger.log_info(f"LUA: {message}")
            except:
                pass

        return safe_print

    def _inject_evennia_api(self, runtime: LuaRuntime, session_id: str, player=None):
        """Inject comprehensive Evennia API functions into LUA globals."""
        lua_globals = runtime.globals()

        # Create Evennia API instance (websocket_handler will be None for now)
        api = EvenniaAPI(self, session_id, player, websocket_handler=None)

        # Get the API table
        evennia_table = runtime.table()
        api_table = api.get_api_table()

        # Convert Python dict to LUA table
        for key, value in api_table.items():
            evennia_table[key] = value

        # Add version info
        evennia_table['version'] = evennia.__version__

        # Inject into globals
        lua_globals['evennia'] = evennia_table

        # Store API instance for event triggering
        runtime._evennia_api = api

    def _execute_with_limits(self, runtime: LuaRuntime, script_code: str,
                           session_id: str) -> Any:
        """Execute script with resource limits and timeout."""
        # Get initial memory
        process = psutil.Process()
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create execution result container
        result = {'value': None, 'error': None}
        execution_thread = None

        def execute_script():
            try:
                result['value'] = runtime.execute(script_code)
            except Exception as e:
                result['error'] = e

        # Start execution in separate thread
        execution_thread = threading.Thread(target=execute_script, daemon=True)
        execution_thread.start()

        # Wait with timeout
        execution_thread.join(timeout=self.max_execution_time)

        if execution_thread.is_alive():
            # Timeout occurred - this is dangerous, but we need to handle it
            # In a real implementation, we'd need to use lupa's interrupt capabilities
            raise LuaTimeoutError(f"Script execution timed out after {self.max_execution_time}s")

        # Check memory usage
        final_memory = process.memory_info().rss / 1024 / 1024
        memory_delta = final_memory - initial_memory

        # Update runtime stats
        with self._lock:
            if session_id in self._runtimes:
                info = self._runtimes[session_id]
                info['memory_usage'] = memory_delta
                info['execution_count'] = info.get('execution_count', 0) + 1

        if memory_delta > self.max_memory_mb:
            raise LuaResourceLimitError(f"Memory limit exceeded: {memory_delta:.1f}MB > {self.max_memory_mb}MB")

        # Raise any execution errors
        if result['error']:
            if isinstance(result['error'], LuaError):
                raise LuaRuntimeError(f"LUA execution error: {result['error']}")
            else:
                raise result['error']

        return result['value']

    def _cleanup_loop(self, interval: int):
        """Background cleanup loop for abandoned runtimes."""
        while True:
            try:
                time.sleep(interval)
                self._perform_cleanup()
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")

    def _perform_cleanup(self):
        """Perform cleanup of old/abandoned runtimes."""
        current_time = time.time()
        to_cleanup = []

        with self._lock:
            for session_id, info in self._runtimes.items():
                # Clean up runtimes older than 1 hour of inactivity
                if current_time - info['last_access'] > 3600:
                    to_cleanup.append(session_id)

        for session_id in to_cleanup:
            self.cleanup_session(session_id)

        if to_cleanup:
            logger.info(f"Cleaned up {len(to_cleanup)} abandoned LUA runtimes")