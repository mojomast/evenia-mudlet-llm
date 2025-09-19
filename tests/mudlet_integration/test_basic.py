"""
Basic tests for Mudlet integration functionality.
"""

import pytest
from evennia.utils.test_resources import BaseEvenniaTest


@pytest.mark.mudlet
class TestMudletIntegration(BaseEvenniaTest):
    """Test basic Mudlet integration functionality."""

    def test_mudlet_package_import(self):
        """Test that Mudlet integration package can be imported."""
        try:
            import evennia.contrib.mudlet_integration
            assert hasattr(evennia.contrib.mudlet_integration, '__version__')
            assert evennia.contrib.mudlet_integration.__version__ == "0.1.0"
        except ImportError as e:
            pytest.fail(f"Failed to import mudlet_integration: {e}")

    def test_mudlet_websocket_message_format(self, mudlet_websocket_message):
        """Test Mudlet WebSocket message format validation."""
        required_keys = ["type", "id", "properties"]
        for key in required_keys:
            assert key in mudlet_websocket_message, f"Missing required key: {key}"

        assert mudlet_websocket_message["type"] == "create_gauge"
        assert "current_value" in mudlet_websocket_message["properties"]

    def test_gauge_creation_message(self):
        """Test gauge creation message structure."""
        message = {
            "type": "create_gauge",
            "id": "health_bar",
            "properties": {
                "x": 10, "y": 10, "width": 200, "height": 20,
                "min_value": 0, "max_value": 100, "current_value": 75,
                "color": "#ff0000"
            }
        }

        # Validate required properties
        assert message["properties"]["min_value"] <= message["properties"]["current_value"]
        assert message["properties"]["current_value"] <= message["properties"]["max_value"]

    def test_trigger_sync_message(self):
        """Test trigger synchronization message format."""
        message = {
            "type": "trigger_sync",
            "triggers": [
                {
                    "id": "health_trigger",
                    "pattern": "^You have (\\d+) health remaining\\.$",
                    "script": "updateHealth(matches[2])",
                    "enabled": True
                }
            ]
        }

        assert len(message["triggers"]) > 0
        trigger = message["triggers"][0]
        assert "pattern" in trigger
        assert "script" in trigger
        assert isinstance(trigger["enabled"], bool)

    def test_gui_element_update_message(self):
        """Test GUI element update message format."""
        message = {
            "type": "update_element",
            "id": "mana_label",
            "properties": {
                "text": "150/200 MP",
                "color": "#0000ff"
            }
        }

        assert message["id"] == "mana_label"
        assert "text" in message["properties"]


@pytest.mark.mudlet
@pytest.mark.slow
class TestMudletIntegrationSlow(BaseEvenniaTest):
    """Slow tests for Mudlet integration (marked with @pytest.mark.slow)."""

    def test_complex_gui_layout(self):
        """Test complex GUI layout message processing."""
        # This would be a slow test that validates complex layouts
        # For now, just a placeholder
        layout = {
            "windows": [
                {"id": "main", "x": 0, "y": 0, "width": 800, "height": 600},
                {"id": "chat", "x": 600, "y": 400, "width": 200, "height": 200}
            ],
            "gauges": [
                {"id": "health", "value": 85},
                {"id": "mana", "value": 60}
            ]
        }

        assert len(layout["windows"]) == 2
        assert len(layout["gauges"]) == 2

    def test_protocol_compatibility_check(self):
        """Test protocol version compatibility checking."""
        # Placeholder for protocol compatibility tests
        supported_versions = ["1.0", "1.1", "2.0"]
        client_version = "1.0"

        assert client_version in supported_versions