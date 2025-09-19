"""
Hot-Reloading System for LUA Modules

Provides file system monitoring and automatic reloading of LUA modules during development.
"""

import os
import time
import threading
import logging
from typing import Dict, Set, Callable, Optional, List
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from .module_loader import LuaModuleLoader, LuaModule

logger = logging.getLogger(__name__)


class LuaFileChangeHandler(FileSystemEventHandler):
    """File system event handler for LUA file changes."""

    def __init__(self, hot_reloader: 'HotReloader'):
        self.hot_reloader = hot_reloader

    def on_modified(self, event):
        """Handle file modification events."""
        if event.is_directory:
            return

        if event.src_path.endswith('.lua'):
            self.hot_reloader.handle_file_change(event.src_path, 'modified')

    def on_created(self, event):
        """Handle file creation events."""
        if event.is_directory:
            return

        if event.src_path.endswith('.lua'):
            self.hot_reloader.handle_file_change(event.src_path, 'created')

    def on_deleted(self, event):
        """Handle file deletion events."""
        if event.is_directory:
            return

        if event.src_path.endswith('.lua'):
            self.hot_reloader.handle_file_change(event.src_path, 'deleted')

    def on_moved(self, event):
        """Handle file move/rename events."""
        if event.is_directory:
            return

        if event.src_path.endswith('.lua'):
            self.hot_reloader.handle_file_change(event.src_path, 'deleted')
        if event.dest_path.endswith('.lua'):
            self.hot_reloader.handle_file_change(event.dest_path, 'created')


class HotReloader:
    """
    Manages hot-reloading of LUA modules with dependency tracking.

    Monitors file system changes and automatically reloads modules and their
    dependencies when files are modified.
    """

    def __init__(self, module_loader: LuaModuleLoader, game_dir: str,
                 reload_delay: float = 0.5, enable_confirmation: bool = False):
        """
        Initialize the hot reloader.

        Args:
            module_loader: Instance of LuaModuleLoader
            game_dir: Path to game directory
            reload_delay: Delay before reloading after file change (seconds)
            enable_confirmation: Require user confirmation before reload
        """
        self.module_loader = module_loader
        self.game_dir = Path(game_dir)
        self.reload_delay = reload_delay
        self.enable_confirmation = enable_confirmation

        # File monitoring
        self.observer = Observer()
        self.event_handler = LuaFileChangeHandler(self)

        # Reload state
        self.pending_changes: Dict[str, str] = {}  # file_path -> change_type
        self.reload_timer: Optional[threading.Timer] = None
        self.is_reloading = False

        # Callbacks
        self.reload_callbacks: List[Callable[[str, Set[str]], None]] = []

        # Lock for thread safety
        self.lock = threading.RLock()

        # Watch directories
        self._setup_watches()

    def start(self):
        """Start file system monitoring."""
        self.observer.start()
        logger.info("LUA hot-reloading started - monitoring for file changes")

    def stop(self):
        """Stop file system monitoring."""
        if self.reload_timer:
            self.reload_timer.cancel()
        self.observer.stop()
        self.observer.join()
        logger.info("LUA hot-reloading stopped")

    def add_reload_callback(self, callback: Callable[[str, Set[str]], None]):
        """
        Add callback to be called when modules are reloaded.

        Args:
            callback: Function taking (module_name, affected_modules) parameters
        """
        self.reload_callbacks.append(callback)

    def handle_file_change(self, file_path: str, change_type: str):
        """
        Handle a file system change event.

        Args:
            file_path: Path to changed file
            change_type: Type of change ('modified', 'created', 'deleted')
        """
        with self.lock:
            self.pending_changes[file_path] = change_type

            # Cancel any pending reload
            if self.reload_timer:
                self.reload_timer.cancel()

            # Schedule new reload with delay to batch rapid changes
            self.reload_timer = threading.Timer(self.reload_delay, self._perform_reload)
            self.reload_timer.start()

    def _perform_reload(self):
        """Perform the actual reload operation."""
        if self.is_reloading:
            return

        with self.lock:
            if not self.pending_changes:
                return

            self.is_reloading = True

            try:
                # Process all pending changes
                changed_files = self.pending_changes.copy()
                self.pending_changes.clear()

                # Group changes by type for logging
                modified = [f for f, t in changed_files.items() if t == 'modified']
                created = [f for f, t in changed_files.items() if t == 'created']
                deleted = [f for f, t in changed_files.items() if t == 'deleted']

                logger.info("Processing LUA file changes...")
                if modified:
                    logger.info(f"Modified: {modified}")
                if created:
                    logger.info(f"Created: {created}")
                if deleted:
                    logger.info(f"Deleted: {deleted}")

                # Perform syntax checking first
                syntax_errors = self._check_syntax(changed_files)
                if syntax_errors:
                    logger.error("Syntax errors found, aborting reload:")
                    for error in syntax_errors:
                        logger.error(f"  {error}")
                    self.is_reloading = False
                    return

                # If confirmation is enabled, ask user
                if self.enable_confirmation:
                    if not self._confirm_reload(changed_files):
                        logger.info("Reload cancelled by user")
                        self.is_reloading = False
                        return

                # Perform the reload
                reloaded_modules = self._reload_modules(changed_files)

                # Clear caches to force fresh loading
                self.module_loader.clear_cache()

                # Notify callbacks
                for callback in self.reload_callbacks:
                    try:
                        callback("hot_reload", reloaded_modules)
                    except Exception as e:
                        logger.error(f"Error in reload callback: {e}")

                logger.info(f"Successfully reloaded {len(reloaded_modules)} modules")

            except Exception as e:
                logger.error(f"Error during hot reload: {e}")
            finally:
                self.is_reloading = False

    def _check_syntax(self, changed_files: Dict[str, str]) -> List[str]:
        """
        Check syntax of changed LUA files.

        Args:
            changed_files: Dictionary of file_path -> change_type

        Returns:
            List of syntax error messages
        """
        errors = []

        for file_path, change_type in changed_files.items():
            if change_type == 'deleted':
                continue  # Skip deleted files

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                # Basic syntax check by attempting to compile with lupa
                from lupa import LuaRuntime
                runtime = LuaRuntime()

                # Try to parse the content
                try:
                    runtime.compile(content)
                except Exception as e:
                    errors.append(f"{file_path}: {str(e)}")

            except IOError as e:
                errors.append(f"{file_path}: Failed to read file - {e}")

        return errors

    def _confirm_reload(self, changed_files: Dict[str, str]) -> bool:
        """
        Ask user for confirmation before reloading.

        Args:
            changed_files: Dictionary of file_path -> change_type

        Returns:
            True if user confirms, False otherwise
        """
        print("\n--- LUA Hot Reload ---")
        for file_path, change_type in changed_files.items():
            print(f"  {change_type.upper()}: {os.path.relpath(file_path, self.game_dir)}")

        # Calculate affected modules
        affected_modules = self._calculate_affected_modules(changed_files)
        if affected_modules:
            print(f"  Affected modules: {', '.join(sorted(affected_modules))}")

        try:
            response = input("Reload these changes? [Y/n]: ").strip().lower()
            return response in ('', 'y', 'yes')
        except KeyboardInterrupt:
            return False

    def _reload_modules(self, changed_files: Dict[str, str]) -> Set[str]:
        """
        Reload modules affected by file changes.

        Args:
            changed_files: Dictionary of file_path -> change_type

        Returns:
            Set of reloaded module names
        """
        affected_modules = self._calculate_affected_modules(changed_files)
        reloaded = set()

        for module_name in sorted(affected_modules):
            try:
                # Force reload by clearing loaded state
                if module_name in self.module_loader.loaded_modules:
                    self.module_loader.loaded_modules[module_name].loaded = False

                # Reload the module
                module = self.module_loader.load_module(module_name, refresh=True)
                reloaded.add(module_name)

                logger.debug(f"Reloaded module: {module_name}")

            except Exception as e:
                logger.error(f"Failed to reload module '{module_name}': {e}")

        return reloaded

    def _calculate_affected_modules(self, changed_files: Dict[str, str]) -> Set[str]:
        """
        Calculate which modules are affected by file changes.

        Args:
            changed_files: Dictionary of file_path -> change_type

        Returns:
            Set of affected module names
        """
        affected = set()

        # Get all available modules
        available_modules = self.module_loader.get_available_modules()

        # Map file paths to module names
        file_to_module = {meta.file_path: name for name, meta in available_modules.items()}

        # Direct changes
        for file_path in changed_files.keys():
            if file_path in file_to_module:
                affected.add(file_to_module[file_path])

        # Find reverse dependencies (modules that depend on changed modules)
        reverse_deps = self._build_reverse_dependencies(available_modules)

        # Add cascade dependencies
        to_check = affected.copy()
        while to_check:
            module_name = to_check.pop()
            if module_name in reverse_deps:
                for dependent in reverse_deps[module_name]:
                    if dependent not in affected:
                        affected.add(dependent)
                        to_check.add(dependent)

        return affected

    def _build_reverse_dependencies(self, available_modules: Dict[str, any]) -> Dict[str, Set[str]]:
        """
        Build reverse dependency map (who depends on whom).

        Args:
            available_modules: Dictionary of module_name -> metadata

        Returns:
            Dictionary mapping module_name -> set of modules that depend on it
        """
        reverse_deps = {}

        for module_name, metadata in available_modules.items():
            for dep_name in metadata.dependencies.keys():
                if dep_name not in reverse_deps:
                    reverse_deps[dep_name] = set()
                reverse_deps[dep_name].add(module_name)

        return reverse_deps

    def _setup_watches(self):
        """Set up file system watches for LUA directories."""
        watch_paths = [
            self.game_dir / 'lua',
            self.game_dir / 'lua' / 'modules',
            self.game_dir / 'lua' / 'shared',
            self.game_dir / 'lua' / 'user',
            self.game_dir / 'lua' / 'mudlet'
        ]

        for watch_path in watch_paths:
            if watch_path.exists():
                self.observer.schedule(self.event_handler, str(watch_path), recursive=True)
                logger.debug(f"Watching directory: {watch_path}")
            else:
                logger.debug(f"Directory not found, skipping watch: {watch_path}")

    def force_reload(self, module_name: str = None):
        """
        Force reload of a specific module or all modules.

        Args:
            module_name: Name of module to reload, or None for all
        """
        try:
            if module_name:
                # Clear loaded state for specific module
                if module_name in self.module_loader.loaded_modules:
                    self.module_loader.loaded_modules[module_name].loaded = False
                self.module_loader.load_module(module_name, refresh=True)
                logger.info(f"Force reloaded module: {module_name}")
            else:
                # Clear all caches and reload on next access
                self.module_loader.clear_cache()
                self.module_loader.loaded_modules.clear()
                logger.info("Force cleared all module caches")
        except Exception as e:
            logger.error(f"Error during force reload: {e}")

    def get_status(self) -> Dict[str, any]:
        """Get current status of the hot reloader."""
        return {
            'monitoring': self.observer.is_alive(),
            'pending_changes': len(self.pending_changes),
            'reloading': self.is_reloading,
            'confirmation_enabled': self.enable_confirmation,
            'reload_delay': self.reload_delay
        }