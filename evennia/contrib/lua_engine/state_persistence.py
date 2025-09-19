"""
LUA State Persistence System

This module provides serialization and persistence for LUA state,
including tables, functions, and versioning for script updates.
"""

import json
import pickle
import time
import logging
import hashlib
from typing import Dict, Any, Optional, Tuple, List
from lupa import LuaRuntime, LuaTable, LuaError
import evennia

logger = logging.getLogger(__name__)


class LuaStateSerializationError(Exception):
    """Custom exception for state serialization errors"""
    pass


class LuaStateVersionError(Exception):
    """Custom exception for state version mismatches"""
    pass


class LuaStatePersistence:
    """
    Handles serialization and persistence of LUA state.

    Supports versioning, migration, and cleanup for LUA tables and functions.
    """

    CURRENT_VERSION = "1.0.0"

    def __init__(self):
        self.runtime = LuaRuntime()
        self._setup_serialization_helpers()

    def serialize_state(self, lua_table: LuaTable, version: str = None) -> str:
        """
        Serialize a LUA table to a string representation.

        Args:
            lua_table: LUA table to serialize
            version: State version (defaults to current)

        Returns:
            JSON string containing serialized state
        """
        if version is None:
            version = self.CURRENT_VERSION

        try:
            # Use LUA to convert table to JSON-like structure
            serialize_func = self.runtime.globals()['serialize_table']
            result = serialize_func(lua_table)

            # Create metadata
            metadata = {
                'version': version,
                'timestamp': time.time(),
                'checksum': self._calculate_checksum(str(result))
            }

            # Combine metadata and data
            state_data = {
                'metadata': metadata,
                'data': result
            }

            return json.dumps(state_data, indent=2)

        except Exception as e:
            raise LuaStateSerializationError(f"Failed to serialize LUA state: {e}")

    def deserialize_state(self, state_json: str, target_version: str = None) -> LuaTable:
        """
        Deserialize a string back to a LUA table.

        Args:
            state_json: JSON string containing serialized state
            target_version: Target version (defaults to current)

        Returns:
            LUA table reconstructed from state

        Raises:
            LuaStateVersionError: If version migration fails
        """
        if target_version is None:
            target_version = self.CURRENT_VERSION

        try:
            # Parse JSON
            state_data = json.loads(state_json)
            metadata = state_data.get('metadata', {})
            data = state_data.get('data', {})

            # Check version and migrate if needed
            source_version = metadata.get('version', '0.0.0')
            if source_version != target_version:
                data = self._migrate_state(data, source_version, target_version)

            # Verify checksum if available
            if 'checksum' in metadata:
                expected_checksum = metadata['checksum']
                actual_checksum = self._calculate_checksum(str(data))
                if expected_checksum != actual_checksum:
                    logger.warning("State checksum mismatch - data may be corrupted")

            # Use LUA to reconstruct table
            deserialize_func = self.runtime.globals()['deserialize_table']
            return deserialize_func(data)

        except json.JSONDecodeError as e:
            raise LuaStateSerializationError(f"Invalid JSON in state data: {e}")
        except Exception as e:
            raise LuaStateSerializationError(f"Failed to deserialize LUA state: {e}")

    def persist_state(self, state_id: str, lua_table: LuaTable,
                     storage_backend: Optional[Any] = None) -> bool:
        """
        Persist LUA state using the configured storage backend.

        Args:
            state_id: Unique identifier for the state
            lua_table: LUA table to persist
            storage_backend: Storage backend (defaults to Evennia db)

        Returns:
            True if persisted successfully
        """
        try:
            serialized = self.serialize_state(lua_table)

            if storage_backend is None:
                # Use Evennia's storage system
                self._store_in_evennia(state_id, serialized)
            else:
                # Use custom backend
                storage_backend.store(state_id, serialized)

            logger.debug(f"Persisted LUA state: {state_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to persist LUA state {state_id}: {e}")
            return False

    def load_state(self, state_id: str, storage_backend: Optional[Any] = None) -> Optional[LuaTable]:
        """
        Load persisted LUA state.

        Args:
            state_id: Unique identifier for the state
            storage_backend: Storage backend (defaults to Evennia db)

        Returns:
            LUA table if found and loaded successfully, None otherwise
        """
        try:
            if storage_backend is None:
                # Use Evennia's storage system
                serialized = self._load_from_evennia(state_id)
            else:
                # Use custom backend
                serialized = storage_backend.load(state_id)

            if serialized is None:
                return None

            return self.deserialize_state(serialized)

        except Exception as e:
            logger.error(f"Failed to load LUA state {state_id}: {e}")
            return None

    def cleanup_old_states(self, max_age_days: int = 30,
                          storage_backend: Optional[Any] = None) -> int:
        """
        Clean up old persisted states.

        Args:
            max_age_days: Maximum age in days for states to keep
            storage_backend: Storage backend (defaults to Evennia db)

        Returns:
            Number of states cleaned up
        """
        try:
            cutoff_time = time.time() - (max_age_days * 24 * 60 * 60)
            cleaned_count = 0

            if storage_backend is None:
                # Use Evennia's storage system
                cleaned_count = self._cleanup_evennia_states(cutoff_time)
            else:
                # Use custom backend
                cleaned_count = storage_backend.cleanup_old(cutoff_time)

            logger.info(f"Cleaned up {cleaned_count} old LUA states")
            return cleaned_count

        except Exception as e:
            logger.error(f"Failed to cleanup old states: {e}")
            return 0

    def get_state_info(self, state_id: str,
                      storage_backend: Optional[Any] = None) -> Optional[Dict[str, Any]]:
        """
        Get information about a persisted state without loading it.

        Args:
            state_id: Unique identifier for the state
            storage_backend: Storage backend (defaults to Evennia db)

        Returns:
            Dictionary with state metadata, or None if not found
        """
        try:
            if storage_backend is None:
                # Use Evennia's storage system
                state_json = self._load_from_evennia(state_id)
            else:
                # Use custom backend
                state_json = storage_backend.load(state_id)

            if state_json is None:
                return None

            state_data = json.loads(state_json)
            metadata = state_data.get('metadata', {})

            return {
                'id': state_id,
                'version': metadata.get('version'),
                'timestamp': metadata.get('timestamp'),
                'size_bytes': len(state_json),
                'checksum': metadata.get('checksum')
            }

        except Exception as e:
            logger.error(f"Failed to get state info for {state_id}: {e}")
            return None

    def _setup_serialization_helpers(self):
        """Setup LUA helper functions for serialization."""
        lua_code = '''
            function serialize_table(tbl)
                local result = {}
                for k, v in pairs(tbl) do
                    if type(v) == "table" then
                        result[k] = serialize_table(v)
                    elseif type(v) == "function" then
                        -- Functions can't be serialized directly
                        result[k] = "__FUNCTION__"
                    elseif type(v) == "userdata" or type(v) == "thread" then
                        -- Skip complex types
                        result[k] = "__UNSERIALIZABLE__"
                    else
                        result[k] = v
                    end
                end
                return result
            end

            function deserialize_table(data)
                local result = {}
                for k, v in pairs(data) do
                    if type(v) == "table" then
                        result[k] = deserialize_table(v)
                    else
                        result[k] = v
                    end
                end
                return result
            end
        '''

        self.runtime.execute(lua_code)

    def _migrate_state(self, data: Dict[str, Any], from_version: str,
                      to_version: str) -> Dict[str, Any]:
        """
        Migrate state data between versions.

        Args:
            data: State data to migrate
            from_version: Source version
            to_version: Target version

        Returns:
            Migrated state data

        Raises:
            LuaStateVersionError: If migration fails
        """
        # For now, only support identical versions
        # In a real implementation, this would handle version upgrades
        if from_version != to_version:
            logger.warning(f"State version migration: {from_version} -> {to_version}")
            # Add migration logic here as needed

        return data

    def _calculate_checksum(self, data: str) -> str:
        """Calculate checksum for data integrity."""
        return hashlib.sha256(data.encode('utf-8')).hexdigest()

    def _store_in_evennia(self, state_id: str, serialized_data: str):
        """Store state in Evennia's database."""
        # Use Evennia's global storage or a dedicated model
        # For now, use a simple approach - in practice you'd want a proper model
        from evennia.utils.db import db_key_value_store

        key = f"lua_state_{state_id}"
        db_key_value_store[key] = serialized_data

    def _load_from_evennia(self, state_id: str) -> Optional[str]:
        """Load state from Evennia's database."""
        from evennia.utils.db import db_key_value_store

        key = f"lua_state_{state_id}"
        return db_key_value_store.get(key)

    def _cleanup_evennia_states(self, cutoff_time: float) -> int:
        """Clean up old states from Evennia's database."""
        from evennia.utils.db import db_key_value_store

        cleaned = 0
        keys_to_delete = []

        for key in db_key_value_store:
            if key.startswith('lua_state_'):
                try:
                    state_json = db_key_value_store[key]
                    state_data = json.loads(state_json)
                    timestamp = state_data.get('metadata', {}).get('timestamp', 0)

                    if timestamp < cutoff_time:
                        keys_to_delete.append(key)
                except:
                    # If we can't parse it, consider it for cleanup
                    keys_to_delete.append(key)

        for key in keys_to_delete:
            del db_key_value_store[key]
            cleaned += 1

        return cleaned


class LuaStateManager:
    """
    High-level manager for LUA state persistence with monitoring and cleanup.
    """

    def __init__(self):
        self.persistence = LuaStatePersistence()
        self._state_cache = {}  # Simple cache
        self._last_cleanup = time.time()

    def save_session_state(self, session_id: str, lua_runtime: LuaRuntime,
                          auto_cleanup: bool = True) -> bool:
        """
        Save the current state of a LUA runtime session.

        Args:
            session_id: Session identifier
            lua_runtime: LUA runtime to save state from
            auto_cleanup: Whether to perform periodic cleanup

        Returns:
            True if saved successfully
        """
        try:
            # Get global table from runtime
            global_table = lua_runtime.globals()

            # Persist the state
            success = self.persistence.persist_state(session_id, global_table)

            if success:
                # Update cache
                self._state_cache[session_id] = time.time()

                # Periodic cleanup
                if auto_cleanup and time.time() - self._last_cleanup > 3600:  # 1 hour
                    self.persistence.cleanup_old_states()
                    self._last_cleanup = time.time()

            return success

        except Exception as e:
            logger.error(f"Failed to save session state {session_id}: {e}")
            return False

    def load_session_state(self, session_id: str, lua_runtime: LuaRuntime) -> bool:
        """
        Load a saved state into a LUA runtime session.

        Args:
            session_id: Session identifier
            lua_runtime: LUA runtime to load state into

        Returns:
            True if loaded successfully
        """
        try:
            # Load the state
            state_table = self.persistence.load_state(session_id)

            if state_table is None:
                return False

            # Merge into runtime globals
            globals_table = lua_runtime.globals()
            for key, value in state_table.items():
                globals_table[key] = value

            logger.debug(f"Loaded session state {session_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to load session state {session_id}: {e}")
            return False

    def get_monitoring_stats(self) -> Dict[str, Any]:
        """
        Get monitoring statistics for the state persistence system.

        Returns:
            Dictionary with monitoring data
        """
        return {
            'cached_states': len(self._state_cache),
            'last_cleanup': self._last_cleanup,
            'persistence_backend': 'evennia_db'
        }