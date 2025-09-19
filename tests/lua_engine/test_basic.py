"""
Basic tests for LUA scripting engine functionality.
"""

import pytest
from evennia.utils.test_resources import BaseEvenniaTest


@pytest.mark.lua
class TestLuaEngine(BaseEvenniaTest):
    """Test basic LUA engine functionality."""

    def test_lua_package_import(self):
        """Test that LUA engine package can be imported."""
        try:
            import evennia.contrib.lua_engine
            assert hasattr(evennia.contrib.lua_engine, '__version__')
            assert evennia.contrib.lua_engine.__version__ == "0.1.0"
        except ImportError as e:
            pytest.fail(f"Failed to import lua_engine: {e}")

    def test_lua_runtime_creation(self, lua_runtime):
        """Test LUA runtime can be created and used."""
        # Test basic LUA functionality
        result = lua_runtime.eval("return 2 + 3")
        assert result == 5

        # Test string operations
        result = lua_runtime.eval('return "Hello " .. "World"')
        assert result == "Hello World"

    def test_lua_script_execution(self, lua_runtime, lua_script_sample):
        """Test LUA script execution."""
        # Execute the sample script
        lua_runtime.execute(lua_script_sample)

        # Test function calls
        greet_func = lua_runtime.eval("return greet_player")
        result = greet_func("TestPlayer")
        assert result == "Hello, TestPlayer! Welcome to the game."

        # Test damage calculation
        damage_func = lua_runtime.eval("return calculate_damage")
        result = damage_func(20, 5)  # 20 damage, 5 armor
        assert result == 15

        result = damage_func(10, 15)  # Less damage than armor
        assert result == 1  # Minimum damage

    def test_lua_sandbox_security(self, lua_runtime):
        """Test LUA sandbox security features."""
        # These should fail in a secure environment
        dangerous_scripts = [
            "os.execute('echo test')",
            "io.open('/etc/passwd', 'r')",
            "require('os')"
        ]

        for script in dangerous_scripts:
            with pytest.raises(Exception):
                lua_runtime.execute(script)

    def test_lua_table_operations(self, lua_runtime):
        """Test LUA table operations."""
        lua_runtime.execute("""
            player_stats = {
                health = 100,
                mana = 50,
                level = 5
            }
        """)

        # Access table values
        health = lua_runtime.eval("return player_stats.health")
        assert health == 100

        mana = lua_runtime.eval("return player_stats.mana")
        assert mana == 50

        # Modify table
        lua_runtime.execute("player_stats.health = 80")
        new_health = lua_runtime.eval("return player_stats.health")
        assert new_health == 80

    def test_lua_module_system(self, lua_runtime):
        """Test LUA module loading system."""
        # Create a simple module
        lua_runtime.execute("""
            module = {}
            module.add = function(a, b)
                return a + b
            end
            return module
        """)

        # Test module function
        add_func = lua_runtime.eval("return module.add")
        result = add_func(10, 20)
        assert result == 30


@pytest.mark.lua
@pytest.mark.slow
class TestLuaEngineSlow(BaseEvenniaTest):
    """Slow tests for LUA engine (marked with @pytest.mark.slow)."""

    def test_complex_script_execution(self, lua_runtime):
        """Test complex LUA script with multiple functions and data structures."""
        complex_script = """
            -- Complex combat system simulation
            combat = {
                players = {},
                monsters = {}
            }

            function create_player(name, health, weapon)
                return {
                    name = name,
                    health = health,
                    weapon = weapon,
                    alive = true
                }
            end

            function calculate_weapon_damage(weapon_type)
                local damages = {
                    sword = 15,
                    axe = 20,
                    bow = 12
                }
                return damages[weapon_type] or 10
            end

            function perform_attack(attacker, defender)
                if not attacker.alive or not defender.alive then
                    return 0
                end

                local damage = calculate_weapon_damage(attacker.weapon)
                defender.health = defender.health - damage

                if defender.health <= 0 then
                    defender.alive = false
                    defender.health = 0
                end

                return damage
            end

            -- Test the system
            player = create_player("Hero", 100, "sword")
            monster = create_player("Goblin", 50, "axe")

            return perform_attack(player, monster)
        """

        result = lua_runtime.execute(complex_script)
        assert result == 15  # Sword damage

        # Verify monster took damage
        monster_health = lua_runtime.eval("return monster.health")
        assert monster_health == 35  # 50 - 15

        monster_alive = lua_runtime.eval("return monster.alive")
        assert monster_alive == True

    def test_lua_memory_management(self, lua_runtime):
        """Test LUA memory usage and cleanup."""
        # Create many LUA objects
        lua_runtime.execute("""
            objects = {}
            for i = 1, 1000 do
                objects[i] = {
                    id = i,
                    data = string.rep("test", 100)
                }
            end
        """)

        # Verify objects were created
        count = lua_runtime.eval("return #objects")
        assert count == 1000

        # Test cleanup
        lua_runtime.execute("objects = nil")
        collectgarbage = lua_runtime.eval("return collectgarbage")
        collectgarbage()  # Force garbage collection

        # Verify cleanup
        result = lua_runtime.eval("return objects")
        assert result is None