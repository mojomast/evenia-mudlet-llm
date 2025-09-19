"""
Mudlet Integration Protocol Schema

Pydantic models for validating Mudlet-compatible WebSocket messages.
All message types follow the specification in docs/source/mudlet_integration/protocol_spec.md
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any, List, Union
from enum import Enum


class MessageType(str, Enum):
    """Enumeration of supported message types"""
    # GUI Elements
    CREATE_WINDOW = "create_window"
    UPDATE_WINDOW = "update_window"
    DESTROY_WINDOW = "destroy_window"
    CREATE_GAUGE = "create_gauge"
    UPDATE_GAUGE = "update_gauge"
    CREATE_BUTTON = "create_button"
    CREATE_LABEL = "create_label"
    UPDATE_LABEL = "update_label"

    # Triggers and Aliases
    SYNC_TRIGGER = "sync_trigger"
    SET_TRIGGER_STATE = "set_trigger_state"
    REMOVE_TRIGGER = "remove_trigger"
    SYNC_ALIAS = "sync_alias"
    SET_ALIAS_STATE = "set_alias_state"

    # GMCP
    GMCP = "gmcp"

    # Real-time Updates
    BATCH_UPDATE = "batch_update"
    DELTA_UPDATE = "delta_update"

    # Script Management
    SYNC_SCRIPT_PACKAGE = "sync_script_package"
    UPDATE_SCRIPT_PACKAGE = "update_script_package"
    REMOVE_SCRIPT_PACKAGE = "remove_script_package"

    # Protocol
    HANDSHAKE = "handshake"
    ACK = "ack"
    ERROR = "error"


class BaseMudletMessage(BaseModel):
    """Base class for all Mudlet protocol messages"""
    type: MessageType
    id: Optional[str] = None
    timestamp: Optional[float] = None


# GUI Element Data Models

class WindowData(BaseModel):
    """Data model for window properties"""
    title: Optional[str] = None
    x: Optional[int] = None
    y: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    resizable: Optional[bool] = True
    dockable: Optional[bool] = True
    background_color: Optional[str] = "#1e1e1e"
    border_style: Optional[str] = "solid"
    border_color: Optional[str] = "#444444"
    opacity: Optional[float] = Field(1.0, ge=0.0, le=1.0)


class GaugeData(BaseModel):
    """Data model for gauge properties"""
    parent: Optional[str] = None
    x: int
    y: int
    width: int
    height: int
    orientation: Optional[str] = "horizontal"
    min_value: float = 0
    max_value: float = 100
    current_value: float
    fill_color: Optional[str] = "#ff0000"
    background_color: Optional[str] = "#333333"
    border_color: Optional[str] = "#666666"
    text_overlay: Optional[str] = None
    font_size: Optional[int] = 12
    font_color: Optional[str] = "#ffffff"


class ButtonData(BaseModel):
    """Data model for button properties"""
    parent: Optional[str] = None
    text: str
    x: int
    y: int
    width: int
    height: int
    background_color: Optional[str] = "#4a90e2"
    text_color: Optional[str] = "#ffffff"
    border_color: Optional[str] = "#357abd"
    callback: str
    hotkey: Optional[str] = None
    tooltip: Optional[str] = None
    enabled: Optional[bool] = True


class LabelData(BaseModel):
    """Data model for label properties"""
    parent: Optional[str] = None
    text: str
    x: int
    y: int
    width: int
    height: int
    font_size: Optional[int] = 14
    font_color: Optional[str] = "#ffffff"
    background_color: Optional[str] = "transparent"
    alignment: Optional[str] = "left"
    word_wrap: Optional[bool] = False


# Trigger and Alias Data Models

class TriggerData(BaseModel):
    """Data model for trigger properties"""
    name: str
    pattern: str
    script: str
    enabled: Optional[bool] = True
    multiline: Optional[bool] = False
    case_sensitive: Optional[bool] = False
    regex: Optional[bool] = True
    filter_speedwalk: Optional[bool] = False
    line_delta: Optional[int] = 0


class AliasData(BaseModel):
    """Data model for alias properties"""
    name: str
    pattern: str
    script: str
    enabled: Optional[bool] = True
    regex: Optional[bool] = False
    case_sensitive: Optional[bool] = False


# GMCP Data Models

class GMCPData(BaseModel):
    """Data model for GMCP messages"""
    module: str
    submodule: str
    payload: Dict[str, Any]


class GMCPHelloPayload(BaseModel):
    """Payload for Core.Hello"""
    client: str
    version: str


class GMCPGoodbyePayload(BaseModel):
    """Payload for Core.Goodbye"""
    reason: Optional[str] = None


class GMCPSupportsPayload(BaseModel):
    """Payload for Core.Supports.Set"""
    supports: List[str]


class HealthData(BaseModel):
    """Health data structure"""
    current: int
    max: int


class CharStatusPayload(BaseModel):
    """Payload for Char.Status"""
    name: str
    level: Optional[int] = None
    race: Optional[str] = None
    class_: Optional[str] = Field(None, alias="class")
    health: Optional[HealthData] = None
    mana: Optional[HealthData] = None
    experience: Optional[Dict[str, int]] = None


class SkillData(BaseModel):
    """Individual skill data"""
    name: str
    level: int
    max: int = 100


class CharSkillsPayload(BaseModel):
    """Payload for Char.Skills"""
    skills: List[SkillData]


class ExitData(BaseModel):
    """Exit information"""
    name: str
    num: int


class RoomInfoPayload(BaseModel):
    """Payload for Room.Info"""
    num: int
    name: str
    zone: str
    terrain: Optional[str] = None
    details: Optional[str] = None
    exits: Optional[Dict[str, ExitData]] = None
    coords: Optional[Dict[str, int]] = None


class PlayerData(BaseModel):
    """Player information"""
    name: str
    fullname: Optional[str] = None


class RoomPlayersPayload(BaseModel):
    """Payload for Room.Players"""
    players: List[PlayerData]


# Real-time Update Models

class BatchUpdateItem(BaseModel):
    """Individual item in batch update"""
    id: str
    type: str
    data: Dict[str, Any]


class BatchUpdateData(BaseModel):
    """Data for batch updates"""
    updates: List[BatchUpdateItem]


class DeltaUpdateItem(BaseModel):
    """Individual change in delta update"""
    id: str
    property: str
    value: Any


class DeltaUpdateData(BaseModel):
    """Data for delta updates"""
    timestamp: float
    changes: List[DeltaUpdateItem]


# Script Package Models

class ScriptDependency(BaseModel):
    """Script package dependency"""
    name: str
    version: str


class ScriptPackageData(BaseModel):
    """Data for script package synchronization"""
    name: str
    version: str
    description: Optional[str] = None
    author: Optional[str] = None
    scripts: Dict[str, str]
    dependencies: Optional[List[ScriptDependency]] = None
    config: Optional[Dict[str, Any]] = None


class UpdateScriptData(BaseModel):
    """Data for script package updates"""
    scripts: Dict[str, str]
    version: str


# Protocol Models

class HandshakeData(BaseModel):
    """Data for protocol handshake"""
    protocol_version: str
    supported_features: List[str]
    client_info: Dict[str, Any]


class AckData(BaseModel):
    """Data for acknowledgment messages"""
    status: str
    processed_at: float


class ErrorData(BaseModel):
    """Data for error messages"""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


# Specific Message Classes

class CreateWindowMessage(BaseMudletMessage):
    """Message for creating windows"""
    type: MessageType = MessageType.CREATE_WINDOW
    data: WindowData


class UpdateWindowMessage(BaseMudletMessage):
    """Message for updating windows"""
    type: MessageType = MessageType.UPDATE_WINDOW
    data: Dict[str, Any]  # Partial window data


class DestroyWindowMessage(BaseMudletMessage):
    """Message for destroying windows"""
    type: MessageType = MessageType.DESTROY_WINDOW


class CreateGaugeMessage(BaseMudletMessage):
    """Message for creating gauges"""
    type: MessageType = MessageType.CREATE_GAUGE
    data: GaugeData


class UpdateGaugeMessage(BaseMudletMessage):
    """Message for updating gauges"""
    type: MessageType = MessageType.UPDATE_GAUGE
    data: Dict[str, Any]  # Partial gauge data


class CreateButtonMessage(BaseMudletMessage):
    """Message for creating buttons"""
    type: MessageType = MessageType.CREATE_BUTTON
    data: ButtonData


class CreateLabelMessage(BaseMudletMessage):
    """Message for creating labels"""
    type: MessageType = MessageType.CREATE_LABEL
    data: LabelData


class UpdateLabelMessage(BaseMudletMessage):
    """Message for updating labels"""
    type: MessageType = MessageType.UPDATE_LABEL
    data: Dict[str, Any]  # Partial label data


class SyncTriggerMessage(BaseMudletMessage):
    """Message for synchronizing triggers"""
    type: MessageType = MessageType.SYNC_TRIGGER
    data: TriggerData


class SetTriggerStateMessage(BaseMudletMessage):
    """Message for setting trigger state"""
    type: MessageType = MessageType.SET_TRIGGER_STATE
    data: Dict[str, bool]


class RemoveTriggerMessage(BaseMudletMessage):
    """Message for removing triggers"""
    type: MessageType = MessageType.REMOVE_TRIGGER


class SyncAliasMessage(BaseMudletMessage):
    """Message for synchronizing aliases"""
    type: MessageType = MessageType.SYNC_ALIAS
    data: AliasData


class SetAliasStateMessage(BaseMudletMessage):
    """Message for setting alias state"""
    type: MessageType = MessageType.SET_ALIAS_STATE
    data: Dict[str, bool]


class GMCPMessage(BaseMudletMessage):
    """Message for GMCP protocol"""
    type: MessageType = MessageType.GMCP
    data: GMCPData


class BatchUpdateMessage(BaseMudletMessage):
    """Message for batch updates"""
    type: MessageType = MessageType.BATCH_UPDATE
    data: BatchUpdateData


class DeltaUpdateMessage(BaseMudletMessage):
    """Message for delta updates"""
    type: MessageType = MessageType.DELTA_UPDATE
    data: DeltaUpdateData


class SyncScriptPackageMessage(BaseMudletMessage):
    """Message for synchronizing script packages"""
    type: MessageType = MessageType.SYNC_SCRIPT_PACKAGE
    data: ScriptPackageData


class UpdateScriptPackageMessage(BaseMudletMessage):
    """Message for updating script packages"""
    type: MessageType = MessageType.UPDATE_SCRIPT_PACKAGE
    data: UpdateScriptData


class RemoveScriptPackageMessage(BaseMudletMessage):
    """Message for removing script packages"""
    type: MessageType = MessageType.REMOVE_SCRIPT_PACKAGE


class HandshakeMessage(BaseMudletMessage):
    """Message for protocol handshake"""
    type: MessageType = MessageType.HANDSHAKE
    data: HandshakeData


class AckMessage(BaseMudletMessage):
    """Message for acknowledgments"""
    type: MessageType = MessageType.ACK
    data: AckData


class ErrorMessage(BaseMudletMessage):
    """Message for errors"""
    type: MessageType = MessageType.ERROR
    data: ErrorData


# Union type for all message types
MudletMessage = Union[
    CreateWindowMessage,
    UpdateWindowMessage,
    DestroyWindowMessage,
    CreateGaugeMessage,
    UpdateGaugeMessage,
    CreateButtonMessage,
    CreateLabelMessage,
    UpdateLabelMessage,
    SyncTriggerMessage,
    SetTriggerStateMessage,
    RemoveTriggerMessage,
    SyncAliasMessage,
    SetAliasStateMessage,
    GMCPMessage,
    BatchUpdateMessage,
    DeltaUpdateMessage,
    SyncScriptPackageMessage,
    UpdateScriptPackageMessage,
    RemoveScriptPackageMessage,
    HandshakeMessage,
    AckMessage,
    ErrorMessage,
]


def validate_mudlet_message(message_data: Dict[str, Any]) -> MudletMessage:
    """
    Validate and parse a Mudlet message from raw data

    Args:
        message_data: Raw message dictionary

    Returns:
        Parsed and validated MudletMessage instance

    Raises:
        ValueError: If message type is unknown or validation fails
    """
    try:
        message_type = message_data.get("type")
        if not message_type:
            raise ValueError("Message missing 'type' field")

        # Map message type to model class
        type_to_model = {
            MessageType.CREATE_WINDOW: CreateWindowMessage,
            MessageType.UPDATE_WINDOW: UpdateWindowMessage,
            MessageType.DESTROY_WINDOW: DestroyWindowMessage,
            MessageType.CREATE_GAUGE: CreateGaugeMessage,
            MessageType.UPDATE_GAUGE: UpdateGaugeMessage,
            MessageType.CREATE_BUTTON: CreateButtonMessage,
            MessageType.CREATE_LABEL: CreateLabelMessage,
            MessageType.UPDATE_LABEL: UpdateLabelMessage,
            MessageType.SYNC_TRIGGER: SyncTriggerMessage,
            MessageType.SET_TRIGGER_STATE: SetTriggerStateMessage,
            MessageType.REMOVE_TRIGGER: RemoveTriggerMessage,
            MessageType.SYNC_ALIAS: SyncAliasMessage,
            MessageType.SET_ALIAS_STATE: SetAliasStateMessage,
            MessageType.GMCP: GMCPMessage,
            MessageType.BATCH_UPDATE: BatchUpdateMessage,
            MessageType.DELTA_UPDATE: DeltaUpdateMessage,
            MessageType.SYNC_SCRIPT_PACKAGE: SyncScriptPackageMessage,
            MessageType.UPDATE_SCRIPT_PACKAGE: UpdateScriptPackageMessage,
            MessageType.REMOVE_SCRIPT_PACKAGE: RemoveScriptPackageMessage,
            MessageType.HANDSHAKE: HandshakeMessage,
            MessageType.ACK: AckMessage,
            MessageType.ERROR: ErrorMessage,
        }

        model_class = type_to_model.get(message_type)
        if not model_class:
            raise ValueError(f"Unknown message type: {message_type}")

        return model_class(**message_data)

    except Exception as e:
        raise ValueError(f"Message validation failed: {str(e)}")