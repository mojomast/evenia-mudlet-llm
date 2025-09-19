# Mudlet Integration Protocol Specification

## Overview

This document specifies the JSON message format for Mudlet-compatible WebSocket communication in Evennia. The protocol extends Evennia's standard WebSocket messages to provide Mudlet-style GUI elements, trigger/alias synchronization, GMCP support, and real-time data streaming.

## Message Structure

All messages follow this base structure:

```json
{
  "type": "message_type",
  "id": "unique_message_id",
  "timestamp": 1234567890.123,
  "data": {
    // Message-specific data
  }
}
```

### Common Fields
- `type` (string): The message type identifier
- `id` (string, optional): Unique identifier for the message
- `timestamp` (number, optional): Unix timestamp with milliseconds
- `data` (object): Message-specific payload

## GUI Element Messages

### Window Management

#### Create Window
Creates a new GUI window or panel.

```json
{
  "type": "create_window",
  "id": "combat_window",
  "data": {
    "title": "Combat Log",
    "x": 100,
    "y": 100,
    "width": 400,
    "height": 300,
    "resizable": true,
    "dockable": true,
    "background_color": "#1e1e1e",
    "border_style": "solid",
    "border_color": "#444444",
    "opacity": 1.0
  }
}
```

#### Update Window Properties
Updates properties of an existing window.

```json
{
  "type": "update_window",
  "id": "combat_window",
  "data": {
    "x": 150,
    "y": 150,
    "width": 500,
    "height": 350,
    "background_color": "#2a2a2a"
  }
}
```

#### Destroy Window
Removes a GUI window.

```json
{
  "type": "destroy_window",
  "id": "combat_window"
}
```

### Interactive Elements

#### Create Gauge
Creates a progress bar or gauge for displaying numeric values.

```json
{
  "type": "create_gauge",
  "id": "health_bar",
  "data": {
    "parent": "status_window",
    "x": 10,
    "y": 10,
    "width": 200,
    "height": 20,
    "orientation": "horizontal",
    "min_value": 0,
    "max_value": 100,
    "current_value": 75,
    "fill_color": "#ff0000",
    "background_color": "#333333",
    "border_color": "#666666",
    "text_overlay": "HP: {current}/{max}",
    "font_size": 12,
    "font_color": "#ffffff"
  }
}
```

#### Update Gauge
Updates gauge value and appearance.

```json
{
  "type": "update_gauge",
  "id": "health_bar",
  "data": {
    "current_value": 50,
    "fill_color": "#ffff00",
    "text_overlay": "HP: 50/100"
  }
}
```

#### Create Button
Creates an interactive button with callback functionality.

```json
{
  "type": "create_button",
  "id": "attack_button",
  "data": {
    "parent": "combat_window",
    "text": "Attack",
    "x": 10,
    "y": 10,
    "width": 80,
    "height": 25,
    "background_color": "#4a90e2",
    "text_color": "#ffffff",
    "border_color": "#357abd",
    "callback": "player_attack",
    "hotkey": "Ctrl+A",
    "tooltip": "Attack the target",
    "enabled": true
  }
}
```

#### Create Label
Creates a text label for displaying information.

```json
{
  "type": "create_label",
  "id": "status_label",
  "data": {
    "parent": "status_window",
    "text": "Status: Normal",
    "x": 10,
    "y": 50,
    "width": 150,
    "height": 20,
    "font_size": 14,
    "font_color": "#ffffff",
    "background_color": "transparent",
    "alignment": "left",
    "word_wrap": false
  }
}
```

#### Update Label
Updates label text and appearance.

```json
{
  "type": "update_label",
  "id": "status_label",
  "data": {
    "text": "Status: Poisoned",
    "font_color": "#ff6b6b"
  }
}
```

## Trigger and Alias Messages

### Trigger Synchronization

#### Sync Trigger
Synchronizes a trigger pattern and script between server and client.

```json
{
  "type": "sync_trigger",
  "id": "health_trigger",
  "data": {
    "name": "Health Update Trigger",
    "pattern": "^Your health is now (\\d+)/(\\d+)\\.$",
    "script": "updateHealthGauge(matches[2], matches[3])",
    "enabled": true,
    "multiline": false,
    "case_sensitive": false,
    "regex": true,
    "filter_speedwalk": false,
    "line_delta": 0
  }
}
```

#### Enable/Disable Trigger
Controls trigger activation state.

```json
{
  "type": "set_trigger_state",
  "id": "health_trigger",
  "data": {
    "enabled": false
  }
}
```

#### Remove Trigger
Removes a trigger from the client.

```json
{
  "type": "remove_trigger",
  "id": "health_trigger"
}
```

### Alias Synchronization

#### Sync Alias
Synchronizes an alias command and expansion.

```json
{
  "type": "sync_alias",
  "id": "attack_alias",
  "data": {
    "name": "Quick Attack",
    "pattern": "^aa$",
    "script": "send('attack ' .. target)",
    "enabled": true,
    "regex": false,
    "case_sensitive": false
  }
}
```

#### Set Alias State

```json
{
  "type": "set_alias_state",
  "id": "attack_alias",
  "data": {
    "enabled": true
  }
}
```

## GMCP Messages

### GMCP Core Module

#### Hello Message
Initial handshake with GMCP capabilities.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Core",
    "submodule": "Hello",
    "payload": {
      "client": "Evennia-Mudlet",
      "version": "1.0.0"
    }
  }
}
```

#### Goodbye Message
Clean disconnection notification.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Core",
    "submodule": "Goodbye",
    "payload": {
      "reason": "client_disconnect"
    }
  }
}
```

#### Supports Message
Declares supported GMCP modules.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Core",
    "submodule": "Supports.Set",
    "payload": [
      "Char 1",
      "Char.Skills 1",
      "Char.Items 1",
      "Room 1",
      "Comm 1"
    ]
  }
}
```

### Character Module

#### Character Status
Real-time character status updates.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Char",
    "submodule": "Status",
    "payload": {
      "name": "Hero",
      "level": 15,
      "race": "Human",
      "class": "Warrior",
      "health": {"current": 850, "max": 1000},
      "mana": {"current": 200, "max": 300},
      "experience": {"current": 125000, "next": 150000}
    }
  }
}
```

#### Character Skills
Character skill information.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Char",
    "submodule": "Skills",
    "payload": {
      "skills": [
        {"name": "Swordsmanship", "level": 85, "max": 100},
        {"name": "Shield Block", "level": 70, "max": 100}
      ]
    }
  }
}
```

### Room Module

#### Room Information
Current room details and contents.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Room",
    "submodule": "Info",
    "payload": {
      "num": 1234,
      "name": "The Town Square",
      "zone": "Starting City",
      "terrain": "urban",
      "details": "A bustling town square filled with merchants and townsfolk.",
      "exits": {
        "north": {"name": "Main Street", "num": 1235},
        "south": {"name": "Market Road", "num": 1233},
        "east": {"name": "Temple District", "num": 1236}
      },
      "coords": {"x": 10, "y": 20, "z": 0}
    }
  }
}
```

#### Room Players
List of other players in the room.

```json
{
  "type": "gmcp",
  "data": {
    "module": "Room",
    "submodule": "Players",
    "payload": [
      {"name": "Alice", "fullname": "Alice the Enchantress"},
      {"name": "Bob", "fullname": "Bob the Barbarian"}
    ]
  }
}
```

## Real-time Data Updates

### Batch Updates
Efficiently updates multiple GUI elements in a single message.

```json
{
  "type": "batch_update",
  "data": {
    "updates": [
      {
        "id": "health_gauge",
        "type": "gauge",
        "data": {"current_value": 75}
      },
      {
        "id": "mana_gauge",
        "type": "gauge",
        "data": {"current_value": 90}
      },
      {
        "id": "status_label",
        "type": "label",
        "data": {"text": "Status: Healthy"}
      }
    ]
  }
}
```

### Delta Updates
Only sends changes since last update.

```json
{
  "type": "delta_update",
  "data": {
    "timestamp": 1234567890.123,
    "changes": [
      {"id": "health_gauge", "property": "current_value", "value": 70},
      {"id": "mana_gauge", "property": "current_value", "value": 85}
    ]
  }
}
```

## Script Package Management

### Sync Script Package
Synchronizes script packages between server and client.

```json
{
  "type": "sync_script_package",
  "id": "combat_helpers_v1.2",
  "data": {
    "name": "Combat Helpers",
    "version": "1.2.0",
    "description": "Helper scripts for combat management",
    "author": "Mudlet Community",
    "scripts": {
      "triggers.lua": "-- Trigger script content...",
      "aliases.lua": "-- Alias script content...",
      "gui.lua": "-- GUI setup script..."
    },
    "dependencies": [
      {"name": "utils", "version": ">=1.0.0"},
      {"name": "ui_helpers", "version": ">=2.1.0"}
    ],
    "config": {
      "auto_enable": true,
      "hot_reload": true
    }
  }
}
```

### Update Script Package
Updates an existing script package.

```json
{
  "type": "update_script_package",
  "id": "combat_helpers_v1.2",
  "data": {
    "scripts": {
      "triggers.lua": "-- Updated trigger content..."
    },
    "version": "1.2.1"
  }
}
```

### Remove Script Package
Removes a script package from the client.

```json
{
  "type": "remove_script_package",
  "id": "combat_helpers"
}
```

## Error Handling

### Error Messages
Standard error response format.

```json
{
  "type": "error",
  "id": "original_message_id",
  "data": {
    "code": "INVALID_MESSAGE_TYPE",
    "message": "Unknown message type: 'invalid_type'",
    "details": {
      "received_type": "invalid_type",
      "supported_types": ["create_gauge", "update_gauge", "sync_trigger"]
    }
  }
}
```

### Acknowledgment Messages
Confirmation of successful message processing.

```json
{
  "type": "ack",
  "id": "original_message_id",
  "data": {
    "status": "success",
    "processed_at": 1234567890.123
  }
}
```

## Backwards Compatibility

### Standard Evennia Messages
All standard Evennia WebSocket messages are supported unchanged:

```json
{
  "type": "text",
  "text": "Welcome to Evennia!",
  "options": {}
}
```

### Version Negotiation
Clients can negotiate protocol version during connection:

```json
{
  "type": "handshake",
  "data": {
    "protocol_version": "mudlet-1.0",
    "supported_features": ["gmcp", "gui_elements", "script_sync"],
    "client_info": {
      "name": "Mudlet",
      "version": "4.15.1"
    }
  }
}
```

## Security Considerations

- All messages should be validated against schemas before processing
- Sensitive operations require proper authentication and authorization
- Script content should be sanitized to prevent code injection
- Rate limiting should be implemented for high-frequency messages
- Binary data (if any) should be properly encoded and size-limited

## Future Extensions

This protocol is designed to be extensible. New message types can be added by:
1. Defining the message format in this specification
2. Adding corresponding Pydantic models to the schema
3. Implementing handlers in the WebSocket server
4. Updating client implementations

Potential future extensions include:
- Advanced GUI elements (tabs, menus, tooltips)
- Audio/visual feedback messages
- Multi-user collaboration features
- Plugin/extension management