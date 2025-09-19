"""
Pytest configuration and fixtures for Evennia-Mudlet enhanced test suite.

This conftest.py provides shared fixtures for testing the Mudlet integration,
LUA engine, and LLM integration components.
"""

import pytest
from evennia.utils.test_resources import BaseEvenniaTest


@pytest.fixture
def base_test():
    """
    Base test fixture providing common Evennia test setup.

    Returns:
        BaseEvenniaTest: Evennia test instance with account, character, room, etc.
    """
    return BaseEvenniaTest()


@pytest.fixture
def lua_runtime():
    """
    Fixture providing a LUA runtime instance for testing.

    Returns:
        LuaRuntime: Configured LUA runtime instance
    """
    try:
        from lupa import LuaRuntime
        return LuaRuntime()
    except ImportError:
        pytest.skip("LUA runtime (lupa) not available")


@pytest.fixture
def mock_llm_provider():
    """
    Mock LLM provider for testing without API calls.

    Returns:
        MockLLMProvider: Mock provider with predefined responses
    """
    class MockLLMProvider:
        def __init__(self):
            self.responses = {
                "Hello": "Greetings, adventurer!",
                "What is your name?": "I am an AI assistant.",
                "Tell me about Evennia": "Evennia is a Python MUD engine."
            }

        async def generate(self, prompt: str, **kwargs) -> str:
            return self.responses.get(prompt, "I don't understand that request.")

    return MockLLMProvider()


@pytest.fixture
def mudlet_websocket_message():
    """
    Sample Mudlet WebSocket message for testing.

    Returns:
        dict: Valid Mudlet message format
    """
    return {
        "type": "create_gauge",
        "id": "health_bar",
        "properties": {
            "x": 10, "y": 10, "width": 200, "height": 20,
            "min_value": 0, "max_value": 100, "current_value": 75,
            "color": "#ff0000"
        }
    }


@pytest.fixture
def lua_script_sample():
    """
    Sample LUA script for testing.

    Returns:
        str: Valid LUA script content
    """
    return """
function greet_player(name)
    return "Hello, " .. name .. "! Welcome to the game."
end

function calculate_damage(base_damage, armor)
    return math.max(1, base_damage - armor)
end
"""


@pytest.fixture(scope="session")
def evennia_settings():
    """
    Evennia settings fixture for integration tests.

    Returns:
        dict: Test-specific settings
    """
    return {
        "LUA_SANDBOX_ENABLED": True,
        "LLM_CACHE_ENABLED": True,
        "MUDLET_PROTOCOL_VERSION": "1.0",
        "LLM_PROVIDERS": ["mock", "openai", "anthropic"]
    }


# Mark tests with custom markers
def pytest_configure(config):
    """Configure custom pytest markers."""
    config.addinivalue_line("markers", "lua: marks tests as lua engine tests")
    config.addinivalue_line("markers", "llm: marks tests as LLM integration tests")
    config.addinivalue_line("markers", "mudlet: marks tests as Mudlet compatibility tests")
    config.addinivalue_line("markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')")


# Skip tests that require external services if not available
def pytest_collection_modifyitems(config, items):
    """Modify test collection to skip tests requiring external services."""
    for item in items:
        if "llm" in item.keywords and not config.getoption("--run-llm"):
            item.add_marker(pytest.mark.skip(reason="LLM tests require --run-llm flag"))
        if "mudlet" in item.keywords and not config.getoption("--run-mudlet"):
            item.add_marker(pytest.mark.skip(reason="Mudlet tests require --run-mudlet flag"))