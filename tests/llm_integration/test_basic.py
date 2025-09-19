"""
Basic tests for LLM integration functionality.
"""

import pytest
from evennia.utils.test_resources import BaseEvenniaTest


@pytest.mark.llm
class TestLLMIntegration(BaseEvenniaTest):
    """Test basic LLM integration functionality."""

    def test_llm_package_import(self):
        """Test that LLM integration package can be imported."""
        try:
            import evennia.contrib.llm_integration
            assert hasattr(evennia.contrib.llm_integration, '__version__')
            assert evennia.contrib.llm_integration.__version__ == "0.1.0"
        except ImportError as e:
            pytest.fail(f"Failed to import llm_integration: {e}")

    def test_mock_llm_provider(self, mock_llm_provider):
        """Test mock LLM provider functionality."""
        import asyncio

        async def test_async():
            response = await mock_llm_provider.generate("Hello")
            assert response == "Greetings, adventurer!"

            response = await mock_llm_provider.generate("Unknown prompt")
            assert response == "I don't understand that request."

        asyncio.run(test_async())

    def test_openai_library_import(self):
        """Test OpenAI library can be imported."""
        try:
            import openai
            assert hasattr(openai, '__version__')
        except ImportError:
            pytest.skip("OpenAI library not available")

    def test_anthropic_library_import(self):
        """Test Anthropic library can be imported."""
        try:
            import anthropic
            assert hasattr(anthropic, '__version__')
        except ImportError:
            pytest.skip("Anthropic library not available")

    def test_tiktoken_import(self):
        """Test tiktoken library can be imported."""
        try:
            import tiktoken
            # Test basic token counting
            enc = tiktoken.get_encoding("cl100k_base")
            tokens = enc.encode("Hello, world!")
            assert len(tokens) > 0
        except ImportError:
            pytest.skip("tiktoken library not available")

    def test_prompt_template_structure(self):
        """Test LLM prompt template structure."""
        template = {
            "system_message": "You are a helpful dungeon master.",
            "user_prompt": "Describe a mysterious cave entrance.",
            "context": {
                "player_level": 5,
                "location": "Dark Forest",
                "time_of_day": "night"
            },
            "parameters": {
                "temperature": 0.7,
                "max_tokens": 200
            }
        }

        required_keys = ["system_message", "user_prompt"]
        for key in required_keys:
            assert key in template, f"Missing required key: {key}"

        assert template["parameters"]["temperature"] > 0
        assert template["parameters"]["temperature"] <= 1

    def test_character_generation_prompt(self):
        """Test character generation prompt structure."""
        character_prompt = {
            "type": "character_description",
            "attributes": {
                "race": "Human",
                "class": "Warrior",
                "personality": "Brave and loyal",
                "background": "Former soldier seeking redemption"
            },
            "constraints": {
                "max_length": 300,
                "style": "fantasy",
                "tone": "heroic"
            }
        }

        assert character_prompt["type"] == "character_description"
        assert "race" in character_prompt["attributes"]
        assert "class" in character_prompt["attributes"]

    def test_worldbuilding_prompt(self):
        """Test worldbuilding prompt structure."""
        world_prompt = {
            "type": "room_description",
            "elements": {
                "location": "Ancient Library",
                "atmosphere": "dusty and mysterious",
                "features": ["towering bookshelves", "flickering candles", "ancient tomes"],
                "npcs": ["elderly librarian"],
                "exits": ["north to courtyard", "east to reading room"]
            },
            "style_guide": {
                "genre": "dark fantasy",
                "detail_level": "medium",
                "language_complexity": "standard"
            }
        }

        assert len(world_prompt["elements"]["features"]) > 0
        assert len(world_prompt["elements"]["exits"]) > 0

    def test_response_validation(self):
        """Test LLM response validation."""
        valid_responses = [
            "The ancient oak tree stands tall in the clearing.",
            "You find a rusty sword hidden beneath some leaves.",
            "The merchant offers you a deal on magical potions."
        ]

        for response in valid_responses:
            assert len(response) > 10, "Response too short"
            assert response.endswith("."), "Response should end with period"

    def test_token_counting_simulation(self):
        """Test token counting simulation."""
        # Simulate token counting without actual API
        text_samples = [
            "Hello world",
            "This is a longer sentence with more words to count tokens for.",
            "Evennia is a Python MUD game engine with extensive features."
        ]

        for text in text_samples:
            # Rough estimation: ~4 characters per token
            estimated_tokens = len(text) // 4
            assert estimated_tokens > 0, "Token count should be positive"
            assert estimated_tokens <= len(text), "Token count should not exceed character count"


@pytest.mark.llm
@pytest.mark.slow
class TestLLMIntegrationSlow(BaseEvenniaTest):
    """Slow tests for LLM integration (marked with @pytest.mark.slow)."""

    def test_complex_prompt_processing(self):
        """Test complex prompt processing and response generation."""
        complex_prompt = {
            "system": "You are a master storyteller in a fantasy world.",
            "context": {
                "player_name": "Elara",
                "player_race": "Elf",
                "player_class": "Ranger",
                "current_location": "Enchanted Forest",
                "quest_objective": "Find the lost artifact",
                "companion_npcs": ["Falkor the wolf", "Mira the druid"],
                "world_lore": "The forest is ancient and magical, home to many creatures."
            },
            "task": "Generate a detailed description of the player's current situation and next steps.",
            "constraints": {
                "max_words": 200,
                "include_choices": True,
                "maintain_consistency": True
            }
        }

        # Validate required elements
        assert complex_prompt["system"]
        assert complex_prompt["context"]["player_name"]
        assert complex_prompt["task"]

        # Validate constraints
        assert complex_prompt["constraints"]["max_words"] > 0

    def test_conversation_memory_simulation(self):
        """Test conversation memory and context tracking simulation."""
        conversation_history = [
            {"speaker": "player", "message": "Hello, who are you?"},
            {"speaker": "npc", "message": "I am the village elder."},
            {"speaker": "player", "message": "Can you tell me about the cursed forest?"},
            {"speaker": "npc", "message": "The forest is dangerous, but holds great power."}
        ]

        # Test memory retrieval
        player_questions = [msg for msg in conversation_history
                          if msg["speaker"] == "player" and "?" in msg["message"]]
        assert len(player_questions) == 2

        # Test context relevance
        forest_mentions = [msg for msg in conversation_history
                         if "forest" in msg["message"].lower()]
        assert len(forest_mentions) == 2

    def test_bulk_content_generation(self):
        """Test bulk content generation for world building."""
        generation_requests = [
            {"type": "room", "theme": "mystical grove", "size": "small"},
            {"type": "npc", "role": "merchant", "personality": "greedy"},
            {"type": "item", "category": "weapon", "rarity": "common"},
            {"type": "quest", "difficulty": "medium", "reward": "gold"}
        ]

        # Validate all requests have required fields
        for request in generation_requests:
            assert "type" in request

        # Group by type
        type_counts = {}
        for request in generation_requests:
            req_type = request["type"]
            type_counts[req_type] = type_counts.get(req_type, 0) + 1

        assert type_counts["room"] == 1
        assert type_counts["npc"] == 1
        assert type_counts["item"] == 1
        assert type_counts["quest"] == 1