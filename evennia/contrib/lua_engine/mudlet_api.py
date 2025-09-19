"""
Mudlet Compatibility Layer for LUA Scripting

This module provides Mudlet-compatible LUA functions for triggers, aliases,
timers, GUI elements, and color formatting.
"""

import time
import re
import logging
import threading
from typing import Dict, Any, Optional, List, Callable, Union, Pattern
from weakref import WeakValueDictionary
import asyncio
from enum import Enum

logger = logging.getLogger(__name__)


class TriggerType(Enum):
    """Trigger matching types."""
    REGEX = "regex"
    EXACT = "exact"
    BEGIN = "begin"


class MudletTriggerManager:
    """Manages Mudlet-compatible triggers."""

    def __init__(self, event_manager, session_id: str):
        self.event_manager = event_manager
        self.session_id = session_id
        self.triggers: Dict[str, Dict[str, Any]] = {}
        self.trigger_counter = 0
        self.line_buffer: List[str] = []
        self._lock = threading.RLock()

    def temp_trigger(self, pattern: str, script: str, expiry_time: float = None) -> str:
        """Create a temporary trigger that expires after expiry_time seconds."""
        return self._create_trigger(pattern, script, temporary=True, expiry_time=expiry_time)

    def perm_trigger(self, name: str, parent: str = None, pattern: str = None, script: str = None) -> str:
        """Create a permanent trigger."""
        # Handle the case where parent is provided (Mudlet syntax: permTrigger(name, parent, pattern, script))
        if parent and pattern and script:
            # This is the full syntax with parent
            trigger_id = self._create_trigger(pattern, script, name=name, parent=parent, temporary=False)
        elif pattern and script and not parent:
            # Simple syntax without parent
            trigger_id = self._create_trigger(pattern, script, name=name, temporary=False)
        else:
            raise ValueError("Invalid arguments for permTrigger")
        return trigger_id

    def _create_trigger(self, pattern: str, script: str, name: str = None, parent: str = None,
                       temporary: bool = False, expiry_time: float = None) -> str:
        """Internal method to create a trigger."""
        with self._lock:
            trigger_id = name if name else f"trigger_{self.trigger_counter}"
            self.trigger_counter += 1

            # Determine trigger type from pattern
            trigger_type = self._determine_trigger_type(pattern)

            # Compile regex pattern if needed
            compiled_pattern = None
            if trigger_type == TriggerType.REGEX:
                try:
                    compiled_pattern = re.compile(pattern)
                except re.error as e:
                    raise ValueError(f"Invalid regex pattern: {e}")

            trigger_info = {
                'id': trigger_id,
                'pattern': pattern,
                'script': script,
                'type': trigger_type,
                'compiled_pattern': compiled_pattern,
                'parent': parent,
                'enabled': True,
                'temporary': temporary,
                'created_at': time.time(),
                'expiry_time': expiry_time,
                'fire_count': 0,
                'last_fire': None
            }

            self.triggers[trigger_id] = trigger_info
            logger.debug(f"Created trigger {trigger_id}: {pattern}")
            return trigger_id

    def _determine_trigger_type(self, pattern: str) -> TriggerType:
        """Determine the trigger type from the pattern."""
        # Mudlet-style pattern detection
        if pattern.startswith('^'):
            return TriggerType.BEGIN
        elif pattern.startswith('/') and pattern.endswith('/'):
            return TriggerType.REGEX
        else:
            return TriggerType.EXACT

    def kill_trigger(self, trigger_id: str) -> bool:
        """Remove a trigger."""
        with self._lock:
            if trigger_id in self.triggers:
                del self.triggers[trigger_id]
                logger.debug(f"Killed trigger {trigger_id}")
                return True
        return False

    def enable_trigger(self, trigger_id: str) -> bool:
        """Enable a trigger."""
        with self._lock:
            if trigger_id in self.triggers:
                self.triggers[trigger_id]['enabled'] = True
                logger.debug(f"Enabled trigger {trigger_id}")
                return True
        return False

    def disable_trigger(self, trigger_id: str) -> bool:
        """Disable a trigger."""
        with self._lock:
            if trigger_id in self.triggers:
                self.triggers[trigger_id]['enabled'] = False
                logger.debug(f"Disabled trigger {trigger_id}")
                return True
        return False

    def process_line(self, line: str) -> List[Dict[str, Any]]:
        """Process a line of text against all enabled triggers."""
        fired_triggers = []

        with self._lock:
            for trigger_id, trigger in self.triggers.items():
                if not trigger['enabled']:
                    continue

                # Check for expiry
                if trigger['temporary'] and trigger['expiry_time']:
                    if time.time() - trigger['created_at'] > trigger['expiry_time']:
                        self.kill_trigger(trigger_id)
                        continue

                # Match based on trigger type
                matches = self._match_trigger(trigger, line)
                if matches is not None:
                    fired_triggers.append({
                        'trigger_id': trigger_id,
                        'matches': matches,
                        'script': trigger['script']
                    })

                    # Update trigger statistics
                    trigger['fire_count'] += 1
                    trigger['last_fire'] = time.time()

        return fired_triggers

    def _match_trigger(self, trigger: Dict[str, Any], line: str) -> Optional[List[str]]:
        """Match a line against a trigger pattern."""
        pattern = trigger['pattern']
        trigger_type = trigger['type']

        if trigger_type == TriggerType.EXACT:
            if pattern == line:
                return [line]  # Mudlet returns matches array
            return None

        elif trigger_type == TriggerType.BEGIN:
            # Remove the ^ prefix for matching
            clean_pattern = pattern[1:] if pattern.startswith('^') else pattern
            if line.startswith(clean_pattern):
                return [line]
            return None

        elif trigger_type == TriggerType.REGEX:
            # Remove the / prefix and suffix for matching
            if pattern.startswith('/') and pattern.endswith('/'):
                regex_pattern = pattern[1:-1]
            else:
                regex_pattern = pattern

            compiled = trigger.get('compiled_pattern')
            if compiled:
                match = compiled.search(line)
                if match:
                    # Return all capture groups (Mudlet-style)
                    return list(match.groups()) if match.groups() else [match.group(0)]
            return None

        return None


class MudletAliasManager:
    """Manages Mudlet-compatible aliases."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.aliases: Dict[str, Dict[str, Any]] = {}
        self.alias_counter = 0
        self._lock = threading.RLock()

    def temp_alias(self, pattern: str, script: str, expiry_time: float = None) -> str:
        """Create a temporary alias."""
        return self._create_alias(pattern, script, temporary=True, expiry_time=expiry_time)

    def perm_alias(self, name: str, parent: str = None, pattern: str = None, script: str = None) -> str:
        """Create a permanent alias."""
        if parent and pattern and script:
            alias_id = self._create_alias(pattern, script, name=name, parent=parent, temporary=False)
        elif pattern and script and not parent:
            alias_id = self._create_alias(pattern, script, name=name, temporary=False)
        else:
            raise ValueError("Invalid arguments for permAlias")
        return alias_id

    def _create_alias(self, pattern: str, script: str, name: str = None, parent: str = None,
                     temporary: bool = False, expiry_time: float = None) -> str:
        """Internal method to create an alias."""
        with self._lock:
            alias_id = name if name else f"alias_{self.alias_counter}"
            self.alias_counter += 1

            # Compile regex pattern if needed
            compiled_pattern = None
            if self._is_regex_pattern(pattern):
                try:
                    compiled_pattern = re.compile(pattern)
                except re.error as e:
                    raise ValueError(f"Invalid regex pattern: {e}")

            alias_info = {
                'id': alias_id,
                'pattern': pattern,
                'script': script,
                'compiled_pattern': compiled_pattern,
                'parent': parent,
                'enabled': True,
                'temporary': temporary,
                'created_at': time.time(),
                'expiry_time': expiry_time,
                'fire_count': 0,
                'last_fire': None
            }

            self.aliases[alias_id] = alias_info
            logger.debug(f"Created alias {alias_id}: {pattern}")
            return alias_id

    def _is_regex_pattern(self, pattern: str) -> bool:
        """Check if pattern contains regex special characters."""
        return bool(re.search(r'[.*+?^${}()|[\]\\]', pattern))

    def kill_alias(self, alias_id: str) -> bool:
        """Remove an alias."""
        with self._lock:
            if alias_id in self.aliases:
                del self.aliases[alias_id]
                logger.debug(f"Killed alias {alias_id}")
                return True
        return False

    def enable_alias(self, alias_id: str) -> bool:
        """Enable an alias."""
        with self._lock:
            if alias_id in self.aliases:
                self.aliases[alias_id]['enabled'] = True
                logger.debug(f"Enabled alias {alias_id}")
                return True
        return False

    def disable_alias(self, alias_id: str) -> bool:
        """Disable an alias."""
        with self._lock:
            if alias_id in self.aliases:
                self.aliases[alias_id]['enabled'] = False
                logger.debug(f"Disabled alias {alias_id}")
                return True
        return False

    def process_command(self, command: str) -> Optional[Dict[str, Any]]:
        """Process a command against all enabled aliases."""
        with self._lock:
            for alias_id, alias in self.aliases.items():
                if not alias['enabled']:
                    continue

                # Check for expiry
                if alias['temporary'] and alias['expiry_time']:
                    if time.time() - alias['created_at'] > alias['expiry_time']:
                        self.kill_alias(alias_id)
                        continue

                # Match command against alias pattern
                matches = self._match_alias(alias, command)
                if matches is not None:
                    # Update alias statistics
                    alias['fire_count'] += 1
                    alias['last_fire'] = time.time()

                    return {
                        'alias_id': alias_id,
                        'matches': matches,
                        'script': alias['script'],
                        'original_command': command
                    }

        return None

    def _match_alias(self, alias: Dict[str, Any], command: str) -> Optional[List[str]]:
        """Match a command against an alias pattern."""
        pattern = alias['pattern']
        compiled = alias.get('compiled_pattern')

        if compiled:
            # Regex matching
            match = compiled.search(command)
            if match:
                return list(match.groups()) if match.groups() else [match.group(0)]
        else:
            # Exact matching
            if pattern == command:
                return [command]

        return None


class MudletTimerManager:
    """Manages Mudlet-compatible timers."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.timers: Dict[str, Dict[str, Any]] = {}
        self.timer_counter = 0
        self._lock = threading.RLock()

    def temp_timer(self, time_interval: float, script: str, repeats: int = 1) -> str:
        """Create a temporary timer."""
        return self._create_timer(time_interval, script, temporary=True, repeats=repeats)

    def perm_timer(self, name: str, parent: str = None, time_interval: float = None, script: str = None) -> str:
        """Create a permanent timer."""
        if parent and time_interval and script:
            timer_id = self._create_timer(time_interval, script, name=name, parent=parent, temporary=False)
        elif time_interval and script and not parent:
            timer_id = self._create_timer(time_interval, script, name=name, temporary=False)
        else:
            raise ValueError("Invalid arguments for permTimer")
        return timer_id

    def _create_timer(self, time_interval: float, script: str, name: str = None, parent: str = None,
                     temporary: bool = False, repeats: int = 1) -> str:
        """Internal method to create a timer."""
        with self._lock:
            timer_id = name if name else f"timer_{self.timer_counter}"
            self.timer_counter += 1

            timer_info = {
                'id': timer_id,
                'interval': time_interval,
                'script': script,
                'parent': parent,
                'enabled': True,
                'temporary': temporary,
                'repeats': repeats,
                'remaining': repeats,
                'created_at': time.time(),
                'next_fire': time.time() + time_interval,
                'fire_count': 0,
                'last_fire': None,
                'drift_compensation': True
            }

            self.timers[timer_id] = timer_info

            # Start the timer thread
            self._start_timer_thread(timer_id)

            logger.debug(f"Created timer {timer_id}: {time_interval}s")
            return timer_id

    def kill_timer(self, timer_id: str) -> bool:
        """Remove a timer."""
        with self._lock:
            if timer_id in self.timers:
                self.timers[timer_id]['enabled'] = False  # Signal thread to stop
                del self.timers[timer_id]
                logger.debug(f"Killed timer {timer_id}")
                return True
        return False

    def enable_timer(self, timer_id: str) -> bool:
        """Enable a timer."""
        with self._lock:
            if timer_id in self.timers:
                self.timers[timer_id]['enabled'] = True
                self.timers[timer_id]['next_fire'] = time.time() + self.timers[timer_id]['interval']
                self._start_timer_thread(timer_id)
                logger.debug(f"Enabled timer {timer_id}")
                return True
        return False

    def disable_timer(self, timer_id: str) -> bool:
        """Disable a timer."""
        with self._lock:
            if timer_id in self.timers:
                self.timers[timer_id]['enabled'] = False
                logger.debug(f"Disabled timer {timer_id}")
                return True
        return False

    def adjust_timer(self, timer_id: str, new_interval: float) -> bool:
        """Adjust the interval of a timer."""
        with self._lock:
            if timer_id in self.timers:
                self.timers[timer_id]['interval'] = new_interval
                if self.timers[timer_id]['enabled']:
                    self.timers[timer_id]['next_fire'] = time.time() + new_interval
                logger.debug(f"Adjusted timer {timer_id} to {new_interval}s")
                return True
        return False

    def _start_timer_thread(self, timer_id: str):
        """Start a timer thread for the given timer."""
        def timer_thread():
            while True:
                with self._lock:
                    timer = self.timers.get(timer_id)
                    if not timer or not timer['enabled']:
                        break

                    current_time = time.time()

                    # Drift compensation
                    if timer['drift_compensation'] and timer['last_fire']:
                        # Adjust for drift
                        expected_next = timer['last_fire'] + timer['interval']
                        drift = current_time - expected_next
                        if abs(drift) < timer['interval'] * 0.1:  # Less than 10% drift
                            timer['next_fire'] = expected_next + timer['interval']
                        else:
                            # Reset timing if drift is too large
                            timer['next_fire'] = current_time + timer['interval']

                    if current_time >= timer['next_fire']:
                        try:
                            # Execute the timer script (this would be handled by LUA runtime)
                            logger.debug(f"Firing timer {timer_id}")

                            # Update statistics
                            timer['fire_count'] += 1
                            timer['last_fire'] = current_time
                            timer['remaining'] -= 1

                            if timer['remaining'] <= 0:
                                if timer['temporary']:
                                    del self.timers[timer_id]
                                else:
                                    timer['remaining'] = timer['repeats']
                                    timer['next_fire'] = current_time + timer['interval']
                            else:
                                timer['next_fire'] = current_time + timer['interval']

                        except Exception as e:
                            logger.error(f"Error in timer {timer_id}: {e}")
                            break

                time.sleep(0.01)  # Small sleep to prevent busy waiting

        thread = threading.Thread(target=timer_thread, daemon=True)
        thread.start()


class MudletGUIManager:
    """Manages Mudlet-compatible GUI elements."""

    def __init__(self, websocket_handler=None):
        self.websocket_handler = websocket_handler
        self.gui_elements: Dict[str, Dict[str, Any]] = {}
        self.element_counter = 0
        self._lock = threading.RLock()

    def create_label(self, name: str, x: int, y: int, width: int, height: int,
                    fill_background: bool = False) -> bool:
        """Create a label GUI element."""
        return self._create_element('label', name, {
            'x': x, 'y': y, 'width': width, 'height': height,
            'fill_background': fill_background,
            'text': '',
            'foreground_color': '#ffffff',
            'background_color': '#000000'
        })

    def move_window(self, name: str, x: int, y: int) -> bool:
        """Move a GUI element."""
        return self._update_element_property(name, 'x', x) and self._update_element_property(name, 'y', y)

    def resize_window(self, name: str, width: int, height: int) -> bool:
        """Resize a GUI element."""
        return self._update_element_property(name, 'width', width) and self._update_element_property(name, 'height', height)

    def set_label_text(self, name: str, text: str) -> bool:
        """Set the text of a label."""
        return self._update_element_property(name, 'text', text)

    def echo(self, text: str, window_name: str = None) -> bool:
        """Echo text to a window."""
        if window_name:
            return self._append_text(window_name, text)
        # Default to main window
        return self._send_websocket_message({
            'type': 'echo',
            'text': text
        })

    def cecho(self, text: str, window_name: str = None) -> bool:
        """Echo colored text to a window."""
        # Parse Mudlet color codes
        formatted_text = self._parse_color_codes(text)
        return self.echo(formatted_text, window_name)

    def create_gauge(self, name: str, x: int, y: int, width: int, height: int,
                    r: int = 255, g: int = 0, b: int = 0) -> bool:
        """Create a gauge/progress bar."""
        return self._create_element('gauge', name, {
            'x': x, 'y': y, 'width': width, 'height': height,
            'current_value': 0,
            'max_value': 100,
            'color': f'rgb({r},{g},{b})',
            'background_color': '#333333'
        })

    def set_gauge_value(self, name: str, current: int, max_val: int) -> bool:
        """Set the value of a gauge."""
        return (self._update_element_property(name, 'current_value', current) and
                self._update_element_property(name, 'max_value', max_val))

    def _create_element(self, element_type: str, name: str, properties: Dict[str, Any]) -> bool:
        """Create a GUI element."""
        with self._lock:
            if name in self.gui_elements:
                logger.warning(f"GUI element {name} already exists")
                return False

            element = {
                'id': name,
                'type': element_type,
                'properties': properties.copy(),
                'created_at': time.time()
            }

            self.gui_elements[name] = element

            # Send creation message via websocket
            message = {
                'type': f'create_{element_type}',
                'id': name,
                'properties': properties
            }
            self._send_websocket_message(message)

            logger.debug(f"Created GUI element {name} of type {element_type}")
            return True

    def _update_element_property(self, name: str, property_name: str, value: Any) -> bool:
        """Update a property of a GUI element."""
        with self._lock:
            if name not in self.gui_elements:
                logger.warning(f"GUI element {name} does not exist")
                return False

            self.gui_elements[name]['properties'][property_name] = value

            # Send update message via websocket
            message = {
                'type': 'update_element',
                'id': name,
                'property': property_name,
                'value': value
            }
            self._send_websocket_message(message)

            return True

    def _append_text(self, window_name: str, text: str) -> bool:
        """Append text to a window."""
        return self._update_element_property(window_name, 'text', text)

    def _send_websocket_message(self, message: Dict[str, Any]) -> bool:
        """Send a message via websocket."""
        if self.websocket_handler:
            try:
                # This would integrate with the websocket handler
                asyncio.create_task(self.websocket_handler.send_mudlet_message(message))
                return True
            except Exception as e:
                logger.error(f"Error sending websocket message: {e}")
                return False
        return True  # Return true if no handler (for testing)

    def _parse_color_codes(self, text: str) -> str:
        """Parse Mudlet color codes and convert to HTML/CSS."""
        # Basic color code parsing - expand this based on Mudlet specifications
        result = text

        # Handle <color> tags and other Mudlet color formats
        # This is a simplified implementation - Mudlet has extensive color support

        return result


class MudletColorManager:
    """Manages Mudlet-compatible color functions."""

    def __init__(self):
        self.color_map = {
            # Standard Mudlet color names
            'red': '#FF0000',
            'green': '#00FF00',
            'blue': '#0000FF',
            'yellow': '#FFFF00',
            'cyan': '#00FFFF',
            'magenta': '#FF00FF',
            'white': '#FFFFFF',
            'black': '#000000',
            'gray': '#808080',
            # Add more colors as needed
        }

    def fg(self, color: Union[str, int]) -> str:
        """Set foreground color."""
        color_code = self._resolve_color(color)
        return f'<span style="color: {color_code}">'

    def bg(self, color: Union[str, int]) -> str:
        """Set background color."""
        color_code = self._resolve_color(color)
        return f'<span style="background-color: {color_code}">'

    def cecho(self, text: str) -> str:
        """Echo colored text with Mudlet color codes."""
        # Parse and convert Mudlet color codes to HTML
        return self._parse_mudlet_colors(text)

    def decho(self, text: str) -> str:
        """Echo text with decimal RGB colors."""
        # Parse decimal RGB color codes
        return self._parse_decimal_colors(text)

    def hecho(self, text: str) -> str:
        """Echo text with hexadecimal colors."""
        # Parse hex color codes
        return self._parse_hex_colors(text)

    def _resolve_color(self, color: Union[str, int]) -> str:
        """Resolve a color name or code to hex format."""
        if isinstance(color, str):
            # Check if it's a named color
            if color.lower() in self.color_map:
                return self.color_map[color.lower()]
            # Check if it's a hex color
            if color.startswith('#'):
                return color.upper()
            # Try to parse as RGB string
            if ',' in color:
                parts = color.split(',')
                if len(parts) == 3:
                    try:
                        r, g, b = [int(x.strip()) for x in parts]
                        return f'#{r:02X}{g:02X}{b:02X}'
                    except ValueError:
                        pass
        elif isinstance(color, int):
            # Mudlet-style color codes
            return self._mudlet_color_code(color)

        # Default to white
        return '#FFFFFF'

    def _mudlet_color_code(self, code: int) -> str:
        """Convert Mudlet color code to hex."""
        # Mudlet uses ANSI-like color codes
        ansi_colors = [
            '#000000', '#800000', '#008000', '#808000', '#000080', '#800080', '#008080', '#C0C0C0',
            '#808080', '#FF0000', '#00FF00', '#FFFF00', '#0000FF', '#FF00FF', '#00FFFF', '#FFFFFF'
        ]

        if 0 <= code < len(ansi_colors):
            return ansi_colors[code]
        return '#FFFFFF'

    def _parse_mudlet_colors(self, text: str) -> str:
        """Parse Mudlet color codes in text."""
        # This is a simplified parser - Mudlet has complex color syntax
        result = text

        # Handle basic color tags like <red>, </red>, etc.
        for color_name, hex_code in self.color_map.items():
            result = result.replace(f'<{color_name}>', f'<span style="color: {hex_code}">')
            result = result.replace(f'</{color_name}>', '</span>')

        return result

    def _parse_decimal_colors(self, text: str) -> str:
        """Parse decimal RGB color codes."""
        # Look for patterns like <128,64,32>text</>
        import re
        pattern = r'<(\d+),(\d+),(\d+)>(.*?)</>'
        def replace_func(match):
            r, g, b, content = match.groups()
            color = f'#{int(r):02X}{int(g):02X}{int(b):02X}'
            return f'<span style="color: {color}">{content}</span>'

        return re.sub(pattern, replace_func, text)

    def _parse_hex_colors(self, text: str) -> str:
        """Parse hexadecimal color codes."""
        # Look for patterns like <#FF0000>text</>
        import re
        pattern = r'<#([0-9A-Fa-f]{6})>(.*?)</>'
        def replace_func(match):
            color, content = match.groups()
            return f'<span style="color: #{color.upper()}">{content}</span>'

        return re.sub(pattern, replace_func, text)


class MudletAPI:
    """
    Mudlet Compatibility API for LUA Scripting.

    Provides all Mudlet-compatible functions for triggers, aliases, timers,
    GUI elements, and color formatting.
    """

    def __init__(self, runtime_manager, session_id: str, websocket_handler=None):
        self.runtime_manager = runtime_manager
        self.session_id = session_id

        # Initialize managers
        self.trigger_manager = MudletTriggerManager(None, session_id)  # Will set event_manager later
        self.alias_manager = MudletAliasManager(session_id)
        self.timer_manager = MudletTimerManager(session_id)
        self.gui_manager = MudletGUIManager(websocket_handler)
        self.color_manager = MudletColorManager()

    def set_event_manager(self, event_manager):
        """Set the event manager for trigger integration."""
        self.trigger_manager.event_manager = event_manager

    def get_api_table(self) -> Dict[str, Any]:
        """Get the complete Mudlet API table for LUA."""
        return {
            # Trigger functions
            'tempTrigger': self._create_temp_trigger(),
            'permTrigger': self._create_perm_trigger(),
            'killTrigger': self._create_kill_trigger(),
            'enableTrigger': self._create_enable_trigger(),
            'disableTrigger': self._create_disable_trigger(),

            # Alias functions
            'tempAlias': self._create_temp_alias(),
            'permAlias': self._create_perm_alias(),
            'killAlias': self._create_kill_alias(),
            'enableAlias': self._create_enable_alias(),
            'disableAlias': self._create_disable_alias(),

            # Timer functions
            'tempTimer': self._create_temp_timer(),
            'permTimer': self._create_perm_timer(),
            'killTimer': self._create_kill_timer(),
            'enableTimer': self._create_enable_timer(),
            'disableTimer': self._create_disable_timer(),
            'adjustTimer': self._create_adjust_timer(),

            # GUI functions
            'createLabel': self._create_create_label(),
            'moveWindow': self._create_move_window(),
            'resizeWindow': self._create_resize_window(),
            'setLabelText': self._create_set_label_text(),
            'echo': self._create_echo(),
            'cecho': self._create_cecho(),
            'createGauge': self._create_create_gauge(),
            'setGaugeValue': self._create_set_gauge_value(),

            # Color functions
            'fg': self._create_fg(),
            'bg': self._create_bg(),
            'cecho': self._create_cecho(),  # Override GUI cecho for color cecho
            'decho': self._create_decho(),
            'hecho': self._create_hecho(),
        }

    # Trigger function creators
    def _create_temp_trigger(self) -> Callable:
        def tempTrigger(pattern: str, script: str, expiry_time: float = None) -> str:
            return self.trigger_manager.temp_trigger(pattern, script, expiry_time)
        return tempTrigger

    def _create_perm_trigger(self) -> Callable:
        def permTrigger(name: str, parent: str = None, pattern: str = None, script: str = None) -> str:
            return self.trigger_manager.perm_trigger(name, parent, pattern, script)
        return permTrigger

    def _create_kill_trigger(self) -> Callable:
        def killTrigger(trigger_id: str) -> bool:
            return self.trigger_manager.kill_trigger(trigger_id)
        return killTrigger

    def _create_enable_trigger(self) -> Callable:
        def enableTrigger(trigger_id: str) -> bool:
            return self.trigger_manager.enable_trigger(trigger_id)
        return enableTrigger

    def _create_disable_trigger(self) -> Callable:
        def disableTrigger(trigger_id: str) -> bool:
            return self.trigger_manager.disable_trigger(trigger_id)
        return disableTrigger

    # Alias function creators
    def _create_temp_alias(self) -> Callable:
        def tempAlias(pattern: str, script: str, expiry_time: float = None) -> str:
            return self.alias_manager.temp_alias(pattern, script, expiry_time)
        return tempAlias

    def _create_perm_alias(self) -> Callable:
        def permAlias(name: str, parent: str = None, pattern: str = None, script: str = None) -> str:
            return self.alias_manager.perm_alias(name, parent, pattern, script)
        return permAlias

    def _create_kill_alias(self) -> Callable:
        def killAlias(alias_id: str) -> bool:
            return self.alias_manager.kill_alias(alias_id)
        return killAlias

    def _create_enable_alias(self) -> Callable:
        def enableAlias(alias_id: str) -> bool:
            return self.alias_manager.enable_alias(alias_id)
        return enableAlias

    def _create_disable_alias(self) -> Callable:
        def disableAlias(alias_id: str) -> bool:
            return self.alias_manager.disable_alias(alias_id)
        return disableAlias

    # Timer function creators
    def _create_temp_timer(self) -> Callable:
        def tempTimer(time_interval: float, script: str, repeats: int = 1) -> str:
            return self.timer_manager.temp_timer(time_interval, script, repeats)
        return tempTimer

    def _create_perm_timer(self) -> Callable:
        def permTimer(name: str, parent: str = None, time_interval: float = None, script: str = None) -> str:
            return self.timer_manager.perm_timer(name, parent, time_interval, script)
        return permTimer

    def _create_kill_timer(self) -> Callable:
        def killTimer(timer_id: str) -> bool:
            return self.timer_manager.kill_timer(timer_id)
        return killTimer

    def _create_enable_timer(self) -> Callable:
        def enableTimer(timer_id: str) -> bool:
            return self.timer_manager.enable_timer(timer_id)
        return enableTimer

    def _create_disable_timer(self) -> Callable:
        def disableTimer(timer_id: str) -> bool:
            return self.timer_manager.disable_timer(timer_id)
        return disableTimer

    def _create_adjust_timer(self) -> Callable:
        def adjustTimer(timer_id: str, new_interval: float) -> bool:
            return self.timer_manager.adjust_timer(timer_id, new_interval)
        return adjustTimer

    # GUI function creators
    def _create_create_label(self) -> Callable:
        def createLabel(name: str, x: int, y: int, width: int, height: int, fill_background: bool = False) -> bool:
            return self.gui_manager.create_label(name, x, y, width, height, fill_background)
        return createLabel

    def _create_move_window(self) -> Callable:
        def moveWindow(name: str, x: int, y: int) -> bool:
            return self.gui_manager.move_window(name, x, y)
        return moveWindow

    def _create_resize_window(self) -> Callable:
        def resizeWindow(name: str, width: int, height: int) -> bool:
            return self.gui_manager.resize_window(name, width, height)
        return resizeWindow

    def _create_set_label_text(self) -> Callable:
        def setLabelText(name: str, text: str) -> bool:
            return self.gui_manager.set_label_text(name, text)
        return setLabelText

    def _create_echo(self) -> Callable:
        def echo(text: str, window_name: str = None) -> bool:
            return self.gui_manager.echo(text, window_name)
        return echo

    def _create_cecho(self) -> Callable:
        def cecho(text: str, window_name: str = None) -> bool:
            return self.gui_manager.cecho(text, window_name)
        return cecho

    def _create_create_gauge(self) -> Callable:
        def createGauge(name: str, x: int, y: int, width: int, height: int, r: int = 255, g: int = 0, b: int = 0) -> bool:
            return self.gui_manager.create_gauge(name, x, y, width, height, r, g, b)
        return createGauge

    def _create_set_gauge_value(self) -> Callable:
        def setGaugeValue(name: str, current: int, max_val: int) -> bool:
            return self.gui_manager.set_gauge_value(name, current, max_val)
        return setGaugeValue

    # Color function creators
    def _create_fg(self) -> Callable:
        def fg(color: Union[str, int]) -> str:
            return self.color_manager.fg(color)
        return fg

    def _create_bg(self) -> Callable:
        def bg(color: Union[str, int]) -> str:
            return self.color_manager.bg(color)
        return bg

    def _create_decho(self) -> Callable:
        def decho(text: str) -> str:
            return self.color_manager.decho(text)
        return decho

    def _create_hecho(self) -> Callable:
        def hecho(text: str) -> str:
            return self.color_manager.hecho(text)
        return hecho