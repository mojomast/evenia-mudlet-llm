"""
Evennia API for LUA Scripting

This module provides the LUA API functions that allow LUA scripts to interact
with Evennia game objects, systems, and events.
"""

import time
import logging
import asyncio
from typing import Dict, Any, Optional, List, Callable, Union
from weakref import WeakValueDictionary
import threading

from .mudlet_api import MudletAPI

logger = logging.getLogger(__name__)


class LuaEventManager:
    """Manages event binding and triggering for LUA scripts."""

    def __init__(self):
        self.event_handlers: Dict[str, List[Dict[str, Any]]] = {}
        self.timers: Dict[str, Dict[str, Any]] = {}
        self.timer_counter = 0
        self._lock = threading.RLock()

    def bind_event(self, event_name: str, handler_func: Callable, priority: int = 0) -> str:
        """Bind an event handler function to an event."""
        with self._lock:
            if event_name not in self.event_handlers:
                self.event_handlers[event_name] = []

            handler_id = f"{event_name}_{id(handler_func)}"
            handler_info = {
                'id': handler_id,
                'handler': handler_func,
                'priority': priority,
                'enabled': True
            }

            self.event_handlers[event_name].append(handler_info)
            # Sort by priority (higher priority first)
            self.event_handlers[event_name].sort(key=lambda x: x['priority'], reverse=True)

            logger.debug(f"Bound event handler {handler_id} for {event_name}")
            return handler_id

    def unbind_event(self, handler_id: str) -> bool:
        """Remove an event handler by ID."""
        with self._lock:
            for event_name, handlers in self.event_handlers.items():
                for i, handler in enumerate(handlers):
                    if handler['id'] == handler_id:
                        handlers.pop(i)
                        logger.debug(f"Unbound event handler {handler_id}")
                        return True
        return False

    def trigger_event(self, event_name: str, *args, **kwargs) -> List[Any]:
        """Trigger an event and call all bound handlers."""
        results = []
        with self._lock:
            handlers = self.event_handlers.get(event_name, [])
            for handler_info in handlers:
                if handler_info['enabled']:
                    try:
                        result = handler_info['handler'](*args, **kwargs)
                        results.append(result)
                    except Exception as e:
                        logger.error(f"Error in event handler {handler_info['id']}: {e}")
        return results

    def create_timer(self, delay: float, callback: Callable, repeats: int = 1, persistent: bool = False) -> str:
        """Create a timer that calls a callback after delay."""
        timer_id = f"timer_{self.timer_counter}"
        self.timer_counter += 1

        with self._lock:
            self.timers[timer_id] = {
                'id': timer_id,
                'callback': callback,
                'delay': delay,
                'repeats': repeats,
                'remaining': repeats,
                'persistent': persistent,
                'created_at': time.time(),
                'next_fire': time.time() + delay
            }

        # In a real implementation, you'd schedule this with Evennia's ticker system
        # For now, we'll use a simple thread
        def timer_thread():
            while True:
                with self._lock:
                    timer = self.timers.get(timer_id)
                    if not timer or timer['remaining'] <= 0:
                        break

                current_time = time.time()
                with self._lock:
                    timer = self.timers.get(timer_id)
                    if timer and current_time >= timer['next_fire']:
                        try:
                            timer['callback']()
                            timer['remaining'] -= 1
                            if timer['remaining'] > 0:
                                timer['next_fire'] = current_time + timer['delay']
                            else:
                                if timer_id in self.timers:
                                    del self.timers[timer_id]
                        except Exception as e:
                            logger.error(f"Error in timer callback {timer_id}: {e}")
                            if timer_id in self.timers:
                                del self.timers[timer_id]

                time.sleep(0.1)  # Small sleep to prevent busy waiting

        thread = threading.Thread(target=timer_thread, daemon=True)
        thread.start()

        logger.debug(f"Created timer {timer_id} with delay {delay}s")
        return timer_id

    def kill_timer(self, timer_id: str) -> bool:
        """Remove a timer."""
        with self._lock:
            if timer_id in self.timers:
                del self.timers[timer_id]
                logger.debug(f"Killed timer {timer_id}")
                return True
        return False


class LuaMessageManager:
    """Manages secure inter-script communication."""

    def __init__(self):
        self.message_handlers: Dict[str, List[Dict[str, Any]]] = {}
        self.shared_data: Dict[str, Any] = {}
        self.data_listeners: Dict[str, List[Callable]] = {}
        self._lock = threading.RLock()

    def send_message(self, target_script: str, message_type: str, data: Any) -> bool:
        """Send a message to another script."""
        # Validate inputs
        if not isinstance(message_type, str) or not message_type:
            raise ValueError("Message type must be a non-empty string")

        # In a real implementation, you'd route this to the target script
        # For now, we'll broadcast to all handlers of this message type
        with self._lock:
            handlers = self.message_handlers.get(message_type, [])
            for handler_info in handlers:
                try:
                    handler_info['handler'](message_type, data, target_script)
                except Exception as e:
                    logger.error(f"Error in message handler: {e}")

        logger.debug(f"Sent message {message_type} to {target_script}")
        return True

    def bind_message(self, message_type: str, handler: Callable) -> str:
        """Bind a message handler."""
        with self._lock:
            if message_type not in self.message_handlers:
                self.message_handlers[message_type] = []

            handler_id = f"msg_{message_type}_{id(handler)}"
            self.message_handlers[message_type].append({
                'id': handler_id,
                'handler': handler
            })

        logger.debug(f"Bound message handler for {message_type}")
        return handler_id

    def unbind_message(self, handler_id: str) -> bool:
        """Remove a message handler."""
        with self._lock:
            for msg_type, handlers in self.message_handlers.items():
                for i, handler in enumerate(handlers):
                    if handler['id'] == handler_id:
                        handlers.pop(i)
                        return True
        return False

    def set_shared_data(self, key: str, value: Any) -> bool:
        """Set shared data with change notification."""
        # Validate key
        if not isinstance(key, str) or not key:
            raise ValueError("Key must be a non-empty string")

        old_value = self.shared_data.get(key)
        with self._lock:
            self.shared_data[key] = value

        # Notify listeners
        listeners = self.data_listeners.get(key, [])
        for listener in listeners:
            try:
                listener(key, old_value, value)
            except Exception as e:
                logger.error(f"Error in data change listener: {e}")

        logger.debug(f"Set shared data {key} = {value}")
        return True

    def get_shared_data(self, key: str) -> Any:
        """Get shared data."""
        with self._lock:
            return self.shared_data.get(key)

    def delete_shared_data(self, key: str) -> bool:
        """Delete shared data."""
        with self._lock:
            if key in self.shared_data:
                del self.shared_data[key]
                # Notify listeners
                listeners = self.data_listeners.get(key, [])
                for listener in listeners:
                    try:
                        listener(key, self.shared_data.get(key), None)
                    except Exception as e:
                        logger.error(f"Error in data change listener: {e}")
                return True
        return False

    def bind_data_change(self, key: str, listener: Callable) -> str:
        """Bind a listener for data changes."""
        with self._lock:
            if key not in self.data_listeners:
                self.data_listeners[key] = []

            listener_id = f"data_{key}_{id(listener)}"
            self.data_listeners[key].append(listener)

        return listener_id

    def unbind_data_change(self, listener_id: str) -> bool:
        """Remove a data change listener."""
        with self._lock:
            for key, listeners in self.data_listeners.items():
                for i, listener in enumerate(listeners):
                    if f"data_{key}_{id(listener)}" == listener_id:
                        listeners.pop(i)
                        return True
        return False


class EvenniaAPI:
    """
    Provides LUA API functions for interacting with Evennia.

    This class creates all the LUA-callable functions that provide
    access to Evennia's game systems.
    """

    def __init__(self, runtime_manager, session_id: str, player=None, websocket_handler=None):
        """
        Initialize the Evennia API for a session.

        Args:
            runtime_manager: The LuaRuntimeManager instance
            session_id: The session identifier
            player: The Evennia player object (if available)
            websocket_handler: The websocket handler for GUI integration
        """
        self.runtime_manager = runtime_manager
        self.session_id = session_id
        self.player = player
        self.websocket_handler = websocket_handler
        self.event_manager = LuaEventManager()
        self.message_manager = LuaMessageManager()

        # Initialize Mudlet compatibility layer
        self.mudlet_api = MudletAPI(runtime_manager, session_id, websocket_handler)
        self.mudlet_api.set_event_manager(self.event_manager)

    def get_api_table(self) -> Dict[str, Any]:
        """Get the complete evennia API table for LUA."""
        # Get base Evennia API
        api_table = {
            # Core functions
            'send': self._create_send(),
            'echo': self._create_echo(),
            'get_time': lambda: time.time(),

            # Character/Player operations
            'get_player_stat': self._create_get_player_stat(),
            'set_player_stat': self._create_set_player_stat(),
            'get_inventory': self._create_get_inventory(),
            'create_object': self._create_create_object(),

            # Room/Object operations
            'get_current_room': self._create_get_current_room(),
            'get_room_contents': self._create_get_room_contents(),
            'get_room_exits': self._create_get_room_exits(),
            'move_player': self._create_move_player(),
            'examine_object': self._create_examine_object(),

            # Event system
            'on': self._create_event_bind(),
            'trigger_event': self._create_event_trigger(),
            'off': self._create_event_unbind(),

            # Timer system
            'timer': self._create_timer(),
            'temp_timer': self._create_timer(persistent=False),
            'kill_timer': self._create_kill_timer(),
            'delay': self._create_delay(),

            # Inter-script communication
            'send_message': self._create_send_message(),
            'on_message': self._create_bind_message(),
            'set_shared': self._create_set_shared_data(),
            'get_shared': self._create_get_shared_data(),
            'delete_shared': self._create_delete_shared_data(),
            'on_shared_change': self._create_bind_data_change(),
        }

        # Add Mudlet compatibility API
        mudlet_table = self.mudlet_api.get_api_table()
        api_table.update(mudlet_table)

        return api_table

    def _create_send(self) -> Callable:
        """Create the send function."""
        def send(message: str, target=None):
            """Send a message to a target (player/room/etc)."""
            if not isinstance(message, str):
                raise ValueError("Message must be a string")

            try:
                if self.player:
                    if target is None:
                        # Send to current player
                        self.player.msg(message)
                    elif hasattr(target, 'msg'):
                        # Send to specific object
                        target.msg(message)
                    else:
                        # Try to find object by name
                        from evennia.utils.search import search_object
                        results = search_object(target)
                        if results:
                            results[0].msg(message)
                        else:
                            logger.warning(f"Could not find target: {target}")
                else:
                    logger.info(f"LUA send (no player): {message}")
                return True
            except Exception as e:
                logger.error(f"Error in send: {e}")
                return False

        return send

    def _create_echo(self) -> Callable:
        """Create the echo function."""
        def echo(message: str):
            """Echo a message back to the player."""
            return self._create_send()(message, None)
        return echo

    def _create_get_player_stat(self) -> Callable:
        """Create the get_player_stat function."""
        def get_player_stat(stat_name: str):
            """Get a stat value from the current player."""
            if not self.player:
                return None

            try:
                # Try to get from player attributes
                if hasattr(self.player, 'db') and hasattr(self.player.db, stat_name):
                    return getattr(self.player.db, stat_name)

                # Try character if player has one
                if hasattr(self.player, 'character') and self.player.character:
                    char = self.player.character
                    if hasattr(char, 'db') and hasattr(char.db, stat_name):
                        return getattr(char.db, stat_name)

                return None
            except Exception as e:
                logger.error(f"Error getting player stat {stat_name}: {e}")
                return None

        return get_player_stat

    def _create_set_player_stat(self) -> Callable:
        """Create the set_player_stat function."""
        def set_player_stat(stat_name: str, value: Any):
            """Set a stat value on the current player."""
            if not self.player:
                return False

            try:
                # Set on player first, then character
                target = self.player
                if hasattr(self.player, 'character') and self.player.character:
                    target = self.player.character

                if hasattr(target, 'db'):
                    setattr(target.db, stat_name, value)
                    return True
                return False
            except Exception as e:
                logger.error(f"Error setting player stat {stat_name}: {e}")
                return False

        return set_player_stat

    def _create_get_inventory(self) -> Callable:
        """Create the get_inventory function."""
        def get_inventory():
            """Get the player's inventory as a list of object names."""
            if not self.player or not hasattr(self.player, 'character'):
                return []

            try:
                char = self.player.character
                if hasattr(char, 'contents'):
                    return [obj.key for obj in char.contents if hasattr(obj, 'key')]
                return []
            except Exception as e:
                logger.error(f"Error getting inventory: {e}")
                return []

        return get_inventory

    def _create_create_object(self) -> Callable:
        """Create the create_object function."""
        def create_object(typeclass: str, location=None, key: str = None):
            """Create a new game object."""
            try:
                from evennia.utils.create import create_object

                # Use current room as location if not specified
                if location is None and self.player and hasattr(self.player, 'character'):
                    if hasattr(self.player.character, 'location'):
                        location = self.player.character.location

                # Generate key if not provided
                if key is None:
                    import uuid
                    key = f"lua_object_{uuid.uuid4().hex[:8]}"

                new_obj = create_object(typeclass=typeclass, key=key, location=location)
                return new_obj.key if new_obj else None
            except Exception as e:
                logger.error(f"Error creating object: {e}")
                return None

        return create_object

    def _create_get_current_room(self) -> Callable:
        """Create the get_current_room function."""
        def get_current_room():
            """Get information about the current room."""
            if not self.player or not hasattr(self.player, 'character'):
                return None

            try:
                char = self.player.character
                if hasattr(char, 'location') and char.location:
                    room = char.location
                    return {
                        'name': getattr(room, 'key', 'Unknown'),
                        'desc': getattr(room, 'db', {}).get('desc', ''),
                        'id': getattr(room, 'id', None)
                    }
                return None
            except Exception as e:
                logger.error(f"Error getting current room: {e}")
                return None

        return get_current_room

    def _create_get_room_contents(self) -> Callable:
        """Create the get_room_contents function."""
        def get_room_contents():
            """Get contents of the current room."""
            if not self.player or not hasattr(self.player, 'character'):
                return []

            try:
                char = self.player.character
                if hasattr(char, 'location') and char.location:
                    room = char.location
                    if hasattr(room, 'contents'):
                        return [obj.key for obj in room.contents if hasattr(obj, 'key') and obj != char]
                return []
            except Exception as e:
                logger.error(f"Error getting room contents: {e}")
                return []

        return get_room_contents

    def _create_get_room_exits(self) -> Callable:
        """Create the get_room_exits function."""
        def get_room_exits():
            """Get exits from the current room."""
            if not self.player or not hasattr(self.player, 'character'):
                return []

            try:
                char = self.player.character
                if hasattr(char, 'location') and char.location:
                    room = char.location
                    exits = []
                    # In Evennia, exits are typically stored in room.exits
                    if hasattr(room, 'exits'):
                        for exit_obj in room.exits:
                            if hasattr(exit_obj, 'key'):
                                exits.append({
                                    'name': exit_obj.key,
                                    'destination': getattr(exit_obj.db, 'destination', None)
                                })
                    return exits
                return []
            except Exception as e:
                logger.error(f"Error getting room exits: {e}")
                return []

        return get_room_exits

    def _create_move_player(self) -> Callable:
        """Create the move_player function."""
        def move_player(destination):
            """Move the player to a new location."""
            if not self.player or not hasattr(self.player, 'character'):
                return False

            try:
                char = self.player.character

                # Find destination by name or ID
                from evennia.utils.search import search_object
                results = search_object(str(destination))

                if results:
                    dest = results[0]
                    char.move_to(dest)
                    return True
                else:
                    logger.warning(f"Could not find destination: {destination}")
                    return False
            except Exception as e:
                logger.error(f"Error moving player: {e}")
                return False

        return move_player

    def _create_examine_object(self) -> Callable:
        """Create the examine_object function."""
        def examine_object(target):
            """Get detailed information about an object."""
            try:
                from evennia.utils.search import search_object
                results = search_object(str(target))

                if results:
                    obj = results[0]
                    return {
                        'name': getattr(obj, 'key', 'Unknown'),
                        'desc': getattr(obj, 'db', {}).get('desc', ''),
                        'typeclass': getattr(obj, '__class__', {}).__name__,
                        'id': getattr(obj, 'id', None)
                    }
                return None
            except Exception as e:
                logger.error(f"Error examining object: {e}")
                return None

        return examine_object

    def _create_event_bind(self) -> Callable:
        """Create the event binding function."""
        def on(event_name: str, handler: Callable, priority: int = 0):
            """Bind an event handler."""
            return self.event_manager.bind_event(event_name, handler, priority)
        return on

    def _create_event_trigger(self) -> Callable:
        """Create the event trigger function."""
        def trigger_event(event_name: str, *args, **kwargs):
            """Trigger an event."""
            return self.event_manager.trigger_event(event_name, *args, **kwargs)
        return trigger_event

    def _create_event_unbind(self) -> Callable:
        """Create the event unbind function."""
        def off(handler_id: str):
            """Remove an event handler."""
            return self.event_manager.unbind_event(handler_id)
        return off

    def _create_timer(self) -> Callable:
        """Create the timer function."""
        def timer(delay: float, callback: Callable, repeats: int = 1):
            """Create a repeating timer."""
            return self.event_manager.create_timer(delay, callback, repeats, persistent=True)
        return timer

    def _create_kill_timer(self) -> Callable:
        """Create the kill_timer function."""
        def kill_timer(timer_id: str):
            """Remove a timer."""
            return self.event_manager.kill_timer(timer_id)
        return kill_timer

    def _create_delay(self) -> Callable:
        """Create the delay function."""
        def delay(seconds: float, callback: Callable):
            """Delay execution of a callback."""
            return self.event_manager.create_timer(seconds, callback, repeats=1, persistent=False)
        return delay

    def _create_send_message(self) -> Callable:
        """Create the send_message function."""
        def send_message(target_script: str, message_type: str, data: Any):
            """Send a message to another script."""
            return self.message_manager.send_message(target_script, message_type, data)
        return send_message

    def _create_bind_message(self) -> Callable:
        """Create the on_message function."""
        def on_message(message_type: str, handler: Callable):
            """Bind a message handler."""
            return self.message_manager.bind_message(message_type, handler)
        return on_message

    def _create_set_shared_data(self) -> Callable:
        """Create the set_shared function."""
        def set_shared(key: str, value: Any):
            """Set shared data."""
            return self.message_manager.set_shared_data(key, value)
        return set_shared

    def _create_get_shared_data(self) -> Callable:
        """Create the get_shared function."""
        def get_shared(key: str):
            """Get shared data."""
            return self.message_manager.get_shared_data(key)
        return get_shared

    def _create_delete_shared_data(self) -> Callable:
        """Create the delete_shared function."""
        def delete_shared(key: str):
            """Delete shared data."""
            return self.message_manager.delete_shared_data(key)
        return delete_shared

    def _create_bind_data_change(self) -> Callable:
        """Create the on_shared_change function."""
        def on_shared_change(key: str, listener: Callable):
            """Bind a data change listener."""
            return self.message_manager.bind_data_change(key, listener)
        return on_shared_change

    # Event triggering methods for Evennia integration
    def trigger_player_login(self, player):
        """Trigger player login event."""
        self.event_manager.trigger_event('player_login', player)

    def trigger_player_command(self, command: str, args: List[str]):
        """Trigger player command event."""
        self.event_manager.trigger_event('player_command', command, args)

    def trigger_room_enter(self, player, room):
        """Trigger room enter event."""
        self.event_manager.trigger_event('room_enter', player, room)