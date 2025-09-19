"""
GMCP (Generic MUD Communication Protocol) handler for Evennia-Mudlet integration.

This module implements support for GMCP modules including Core, Char, and Room
modules with automatic data generation from Evennia objects.
"""

import json
from typing import Dict, Any, Optional, List
from django.dispatch import Signal

from evennia.utils import logger


# Signal for GMCP data updates
gmcp_data_updated = Signal(providing_args=['session', 'module', 'data'])


class GMCPHandler:
    """
    Handles GMCP (Generic MUD Communication Protocol) messages and data generation.

    GMCP provides a standardized way for MUD clients to receive structured data
    about characters, rooms, items, and other game elements.
    """

    # Supported GMCP modules
    SUPPORTED_MODULES = {
        "Core.Hello": "Core protocol negotiation",
        "Core.Goodbye": "Core protocol termination",
        "Core.KeepAlive": "Connection keep-alive",
        "Char.Stats": "Character statistics",
        "Char.Items": "Character inventory",
        "Char.Skills": "Character skills and abilities",
        "Char.Status": "Character status (health, etc.)",
        "Room.Info": "Room information",
        "Room.Players": "Players in room",
        "Room.Exits": "Room exits",
        "Comm.Channel": "Communication channels",
        "IRE.Composer": "Text composer support"
    }

    def __init__(self, session):
        """
        Initialize GMCP handler for a session.

        Args:
            session: The WebSocket session this handler is attached to
        """
        self.session = session
        self.enabled_modules = set()
        self.client_version = None
        self.server_version = "1.0"

    def negotiate_modules(self, requested_modules: List[str]) -> List[str]:
        """
        Negotiate GMCP modules with the client.

        Args:
            requested_modules (list): Modules requested by the client

        Returns:
            list: Supported modules that were accepted
        """
        supported = []
        for module in requested_modules:
            if module in self.SUPPORTED_MODULES:
                self.enabled_modules.add(module)
                supported.append(module)
                logger.log_info(f"GMCP module enabled: {module}")
            else:
                logger.log_warn(f"GMCP module not supported: {module}")

        return supported

    def process_incoming_message(self, module: str, data: Dict[str, Any]):
        """
        Process an incoming GMCP message from the client.

        Args:
            module (str): GMCP module name
            data (dict): Message data
        """
        logger.log_info(f"Processing GMCP message: {module}")

        if module == "Core.Hello":
            self._handle_core_hello(data)
        elif module == "Core.Goodbye":
            self._handle_core_goodbye(data)
        elif module == "Core.KeepAlive":
            self._handle_core_keepalive(data)
        elif module.startswith("Char."):
            self._handle_char_module(module, data)
        elif module.startswith("Room."):
            self._handle_room_module(module, data)
        elif module.startswith("Comm."):
            self._handle_comm_module(module, data)

    def send_message(self, module: str, data: Dict[str, Any]):
        """
        Send a GMCP message to the client.

        Args:
            module (str): GMCP module name
            data (dict): Message data
        """
        if hasattr(self.session, 'send_gmcp_message'):
            self.session.send_gmcp_message(module, data)
            logger.log_info(f"Sent GMCP message: {module}")
        else:
            logger.log_err("Session does not support GMCP message sending")

    def _handle_core_hello(self, data: Dict[str, Any]):
        """Handle Core.Hello message."""
        self.client_version = data.get("version", "unknown")

        # Send server hello
        self.send_message("Core.Hello", {
            "version": self.server_version,
            "modules": list(self.SUPPORTED_MODULES.keys())
        })

    def _handle_core_goodbye(self, data: Dict[str, Any]):
        """Handle Core.Goodbye message."""
        logger.log_info(f"GMCP session ended: {data.get('reason', 'unknown')}")
        self.enabled_modules.clear()

    def _handle_core_keepalive(self, data: Dict[str, Any]):
        """Handle Core.KeepAlive message."""
        # Respond with keepalive acknowledgment
        self.send_message("Core.KeepAlive", {"timestamp": data.get("timestamp")})

    def _handle_char_module(self, module: str, data: Dict[str, Any]):
        """Handle character-related GMCP modules."""
        if module == "Char.Stats":
            self._send_char_stats()
        elif module == "Char.Items":
            self._send_char_items()
        elif module == "Char.Skills":
            self._send_char_skills()
        elif module == "Char.Status":
            self._send_char_status()

    def _handle_room_module(self, module: str, data: Dict[str, Any]):
        """Handle room-related GMCP modules."""
        if module == "Room.Info":
            self._send_room_info()
        elif module == "Room.Players":
            self._send_room_players()
        elif module == "Room.Exits":
            self._send_room_exits()

    def _handle_comm_module(self, module: str, data: Dict[str, Any]):
        """Handle communication-related GMCP modules."""
        if module == "Comm.Channel":
            self._handle_channel_message(data)

    def _send_char_stats(self):
        """Send character statistics via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        stats = self._extract_char_stats(char)

        self.send_message("Char.Stats", stats)
        gmcp_data_updated.send(sender=self, session=self.session, module="Char.Stats", data=stats)

    def _send_char_items(self):
        """Send character inventory via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        items = self._extract_char_items(char)

        self.send_message("Char.Items", {"inventory": items})
        gmcp_data_updated.send(sender=self, session=self.session, module="Char.Items", data={"inventory": items})

    def _send_char_skills(self):
        """Send character skills via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        skills = self._extract_char_skills(char)

        self.send_message("Char.Skills", {"skills": skills})
        gmcp_data_updated.send(sender=self, session=self.session, module="Char.Skills", data={"skills": skills})

    def _send_char_status(self):
        """Send character status via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        status = self._extract_char_status(char)

        self.send_message("Char.Status", status)
        gmcp_data_updated.send(sender=self, session=self.session, module="Char.Status", data=status)

    def _send_room_info(self):
        """Send room information via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        if not char.location:
            return

        room_info = self._extract_room_info(char.location)

        self.send_message("Room.Info", room_info)
        gmcp_data_updated.send(sender=self, session=self.session, module="Room.Info", data=room_info)

    def _send_room_players(self):
        """Send players in room via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        if not char.location:
            return

        players = self._extract_room_players(char.location, char)

        self.send_message("Room.Players", {"players": players})
        gmcp_data_updated.send(sender=self, session=self.session, module="Room.Players", data={"players": players})

    def _send_room_exits(self):
        """Send room exits via GMCP."""
        if not self._has_character():
            return

        char = self._get_character()
        if not char.location:
            return

        exits = self._extract_room_exits(char.location, char)

        self.send_message("Room.Exits", {"exits": exits})
        gmcp_data_updated.send(sender=self, session=self.session, module="Room.Exits", data={"exits": exits})

    def _handle_channel_message(self, data: Dict[str, Any]):
        """Handle channel communication messages."""
        # This would integrate with Evennia's channel system
        channel = data.get("channel")
        message = data.get("message")

        if channel and message:
            logger.log_info(f"GMCP channel message: {channel} - {message}")
            # Forward to Evennia's channel system

    def _has_character(self) -> bool:
        """Check if the session has an active character."""
        return (hasattr(self.session, 'account') and
                self.session.account and
                self.session.account.get_puppet(self.session.sessid) is not None)

    def _get_character(self):
        """Get the active character for this session."""
        if self._has_character():
            return self.session.account.get_puppet(self.session.sessid)
        return None

    def _extract_char_stats(self, char) -> Dict[str, Any]:
        """Extract character statistics."""
        return {
            "name": char.name,
            "level": getattr(char, 'level', 1),
            "race": getattr(char, 'race', 'unknown'),
            "class": getattr(char, 'char_class', 'unknown'),
            "experience": getattr(char, 'experience', 0),
            "gold": getattr(char, 'gold', 0),
            "strength": getattr(char, 'strength', 10),
            "dexterity": getattr(char, 'dexterity', 10),
            "constitution": getattr(char, 'constitution', 10),
            "intelligence": getattr(char, 'intelligence', 10),
            "wisdom": getattr(char, 'wisdom', 10),
            "charisma": getattr(char, 'charisma', 10)
        }

    def _extract_char_items(self, char) -> List[Dict[str, Any]]:
        """Extract character inventory items."""
        items = []
        if hasattr(char, 'contents'):
            for obj in char.contents:
                if obj.is_typeclass("typeclasses.objects.Object"):  # Skip characters
                    items.append({
                        "id": obj.id,
                        "name": obj.name,
                        "description": obj.db.desc or "",
                        "weight": getattr(obj, 'weight', 0),
                        "value": getattr(obj, 'value', 0),
                        "type": obj.typeclass_path.split('.')[-1]
                    })
        return items

    def _extract_char_skills(self, char) -> List[Dict[str, Any]]:
        """Extract character skills."""
        skills = []
        # This would integrate with Evennia's trait system or custom skill system
        if hasattr(char, 'db') and hasattr(char.db, 'skills'):
            for skill_name, skill_data in char.db.skills.items():
                if isinstance(skill_data, dict):
                    skills.append({
                        "name": skill_name,
                        "level": skill_data.get("level", 0),
                        "experience": skill_data.get("experience", 0),
                        "max_level": skill_data.get("max_level", 100)
                    })
                else:
                    # Simple skill value
                    skills.append({
                        "name": skill_name,
                        "level": skill_data,
                        "experience": 0,
                        "max_level": 100
                    })
        return skills

    def _extract_char_status(self, char) -> Dict[str, Any]:
        """Extract character status information."""
        return {
            "health": getattr(char, 'health', 100),
            "max_health": getattr(char, 'max_health', 100),
            "mana": getattr(char, 'mana', 50),
            "max_mana": getattr(char, 'max_mana', 50),
            "stamina": getattr(char, 'stamina', 100),
            "max_stamina": getattr(char, 'max_stamina', 100),
            "status_effects": getattr(char, 'status_effects', [])
        }

    def _extract_room_info(self, room) -> Dict[str, Any]:
        """Extract room information."""
        return {
            "id": room.id,
            "name": room.name,
            "description": room.db.desc or "",
            "area": getattr(room, 'area', 'unknown'),
            "coordinates": getattr(room, 'coordinates', None),
            "light_level": getattr(room, 'light_level', 'normal'),
            "terrain": getattr(room, 'terrain', 'normal')
        }

    def _extract_room_players(self, room, exclude_char) -> List[Dict[str, Any]]:
        """Extract players in the room."""
        players = []
        for obj in room.contents:
            if (obj.has_account and obj != exclude_char and
                obj.is_typeclass("typeclasses.characters.Character")):
                players.append({
                    "id": obj.id,
                    "name": obj.name,
                    "level": getattr(obj, 'level', 1),
                    "race": getattr(obj, 'race', 'unknown'),
                    "status": getattr(obj, 'status', 'normal')
                })
        return players

    def _extract_room_exits(self, room, char) -> List[Dict[str, Any]]:
        """Extract room exits."""
        exits = []
        for exit_obj in room.exits:
            if exit_obj.access(char, 'view'):
                exits.append({
                    "direction": exit_obj.key,
                    "name": exit_obj.name,
                    "destination": exit_obj.destination.name if exit_obj.destination else "unknown",
                    "destination_id": exit_obj.destination.id if exit_obj.destination else None
                })
        return exits

    def trigger_data_update(self, char=None, room=None):
        """
        Trigger GMCP data updates when game state changes.

        Args:
            char: Character whose data changed
            room: Room whose data changed
        """
        # Update character data if relevant
        if char and self._has_character() and char == self._get_character():
            if "Char.Stats" in self.enabled_modules:
                self._send_char_stats()
            if "Char.Items" in self.enabled_modules:
                self._send_char_items()
            if "Char.Skills" in self.enabled_modules:
                self._send_char_skills()
            if "Char.Status" in self.enabled_modules:
                self._send_char_status()

        # Update room data if relevant
        if room and self._has_character():
            char = self._get_character()
            if char.location == room:
                if "Room.Info" in self.enabled_modules:
                    self._send_room_info()
                if "Room.Players" in self.enabled_modules:
                    self._send_room_players()
                if "Room.Exits" in self.enabled_modules:
                    self._send_room_exits()


# Signal handlers for automatic GMCP updates
def on_character_stat_change(sender, **kwargs):
    """Signal handler for character stat changes."""
    character = kwargs.get('character')
    if character:
        # Find all sessions for this character and trigger GMCP updates
        from evennia.server.sessionhandler import SESSION_HANDLER
        for session in SESSION_HANDLER.sessions.values():
            if (hasattr(session, 'gmcp_handler') and
                session.gmcp_handler._has_character() and
                session.gmcp_handler._get_character() == character):
                session.gmcp_handler.trigger_data_update(char=character)


def on_room_change(sender, **kwargs):
    """Signal handler for room changes."""
    room = kwargs.get('room')
    if room:
        # Find all sessions in this room and trigger GMCP updates
        from evennia.server.sessionhandler import SESSION_HANDLER
        for session in SESSION_HANDLER.sessions.values():
            if (hasattr(session, 'gmcp_handler') and
                session.gmcp_handler._has_character()):
                char = session.gmcp_handler._get_character()
                if char.location == room:
                    session.gmcp_handler.trigger_data_update(room=room)


# Connect signal handlers
# Note: These would need to be connected to actual Evennia signals
# gmcp_stat_changed.connect(on_character_stat_change)
# gmcp_room_changed.connect(on_room_change)