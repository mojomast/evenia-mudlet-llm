"""
Mudlet-compatible WebSocket handler for Evennia.

This module extends Evennia's WebSocket client to support Mudlet-specific
protocol messages including GUI elements, triggers, aliases, and GMCP.
"""

import json
import asyncio
import gzip
import time
from typing import Dict, Any, Optional, List
from collections import defaultdict, deque

from evennia.server.portal.webclient import WebSocketClient
from .protocol_schema import MudletGUIMessage, MudletTriggerMessage, MudletAliasMessage, GMCPMessage
from .gmcp_handler import GMCPHandler
from evennia.utils import logger


class MudletWebSocketClient(WebSocketClient):
    """
    Extended WebSocket client with Mudlet compatibility.

    This class extends Evennia's WebSocketClient to handle Mudlet-specific
    protocol messages and maintain session state for GUI elements.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Mudlet-specific session state
        self.mudlet_gui_state: Dict[str, Dict[str, Any]] = {}
        self.mudlet_triggers: Dict[str, Dict[str, Any]] = {}
        self.mudlet_aliases: Dict[str, Dict[str, Any]] = {}
        self.gmcp_modules: Dict[str, Dict[str, Any]] = {}
        self.data_bindings: Dict[str, Dict[str, Any]] = {}
        self.gmcp_enabled = False
        # Initialize GMCP handler
        self.gmcp_handler = GMCPHandler(self)

        # Phase 3.1: Extended WebSocket Messages
        # Window and container management
        self.window_states: Dict[str, Dict[str, Any]] = {}
        self.container_tabs: Dict[str, List[str]] = {}
        self.modal_dialogs: Dict[str, Dict[str, Any]] = {}

        # Real-time data streaming
        self.update_queue: deque = deque()
        self.last_update_time = time.time()
        self.update_batch_size = 10
        self.update_throttle_ms = 100  # 10 updates per second max
        self.delta_tracking: Dict[str, Any] = {}
        self.interpolation_enabled = True

        # Client-side script synchronization
        self.script_packages: Dict[str, Dict[str, Any]] = {}
        self.script_versions: Dict[str, str] = {}
        self.hot_reload_enabled = True
        self.rollback_versions: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    def onOpen(self):
        """
        Initialize Mudlet-specific session state when connection opens.
        """
        super().onOpen()
        logger.log_info(f"MudletWebSocketClient initialized for session {self.sessid}")

    def onMessage(self, payload, isBinary):
        """
        Handle incoming WebSocket messages, with Mudlet-specific routing.

        Args:
            payload (bytes): The WebSocket message received.
            isBinary (bool): Flag indicating whether payload is binary or UTF-8 encoded text.
        """
        try:
            cmdarray = json.loads(str(payload, "utf-8"))
            if cmdarray and len(cmdarray) >= 1:
                command = cmdarray[0]
                args = cmdarray[1] if len(cmdarray) > 1 else []
                kwargs = cmdarray[2] if len(cmdarray) > 2 else {}

                # Route Mudlet-specific commands
                if command in self._mudlet_commands:
                    self._handle_mudlet_command(command, args, kwargs)
                else:
                    # Fall back to standard Evennia handling
                    self.data_in(**{command: [args, kwargs]})
        except (json.JSONDecodeError, IndexError, TypeError) as e:
            logger.log_err(f"Invalid message format from client {self.sessid}: {e}")
            self.send_error("invalid_message_format", str(e))

    def _handle_mudlet_command(self, command: str, args: List[Any], kwargs: Dict[str, Any]):
        """
        Route Mudlet-specific commands to appropriate handlers.

        Args:
            command (str): The Mudlet command name
            args (list): Command arguments
            kwargs (dict): Command keyword arguments
        """
        handler = self._mudlet_commands.get(command)
        if handler:
            try:
                handler(args, kwargs)
            except Exception as e:
                logger.log_err(f"Error handling Mudlet command '{command}': {e}")
                self.send_error(f"command_error_{command}", str(e))
        else:
            logger.log_warn(f"Unknown Mudlet command: {command}")
            self.send_error("unknown_command", command)

    @property
    def _mudlet_commands(self) -> Dict[str, callable]:
        """Dictionary mapping Mudlet commands to handler methods."""
        return {
            # Existing commands
            "create_gui_element": self.handle_create_gui_element,
            "update_gui_element": self.handle_update_gui_element,
            "delete_gui_element": self.handle_delete_gui_element,
            "trigger_sync": self.handle_trigger_sync,
            "alias_sync": self.handle_alias_sync,
            "gmcp_message": self.handle_gmcp_message,
            "gmcp_negotiate": self.handle_gmcp_negotiate,
            "bind_data": self.handle_bind_data,
            "unbind_data": self.handle_unbind_data,

            # Phase 3.1: GUI Creation Message Implementation
            "create_window": self.handle_create_window,
            "create_container": self.handle_create_container,
            "create_modal_dialog": self.handle_create_modal_dialog,
            "update_window_state": self.handle_update_window_state,
            "save_window_state": self.handle_save_window_state,
            "restore_window_state": self.handle_restore_window_state,
            "create_button": self.handle_create_button,
            "create_input_field": self.handle_create_input_field,
            "create_dropdown": self.handle_create_dropdown,

            # Phase 3.1: Real-time Data Streaming
            "update_batch": self.handle_update_batch,
            "enable_interpolation": self.handle_enable_interpolation,
            "disable_interpolation": self.handle_disable_interpolation,
            "set_update_throttle": self.handle_set_update_throttle,

            # Phase 3.1: Client-Side Script Synchronization
            "sync_script_package": self.handle_sync_script_package,
            "update_script_version": self.handle_update_script_version,
            "rollback_script": self.handle_rollback_script,
            "enable_hot_reload": self.handle_enable_hot_reload,
            "disable_hot_reload": self.handle_disable_hot_reload,
        }

    def handle_create_gui_element(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle GUI element creation messages.

        Args:
            args: [element_type, element_id, properties]
            kwargs: Additional options
        """
        if len(args) < 3:
            self.send_error("create_gui_element", "Missing required arguments")
            return

        element_type, element_id, properties = args[:3]

        # Validate element type
        valid_types = ["gauge", "button", "label", "window", "container"]
        if element_type not in valid_types:
            self.send_error("create_gui_element", f"Invalid element type: {element_type}")
            return

        # Store element state
        self.mudlet_gui_state[element_id] = {
            "type": element_type,
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("gui_element_created", {
            "element_id": element_id,
            "element_type": element_type,
            "properties": properties
        })

        logger.log_info(f"Created GUI element: {element_id} ({element_type})")

    def handle_update_gui_element(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle GUI element update messages.

        Args:
            args: [element_id, property_name, new_value] or [element_id, properties_dict]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("update_gui_element", "Missing required arguments")
            return

        element_id = args[0]

        if element_id not in self.mudlet_gui_state:
            self.send_error("update_gui_element", f"Unknown element: {element_id}")
            return

        element_state = self.mudlet_gui_state[element_id]

        if len(args) == 3:
            # Single property update
            property_name, new_value = args[1], args[2]
            element_state["properties"][property_name] = new_value
        elif len(args) == 2 and isinstance(args[1], dict):
            # Multiple property update
            properties = args[1]
            element_state["properties"].update(properties)
        else:
            self.send_error("update_gui_element", "Invalid update format")
            return

        # Send confirmation to client
        self.send_mudlet_message("gui_element_updated", {
            "element_id": element_id,
            "properties": element_state["properties"]
        })

    def handle_delete_gui_element(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle GUI element deletion messages.

        Args:
            args: [element_id]
            kwargs: Additional options
        """
        if not args:
            self.send_error("delete_gui_element", "Missing element_id")
            return

        element_id = args[0]

        if element_id in self.mudlet_gui_state:
            del self.mudlet_gui_state[element_id]

            # Send confirmation to client
            self.send_mudlet_message("gui_element_deleted", {
                "element_id": element_id
            })
        else:
            self.send_error("delete_gui_element", f"Unknown element: {element_id}")

    def handle_trigger_sync(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle trigger synchronization messages.

        Args:
            args: [trigger_id, pattern, script] or [trigger_id, trigger_data]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("trigger_sync", "Missing required arguments")
            return

        trigger_id = args[0]

        if len(args) == 3:
            # Simple trigger format
            pattern, script = args[1], args[2]
            trigger_data = {
                "pattern": pattern,
                "script": script,
                "enabled": True
            }
        elif len(args) == 2 and isinstance(args[1], dict):
            # Full trigger data
            trigger_data = args[1]
        else:
            self.send_error("trigger_sync", "Invalid trigger format")
            return

        # Store trigger state
        self.mudlet_triggers[trigger_id] = trigger_data

        # Send confirmation to client
        self.send_mudlet_message("trigger_synced", {
            "trigger_id": trigger_id,
            "data": trigger_data
        })

        logger.log_info(f"Synced trigger: {trigger_id}")

    def handle_alias_sync(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle alias synchronization messages.

        Args:
            args: [alias_id, pattern, script] or [alias_id, alias_data]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("alias_sync", "Missing required arguments")
            return

        alias_id = args[0]

        if len(args) == 3:
            # Simple alias format
            pattern, script = args[1], args[2]
            alias_data = {
                "pattern": pattern,
                "script": script,
                "enabled": True
            }
        elif len(args) == 2 and isinstance(args[1], dict):
            # Full alias data
            alias_data = args[1]
        else:
            self.send_error("alias_sync", "Invalid alias format")
            return

        # Store alias state
        self.mudlet_aliases[alias_id] = alias_data

        # Send confirmation to client
        self.send_mudlet_message("alias_synced", {
            "alias_id": alias_id,
            "data": alias_data
        })

        logger.log_info(f"Synced alias: {alias_id}")

    def handle_gmcp_message(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle incoming GMCP messages from client.

        Args:
            args: [module, data]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("gmcp_message", "Missing required arguments")
            return

        module, data = args[0], args[1]

        # Store GMCP module data
        self.gmcp_modules[module] = data

        # Process GMCP message using the GMCP handler
        self.gmcp_handler.process_incoming_message(module, data)

        logger.log_info(f"Received GMCP message: {module}")

    def handle_gmcp_negotiate(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle GMCP negotiation messages.

        Args:
            args: [modules_list]
            kwargs: Additional options
        """
        if not args:
            self.send_error("gmcp_negotiate", "Missing modules list")
            return

        modules = args[0] if isinstance(args[0], list) else [args[0]]
        supported_modules = self.gmcp_handler.negotiate_modules(modules)

        self.gmcp_enabled = len(supported_modules) > 0

        # Send supported modules back to client
        self.send_mudlet_message("gmcp_supported", {
            "modules": supported_modules
        })

        # Send initial GMCP hello via handler
        self.gmcp_handler.send_message("Core.Hello", {
            "client": "Evennia-Mudlet",
            "version": "1.0"
        })

    def handle_bind_data(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle data binding requests.

        Args:
            args: [binding_id, source_path, element_id, property_name]
            kwargs: Additional options
        """
        if len(args) < 4:
            self.send_error("bind_data", "Missing required arguments")
            return

        binding_id, source_path, element_id, property_name = args[:4]

        if element_id not in self.mudlet_gui_state:
            self.send_error("bind_data", f"Unknown element: {element_id}")
            return

        # Create data binding
        self.data_bindings[binding_id] = {
            "source_path": source_path,
            "element_id": element_id,
            "property_name": property_name,
            "active": True
        }

        # Send confirmation
        self.send_mudlet_message("data_bound", {
            "binding_id": binding_id,
            "source_path": source_path,
            "element_id": element_id,
            "property_name": property_name
        })

    def handle_unbind_data(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle data unbinding requests.

        Args:
            args: [binding_id]
            kwargs: Additional options
        """
        if not args:
            self.send_error("unbind_data", "Missing binding_id")
            return

        binding_id = args[0]

        if binding_id in self.data_bindings:
            del self.data_bindings[binding_id]

            self.send_mudlet_message("data_unbound", {
                "binding_id": binding_id
            })
        else:
            self.send_error("unbind_data", f"Unknown binding: {binding_id}")

    # Phase 3.1: GUI Creation Message Implementation - Window and Container Management

    def handle_create_window(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle window creation with full properties including layout and state persistence.

        Args:
            args: [window_id, properties]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("create_window", "Missing required arguments")
            return

        window_id, properties = args[0], args[1]

        # Validate required properties
        required_props = ["title", "x", "y", "width", "height"]
        for prop in required_props:
            if prop not in properties:
                self.send_error("create_window", f"Missing required property: {prop}")
                return

        # Set default values for optional properties
        defaults = {
            "resizable": True,
            "dockable": True,
            "background_color": "#1e1e1e",
            "border_style": "solid",
            "visible": True,
            "minimized": False,
            "maximized": False
        }

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store window state
        self.window_states[window_id] = {
            "properties": properties,
            "elements": [],  # Child elements
            "last_updated": time.time()
        }

        # Also store in general GUI state for compatibility
        self.mudlet_gui_state[window_id] = {
            "type": "window",
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("window_created", {
            "window_id": window_id,
            "properties": properties
        })

        logger.log_info(f"Created window: {window_id}")

    def handle_create_container(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle container creation (panels, tab containers, etc.).

        Args:
            args: [container_id, container_type, properties]
            kwargs: Additional options
        """
        if len(args) < 3:
            self.send_error("create_container", "Missing required arguments")
            return

        container_id, container_type, properties = args[0], args[1], args[2]

        # Validate container type
        valid_types = ["panel", "tab_container", "scroll_panel", "split_panel"]
        if container_type not in valid_types:
            self.send_error("create_container", f"Invalid container type: {container_type}")
            return

        # Set default properties based on type
        defaults = {
            "x": 0, "y": 0, "width": 200, "height": 200,
            "background_color": "#2d2d2d",
            "border_style": "none",
            "visible": True
        }

        if container_type == "tab_container":
            defaults["tabs"] = []
            defaults["active_tab"] = None

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store container state
        self.window_states[container_id] = {
            "type": container_type,
            "properties": properties,
            "elements": [],
            "last_updated": time.time()
        }

        # Initialize tab tracking for tab containers
        if container_type == "tab_container":
            self.container_tabs[container_id] = properties.get("tabs", [])

        # Store in general GUI state
        self.mudlet_gui_state[container_id] = {
            "type": container_type,
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("container_created", {
            "container_id": container_id,
            "container_type": container_type,
            "properties": properties
        })

        logger.log_info(f"Created container: {container_id} ({container_type})")

    def handle_create_modal_dialog(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle modal dialog creation.

        Args:
            args: [dialog_id, properties]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("create_modal_dialog", "Missing required arguments")
            return

        dialog_id, properties = args[0], args[1]

        # Modal dialogs have specific defaults
        defaults = {
            "title": "Dialog",
            "width": 300, "height": 200,
            "modal": True,
            "close_on_escape": True,
            "background_color": "#ffffff",
            "text_color": "#000000",
            "buttons": ["OK"],
            "content": ""
        }

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store modal dialog state
        self.modal_dialogs[dialog_id] = {
            "properties": properties,
            "created": True,
            "last_updated": time.time()
        }

        # Store in general GUI state
        self.mudlet_gui_state[dialog_id] = {
            "type": "modal_dialog",
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("modal_dialog_created", {
            "dialog_id": dialog_id,
            "properties": properties
        })

        logger.log_info(f"Created modal dialog: {dialog_id}")

    def handle_update_window_state(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle window state updates (position, size, visibility, etc.).

        Args:
            args: [window_id, state_updates]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("update_window_state", "Missing required arguments")
            return

        window_id, state_updates = args[0], args[1]

        if window_id not in self.window_states:
            self.send_error("update_window_state", f"Unknown window: {window_id}")
            return

        # Update window state
        window_state = self.window_states[window_id]
        window_state["properties"].update(state_updates)
        window_state["last_updated"] = time.time()

        # Update general GUI state as well
        if window_id in self.mudlet_gui_state:
            self.mudlet_gui_state[window_id]["properties"].update(state_updates)

        # Send confirmation
        self.send_mudlet_message("window_state_updated", {
            "window_id": window_id,
            "updates": state_updates
        })

    def handle_save_window_state(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Save current window states for persistence.

        Args:
            args: [Optional window_id - if not provided, saves all]
            kwargs: Additional options
        """
        if args:
            window_id = args[0]
            if window_id not in self.window_states:
                self.send_error("save_window_state", f"Unknown window: {window_id}")
                return
            # Save specific window state to persistent storage
            self._persist_window_state(window_id)
        else:
            # Save all window states
            for window_id in self.window_states:
                self._persist_window_state(window_id)

        self.send_mudlet_message("window_states_saved", {
            "saved_windows": list(self.window_states.keys()) if not args else [args[0]]
        })

    def handle_restore_window_state(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Restore previously saved window states.

        Args:
            args: [Optional window_id - if not provided, restores all]
            kwargs: Additional options
        """
        if args:
            window_id = args[0]
            restored_state = self._restore_window_state(window_id)
            if restored_state:
                self.window_states[window_id] = restored_state
                self.send_mudlet_message("window_state_restored", {
                    "window_id": window_id,
                    "state": restored_state["properties"]
                })
        else:
            # Restore all saved window states
            restored_windows = []
            for window_id in self._list_saved_window_states():
                state = self._restore_window_state(window_id)
                if state:
                    self.window_states[window_id] = state
                    restored_windows.append(window_id)

            self.send_mudlet_message("window_states_restored", {
                "restored_windows": restored_windows
            })

    # Helper methods for window state persistence
    def _persist_window_state(self, window_id: str):
        """
        Persist window state to storage (could be database, file, etc.).

        Args:
            window_id (str): The window identifier
        """
        if window_id not in self.window_states:
            return

        # For now, store in session - in production this would be database/file storage
        # In a real implementation, this would save to the character's UI preferences
        if hasattr(self, 'account') and self.account:
            if not hasattr(self.account, 'db'):
                return
            if not hasattr(self.account.db, 'window_states'):
                self.account.db.window_states = {}
            self.account.db.window_states[window_id] = self.window_states[window_id]

    def _restore_window_state(self, window_id: str) -> Optional[Dict[str, Any]]:
        """
        Restore window state from persistent storage.

        Args:
            window_id (str): The window identifier

        Returns:
            Dict containing the window state or None if not found
        """
        if hasattr(self, 'account') and self.account and hasattr(self.account.db, 'window_states'):
            return self.account.db.window_states.get(window_id)
        return None

    def _list_saved_window_states(self) -> List[str]:
        """
        List all saved window states for this user.

        Returns:
            List of window IDs that have saved states
        """
        if hasattr(self, 'account') and self.account and hasattr(self.account.db, 'window_states'):
            return list(self.account.db.window_states.keys())
        return []

    # Phase 3.1: GUI Creation Message Implementation - Interactive Element Messages

    def handle_create_button(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle button creation with callback support.

        Args:
            args: [button_id, properties]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("create_button", "Missing required arguments")
            return

        button_id, properties = args[0], args[1]

        # Validate required properties
        required_props = ["parent", "text", "x", "y", "width", "height"]
        for prop in required_props:
            if prop not in properties:
                self.send_error("create_button", f"Missing required property: {prop}")
                return

        # Set defaults
        defaults = {
            "callback": None,
            "hotkey": None,
            "enabled": True,
            "background_color": "#4a90e2",
            "text_color": "#ffffff",
            "border_radius": 3
        }

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store button state
        self.mudlet_gui_state[button_id] = {
            "type": "button",
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("button_created", {
            "button_id": button_id,
            "properties": properties
        })

        logger.log_info(f"Created button: {button_id}")

    def handle_create_input_field(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle input field creation.

        Args:
            args: [input_id, properties]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("create_input_field", "Missing required arguments")
            return

        input_id, properties = args[0], args[1]

        # Validate required properties
        required_props = ["parent", "x", "y", "width", "height"]
        for prop in required_props:
            if prop not in properties:
                self.send_error("create_input_field", f"Missing required property: {prop}")
                return

        # Set defaults
        defaults = {
            "placeholder": "",
            "value": "",
            "type": "text",
            "max_length": None,
            "multiline": False,
            "background_color": "#ffffff",
            "text_color": "#000000"
        }

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store input field state
        self.mudlet_gui_state[input_id] = {
            "type": "input_field",
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("input_field_created", {
            "input_id": input_id,
            "properties": properties
        })

        logger.log_info(f"Created input field: {input_id}")

    def handle_create_dropdown(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle dropdown/selection widget creation.

        Args:
            args: [dropdown_id, properties]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("create_dropdown", "Missing required arguments")
            return

        dropdown_id, properties = args[0], args[1]

        # Validate required properties
        required_props = ["parent", "x", "y", "width", "height", "options"]
        for prop in required_props:
            if prop not in properties:
                self.send_error("create_dropdown", f"Missing required property: {prop}")
                return

        # Set defaults
        defaults = {
            "selected_index": 0,
            "enabled": True,
            "background_color": "#ffffff",
            "text_color": "#000000",
            "callback": None
        }

        for key, default_value in defaults.items():
            if key not in properties:
                properties[key] = default_value

        # Store dropdown state
        self.mudlet_gui_state[dropdown_id] = {
            "type": "dropdown",
            "properties": properties,
            "created": True
        }

        # Send confirmation to client
        self.send_mudlet_message("dropdown_created", {
            "dropdown_id": dropdown_id,
            "properties": properties
        })

        logger.log_info(f"Created dropdown: {dropdown_id}")

    # Phase 3.1: Real-time Data Streaming System

    def handle_update_batch(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle batched updates for efficient data streaming with delta compression.

        Args:
            args: [updates_list]
            kwargs: Additional options
        """
        if not args:
            self.send_error("update_batch", "Missing updates list")
            return

        updates = args[0]
        if not isinstance(updates, list):
            self.send_error("update_batch", "Updates must be a list")
            return

        # Process updates with delta tracking
        processed_updates = []
        for update in updates:
            if not isinstance(update, dict) or 'id' not in update:
                continue

            element_id = update['id']
            property_name = update.get('property')
            new_value = update.get('value')

            if property_name and element_id in self.mudlet_gui_state:
                # Check if this is a delta change
                current_value = self.mudlet_gui_state[element_id]["properties"].get(property_name)
                if current_value != new_value:
                    # Update stored state
                    self.mudlet_gui_state[element_id]["properties"][property_name] = new_value
                    processed_updates.append(update)

                    # Update delta tracking for interpolation
                    if self.interpolation_enabled:
                        self._update_delta_tracking(element_id, property_name, current_value, new_value)

        if processed_updates:
            # Send compressed batch update
            self._send_compressed_batch_update(processed_updates)

    def handle_enable_interpolation(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Enable client-side interpolation for smooth updates.

        Args:
            args: [Optional element_ids to enable for]
            kwargs: Additional options
        """
        if args:
            # Enable for specific elements
            for element_id in args:
                if element_id in self.mudlet_gui_state:
                    self.mudlet_gui_state[element_id]["interpolation_enabled"] = True
        else:
            # Enable globally
            self.interpolation_enabled = True

        self.send_mudlet_message("interpolation_enabled", {
            "enabled_elements": args if args else ["all"],
            "global_enabled": self.interpolation_enabled
        })

    def handle_disable_interpolation(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Disable client-side interpolation.

        Args:
            args: [Optional element_ids to disable for]
            kwargs: Additional options
        """
        if args:
            # Disable for specific elements
            for element_id in args:
                if element_id in self.mudlet_gui_state:
                    self.mudlet_gui_state[element_id]["interpolation_enabled"] = False
        else:
            # Disable globally
            self.interpolation_enabled = False

        self.send_mudlet_message("interpolation_disabled", {
            "disabled_elements": args if args else ["all"],
            "global_enabled": self.interpolation_enabled
        })

    def handle_set_update_throttle(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Set update throttling parameters.

        Args:
            args: [throttle_ms, Optional batch_size]
            kwargs: Additional options
        """
        if not args:
            self.send_error("set_update_throttle", "Missing throttle parameters")
            return

        throttle_ms = args[0]
        if not isinstance(throttle_ms, (int, float)) or throttle_ms < 0:
            self.send_error("set_update_throttle", "Invalid throttle value")
            return

        self.update_throttle_ms = throttle_ms

        if len(args) > 1:
            batch_size = args[1]
            if isinstance(batch_size, int) and batch_size > 0:
                self.update_batch_size = batch_size

        self.send_mudlet_message("update_throttle_set", {
            "throttle_ms": self.update_throttle_ms,
            "batch_size": self.update_batch_size
        })

    def _update_delta_tracking(self, element_id: str, property_name: str, old_value: Any, new_value: Any):
        """
        Track delta changes for interpolation.

        Args:
            element_id (str): Element identifier
            property_name (str): Property that changed
            old_value: Previous value
            new_value: New value
        """
        if element_id not in self.delta_tracking:
            self.delta_tracking[element_id] = {}

        self.delta_tracking[element_id][property_name] = {
            "old_value": old_value,
            "new_value": new_value,
            "timestamp": time.time(),
            "interpolating": True
        }

    def _send_compressed_batch_update(self, updates: List[Dict[str, Any]]):
        """
        Send compressed batch update to client.

        Args:
            updates (list): List of updates to send
        """
        # Check if we should throttle this update
        current_time = time.time()
        time_since_last = (current_time - self.last_update_time) * 1000  # Convert to ms

        if time_since_last < self.update_throttle_ms and len(self.update_queue) > 0:
            # Queue the update for later
            self.update_queue.extend(updates)
            if len(self.update_queue) >= self.update_batch_size:
                self._flush_update_queue()
            return

        # Send immediate update
        self.last_update_time = current_time

        # Compress large updates if needed
        if len(updates) > 5:
            compressed_data = self._compress_update_data(updates)
            self.send_mudlet_message("compressed_batch_update", {
                "data": compressed_data,
                "compression": "gzip",
                "update_count": len(updates)
            })
        else:
            self.send_mudlet_message("batch_update", {
                "updates": updates
            })

    def _flush_update_queue(self):
        """
        Flush queued updates to client.
        """
        if not self.update_queue:
            return

        updates = list(self.update_queue)
        self.update_queue.clear()
        self.last_update_time = time.time()

        # Send queued updates
        if len(updates) > 5:
            compressed_data = self._compress_update_data(updates)
            self.send_mudlet_message("compressed_batch_update", {
                "data": compressed_data,
                "compression": "gzip",
                "update_count": len(updates)
            })
        else:
            self.send_mudlet_message("batch_update", {
                "updates": updates
            })

    def _compress_update_data(self, updates: List[Dict[str, Any]]) -> str:
        """
        Compress update data for efficient transmission.

        Args:
            updates (list): Updates to compress

        Returns:
            str: Compressed data as base64 string
        """
        try:
            json_data = json.dumps(updates)
            compressed = gzip.compress(json_data.encode('utf-8'))
            # In a real implementation, you'd return base64 encoded compressed data
            # For now, return the original JSON
            return json_data
        except Exception as e:
            logger.log_err(f"Compression failed: {e}")
            return json.dumps(updates)

    # Phase 3.1: Data Binding System Enhancements

    def update_data_bindings_with_batch(self, updates: List[Dict[str, Any]]):
        """
        Enhanced data binding update that supports batch processing.

        Args:
            updates (list): List of game state updates
        """
        binding_updates = []

        for update in updates:
            if 'path' not in update or 'value' not in update:
                continue

            path = update['path']
            value = update['value']

            # Find bindings that match this path
            for binding_id, binding in self.data_bindings.items():
                if not binding["active"]:
                    continue

                if binding["source_path"] == path:
                    element_id = binding["element_id"]
                    property_name = binding["property_name"]

                    if element_id in self.mudlet_gui_state:
                        old_value = self.mudlet_gui_state[element_id]["properties"].get(property_name)

                        # Only update if value changed
                        if old_value != value:
                            self.mudlet_gui_state[element_id]["properties"][property_name] = value
                            binding_updates.append({
                                "id": element_id,
                                "property": property_name,
                                "value": value
                            })

        # Send batch binding updates
        if binding_updates:
            self.handle_update_batch([binding_updates], {})

    # Phase 3.1: Client-Side Script Synchronization

    def handle_sync_script_package(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle script package distribution to clients.

        Args:
            args: [package_id, package_data]
            kwargs: Additional options
        """
        if len(args) < 2:
            self.send_error("sync_script_package", "Missing required arguments")
            return

        package_id, package_data = args[0], args[1]

        if not isinstance(package_data, dict):
            self.send_error("sync_script_package", "Package data must be a dictionary")
            return

        # Validate package structure
        required_keys = ["scripts", "version"]
        for key in required_keys:
            if key not in package_data:
                self.send_error("sync_script_package", f"Missing required key: {key}")
                return

        # Store script package
        self.script_packages[package_id] = {
            "data": package_data,
            "synced_at": time.time(),
            "version": package_data["version"]
        }

        # Update version tracking
        self.script_versions[package_id] = package_data["version"]

        # Send package to client
        self.send_mudlet_message("script_package_synced", {
            "package_id": package_id,
            "package_data": package_data
        })

        logger.log_info(f"Synced script package: {package_id} v{package_data['version']}")

    def handle_update_script_version(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle script version updates and notifications.

        Args:
            args: [script_id, new_version, script_content]
            kwargs: Additional options
        """
        if len(args) < 3:
            self.send_error("update_script_version", "Missing required arguments")
            return

        script_id, new_version, script_content = args[0], args[1], args[2]

        # Check if this is actually a newer version
        current_version = self.script_versions.get(script_id, "0.0.0")
        if self._compare_versions(current_version, new_version) >= 0:
            self.send_mudlet_message("script_version_unchanged", {
                "script_id": script_id,
                "current_version": current_version,
                "requested_version": new_version
            })
            return

        # Store version backup for rollback
        self._backup_script_version(script_id, current_version)

        # Update script version
        self.script_versions[script_id] = new_version

        # Send update to client
        if self.hot_reload_enabled:
            self.send_mudlet_message("script_version_updated", {
                "script_id": script_id,
                "new_version": new_version,
                "content": script_content,
                "hot_reload": True
            })
        else:
            self.send_mudlet_message("script_version_updated", {
                "script_id": script_id,
                "new_version": new_version,
                "content": script_content,
                "hot_reload": False
            })

        logger.log_info(f"Updated script {script_id} to version {new_version}")

    def handle_rollback_script(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Handle script rollback to previous version.

        Args:
            args: [script_id, target_version]
            kwargs: Additional options
        """
        if len(args) < 1:
            self.send_error("rollback_script", "Missing script_id")
            return

        script_id = args[0]
        target_version = args[1] if len(args) > 1 else None

        # Find rollback version
        rollback_data = self._find_rollback_version(script_id, target_version)
        if not rollback_data:
            self.send_error("rollback_script", f"No rollback version found for {script_id}")
            return

        # Restore script version
        self.script_versions[script_id] = rollback_data["version"]

        # Send rollback to client
        self.send_mudlet_message("script_rolled_back", {
            "script_id": script_id,
            "rolled_back_to": rollback_data["version"],
            "content": rollback_data["content"]
        })

        logger.log_info(f"Rolled back script {script_id} to version {rollback_data['version']}")

    def handle_enable_hot_reload(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Enable hot-reloading for script updates.

        Args:
            args: Optional script_ids to enable for
            kwargs: Additional options
        """
        if args:
            # Enable for specific scripts
            for script_id in args:
                if script_id in self.script_packages:
                    self.script_packages[script_id]["hot_reload"] = True
        else:
            # Enable globally
            self.hot_reload_enabled = True

        self.send_mudlet_message("hot_reload_enabled", {
            "enabled_scripts": args if args else ["all"],
            "global_enabled": self.hot_reload_enabled
        })

    def handle_disable_hot_reload(self, args: List[Any], kwargs: Dict[str, Any]):
        """
        Disable hot-reloading.

        Args:
            args: Optional script_ids to disable for
            kwargs: Additional options
        """
        if args:
            # Disable for specific scripts
            for script_id in args:
                if script_id in self.script_packages:
                    self.script_packages[script_id]["hot_reload"] = False
        else:
            # Disable globally
            self.hot_reload_enabled = False

        self.send_mudlet_message("hot_reload_disabled", {
            "disabled_scripts": args if args else ["all"],
            "global_enabled": self.hot_reload_enabled
        })

    def _compare_versions(self, version1: str, version2: str) -> int:
        """
        Compare two version strings.

        Args:
            version1 (str): First version
            version2 (str): Second version

        Returns:
            int: -1 if v1 < v2, 0 if equal, 1 if v1 > v2
        """
        try:
            v1_parts = [int(x) for x in version1.split('.')]
            v2_parts = [int(x) for x in version2.split('.')]
        except ValueError:
            return 0  # Can't compare, assume equal

        for i in range(max(len(v1_parts), len(v2_parts))):
            v1_part = v1_parts[i] if i < len(v1_parts) else 0
            v2_part = v2_parts[i] if i < len(v2_parts) else 0

            if v1_part < v2_part:
                return -1
            elif v1_part > v2_part:
                return 1

        return 0

    def _backup_script_version(self, script_id: str, version: str):
        """
        Create a backup of the current script version for rollback.

        Args:
            script_id (str): Script identifier
            version (str): Version to backup
        """
        if script_id not in self.rollback_versions:
            self.rollback_versions[script_id] = []

        # Find script content
        script_content = None
        if script_id in self.script_packages:
            package_data = self.script_packages[script_id]["data"]
            if "scripts" in package_data:
                # Assume single script for now - in practice would need to identify which script
                script_content = list(package_data["scripts"].values())[0] if package_data["scripts"] else None

        if script_content:
            backup = {
                "version": version,
                "content": script_content,
                "backup_time": time.time()
            }

            # Keep only last 5 backups to prevent memory bloat
            self.rollback_versions[script_id].append(backup)
            if len(self.rollback_versions[script_id]) > 5:
                self.rollback_versions[script_id].pop(0)

    def _find_rollback_version(self, script_id: str, target_version: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Find a rollback version for the script.

        Args:
            script_id (str): Script identifier
            target_version (str, optional): Specific version to rollback to

        Returns:
            Dict with rollback data or None if not found
        """
        if script_id not in self.rollback_versions:
            return None

        rollbacks = self.rollback_versions[script_id]

        if target_version:
            # Find specific version
            for rollback in reversed(rollbacks):
                if rollback["version"] == target_version:
                    return rollback
        else:
            # Return most recent backup
            return rollbacks[-1] if rollbacks else None

        return None


    def send_mudlet_message(self, command: str, data: Dict[str, Any]):
        """
        Send a Mudlet-specific message to the client.

        Args:
            command (str): Mudlet command name
            data (dict): Message data
        """
        message = {
            "type": "mudlet_message",
            "command": command,
            "data": data
        }
        self.sendLine(json.dumps(["mudlet", [], message]))

    def send_gmcp_message(self, module: str, data: Dict[str, Any]):
        """
        Send a GMCP message to the client.

        Args:
            module (str): GMCP module name
            data (dict): Module data
        """
        gmcp_data = f"{module} {json.dumps(data)}"
        message = {
            "type": "gmcp",
            "module": module,
            "data": data
        }
        self.sendLine(json.dumps(["gmcp", [gmcp_data], {}]))

    def send_error(self, command: str, error_message: str):
        """
        Send an error message to the client.

        Args:
            command (str): The command that caused the error
            error_message (str): Error description
        """
        self.send_mudlet_message("error", {
            "command": command,
            "message": error_message
        })

    def update_data_bindings(self):
        """
        Update all active data bindings with current game state.
        This should be called when game state changes.
        """
        for binding_id, binding in self.data_bindings.items():
            if not binding["active"]:
                continue

            try:
                # Get current value from game state
                value = self._get_game_state_value(binding["source_path"])

                # Update GUI element
                element_id = binding["element_id"]
                property_name = binding["property_name"]

                if element_id in self.mudlet_gui_state:
                    self.mudlet_gui_state[element_id]["properties"][property_name] = value

                    # Send update to client
                    self.send_mudlet_message("gui_element_updated", {
                        "element_id": element_id,
                        "properties": {property_name: value}
                    })

            except Exception as e:
                logger.log_err(f"Error updating data binding {binding_id}: {e}")

    def _get_game_state_value(self, path: str) -> Any:
        """
        Get a value from the current game state using dot notation.

        Args:
            path (str): Path to the value (e.g., "character.health.current")

        Returns:
            The value at the specified path
        """
        if not hasattr(self, 'account') or not self.account:
            return None

        char = self.account.get_puppet(self.sessid)
        if not char:
            return None

        # Simple path resolution - can be extended
        parts = path.split('.')
        if len(parts) >= 2:
            obj_name, attr_name = parts[0], parts[1]

            if obj_name == "character":
                if hasattr(char, attr_name):
                    return getattr(char, attr_name)
                elif hasattr(char, 'db') and hasattr(char.db, attr_name):
                    return getattr(char.db, attr_name)

        return None

    def disconnect(self, reason=None):
        """
        Clean up Mudlet-specific session state on disconnect.
        """
        # Clean up data bindings and GUI state
        self.data_bindings.clear()
        self.mudlet_gui_state.clear()
        self.mudlet_triggers.clear()
        self.mudlet_aliases.clear()
        self.gmcp_modules.clear()

        super().disconnect(reason)