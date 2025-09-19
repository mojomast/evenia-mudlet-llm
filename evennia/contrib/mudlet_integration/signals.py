"""
Signal handlers for automatic GMCP data generation.

This module connects to Evennia's signal system to automatically
generate and send GMCP data updates when game objects change.
"""

from django.dispatch import receiver
from evennia.utils import logger

# Import GMCP signal from handler
from .gmcp_handler import gmcp_data_updated


def connect_signals():
    """
    Connect GMCP signal handlers to Evennia's signals.

    This function should be called during app initialization to
    set up automatic GMCP data generation.
    """
    # Import here to avoid circular imports
    from evennia.signals import (
        obj_create, obj_delete, obj_move,
        char_health_changed, char_mana_changed,
        char_stat_changed, char_skill_changed,
        room_desc_changed, room_exits_changed
    )

    # Connect handlers
    obj_create.connect(on_object_created)
    obj_delete.connect(on_object_deleted)
    obj_move.connect(on_object_moved)

    char_health_changed.connect(on_character_health_changed)
    char_mana_changed.connect(on_character_mana_changed)
    char_stat_changed.connect(on_character_stat_changed)
    char_skill_changed.connect(on_character_skill_changed)

    room_desc_changed.connect(on_room_description_changed)
    room_exits_changed.connect(on_room_exits_changed)

    logger.log_info("GMCP signal handlers connected")


@receiver(obj_create)
def on_object_created(sender, **kwargs):
    """Handle object creation events."""
    obj = kwargs.get('object')
    if not obj:
        return

    # Update GMCP data for all sessions that might be affected
    _update_affected_sessions(obj)


@receiver(obj_delete)
def on_object_deleted(sender, **kwargs):
    """Handle object deletion events."""
    obj = kwargs.get('object')
    if not obj:
        return

    # Update GMCP data for all sessions that might be affected
    _update_affected_sessions(obj)


@receiver(obj_move)
def on_object_moved(sender, **kwargs):
    """Handle object movement events."""
    obj = kwargs.get('object')
    source_location = kwargs.get('source_location')
    destination = kwargs.get('destination')

    if not obj:
        return

    # Update GMCP data for sessions in both source and destination
    if source_location:
        _update_room_sessions(source_location)

    if destination:
        _update_room_sessions(destination)

    # If a character moved, update their personal GMCP data
    if obj.has_account:
        _update_character_sessions(obj)


@receiver(char_health_changed)
def on_character_health_changed(sender, **kwargs):
    """Handle character health changes."""
    character = kwargs.get('character')
    if not character:
        return

    # Update character status for affected sessions
    _update_character_sessions(character)


@receiver(char_mana_changed)
def on_character_mana_changed(sender, **kwargs):
    """Handle character mana changes."""
    character = kwargs.get('character')
    if not character:
        return

    # Update character status for affected sessions
    _update_character_sessions(character)


@receiver(char_stat_changed)
def on_character_stat_changed(sender, **kwargs):
    """Handle character stat changes."""
    character = kwargs.get('character')
    if not character:
        return

    # Update character stats for affected sessions
    _update_character_sessions(character)


@receiver(char_skill_changed)
def on_character_skill_changed(sender, **kwargs):
    """Handle character skill changes."""
    character = kwargs.get('character')
    if not character:
        return

    # Update character skills for affected sessions
    _update_character_sessions(character)


@receiver(room_desc_changed)
def on_room_description_changed(sender, **kwargs):
    """Handle room description changes."""
    room = kwargs.get('room')
    if not room:
        return

    # Update room info for all sessions in the room
    _update_room_sessions(room)


@receiver(room_exits_changed)
def on_room_exits_changed(sender, **kwargs):
    """Handle room exit changes."""
    room = kwargs.get('room')
    if not room:
        return

    # Update room exits for all sessions in the room
    _update_room_sessions(room)


def _update_affected_sessions(obj):
    """
    Update GMCP data for sessions that might be affected by an object change.

    Args:
        obj: The object that changed
    """
    from evennia.server.sessionhandler import SESSION_HANDLER

    for session in SESSION_HANDLER.sessions.values():
        if hasattr(session, 'gmcp_handler'):
            try:
                # If this is a character, update their data
                if obj.has_account:
                    session.gmcp_handler.trigger_data_update(char=obj)

                # If this is in a room that someone is in, update room data
                if hasattr(obj, 'location') and obj.location:
                    session.gmcp_handler.trigger_data_update(room=obj.location)

            except Exception as e:
                logger.log_err(f"Error updating GMCP data for session {session.sessid}: {e}")


def _update_character_sessions(character):
    """
    Update GMCP data for sessions controlling a specific character.

    Args:
        character: The character whose data should be updated
    """
    from evennia.server.sessionhandler import SESSION_HANDLER

    for session in SESSION_HANDLER.sessions.values():
        if (hasattr(session, 'gmcp_handler') and
            session.gmcp_handler._has_character() and
            session.gmcp_handler._get_character() == character):
            try:
                session.gmcp_handler.trigger_data_update(char=character)
            except Exception as e:
                logger.log_err(f"Error updating character GMCP data for session {session.sessid}: {e}")


def _update_room_sessions(room):
    """
    Update GMCP data for all sessions in a specific room.

    Args:
        room: The room whose data should be updated
    """
    from evennia.server.sessionhandler import SESSION_HANDLER

    for session in SESSION_HANDLER.sessions.values():
        if (hasattr(session, 'gmcp_handler') and
            session.gmcp_handler._has_character()):
            char = session.gmcp_handler._get_character()
            if char.location == room:
                try:
                    session.gmcp_handler.trigger_data_update(room=room)
                except Exception as e:
                    logger.log_err(f"Error updating room GMCP data for session {session.sessid}: {e}")


def trigger_manual_gmcp_update(session, modules=None):
    """
    Manually trigger GMCP updates for a session.

    Args:
        session: The session to update
        modules: List of specific modules to update, or None for all enabled modules
    """
    if not hasattr(session, 'gmcp_handler'):
        return

    handler = session.gmcp_handler

    if modules:
        for module in modules:
            if module in handler.enabled_modules:
                if module.startswith("Char."):
                    handler._send_char_stats()
                elif module == "Char.Items":
                    handler._send_char_items()
                elif module == "Char.Skills":
                    handler._send_char_skills()
                elif module == "Char.Status":
                    handler._send_char_status()
                elif module.startswith("Room."):
                    handler._send_room_info()
                    handler._send_room_players()
                    handler._send_room_exits()
    else:
        # Update all enabled modules
        handler.trigger_data_update(
            char=handler._get_character() if handler._has_character() else None,
            room=handler._get_character().location if handler._has_character() and handler._get_character().location else None
        )


# Custom signals for Mudlet-specific events
mudlet_gui_created = gmcp_data_updated  # Re-use GMCP signal for GUI events
mudlet_trigger_synced = gmcp_data_updated
mudlet_alias_synced = gmcp_data_updated