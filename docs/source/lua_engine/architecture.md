# LUA Script Engine Architecture

## Overview

The LUA Script Engine provides a modular, secure, and efficient environment for executing LUA scripts within Evennia. It enables Mudlet-compatible scripting while maintaining tight integration with Evennia's Python codebase and database systems.

## Core Architecture Principles

### Modularity
- Scripts are organized into reusable modules with clear dependencies
- Separation of concerns between UI, game logic, and data management
- Plugin-like architecture allowing easy extension and customization

### Security
- Sandboxed execution environment preventing system-level access
- Resource limits and execution timeouts
- Input validation and sanitization for all external data

### Performance
- Efficient LUA runtime management with connection pooling
- Caching of compiled scripts and modules
- Asynchronous execution for non-blocking operations

### Compatibility
- Full Mudlet API compatibility for existing scripts
- Extensible bridge to Evennia's Python APIs
- Cross-platform support with consistent behavior

## Directory Structure

### Game-Specific Structure
Each Evennia game can have its own LUA script organization:

```
mygame/
├── lua/
│   ├── modules/              # Reusable modules
│   │   ├── ui/              # UI helper functions
│   │   │   ├── gauges.lua   # Health/mana gauge management
│   │   │   ├── buttons.lua  # Button creation utilities
│   │   │   └── windows.lua  # Window management helpers
│   │   ├── combat/          # Combat system modules
│   │   │   ├── damage.lua   # Damage calculation functions
│   │   │   ├── initiative.lua # Turn management
│   │   │   └── effects.lua  # Status effect handlers
│   │   ├── utils/           # General utilities
│   │   │   ├── math.lua     # Mathematical helper functions
│   │   │   ├── string.lua   # String manipulation utilities
│   │   │   └── table.lua    # Table operation helpers
│   │   └── api/             # Evennia API wrappers
│   │       ├── player.lua   # Player manipulation functions
│   │       ├── room.lua     # Room navigation utilities
│   │       └── object.lua   # Object interaction helpers
│   ├── shared/              # Shared across all scripts
│   │   ├── constants.lua    # Game constants and enums
│   │   ├── globals.lua      # Global variables and settings
│   │   └── events.lua       # Event handling framework
│   ├── user/                # User-created scripts
│   │   ├── triggers/        # Trigger scripts
│   │   │   ├── health_triggers.lua
│   │   │   ├── combat_triggers.lua
│   │   │   └── movement_triggers.lua
│   │   ├── aliases/         # Alias scripts
│   │   │   ├── navigation_aliases.lua
│   │   │   ├── combat_aliases.lua
│   │   │   └── utility_aliases.lua
│   │   └── timers/          # Timer scripts
│   │       ├── auto_heal.lua
│   │       ├── buff_timers.lua
│   │       └── reminder_timers.lua
│   └── mudlet/              # Mudlet compatibility layer
│       ├── mudlet_api.lua   # Core Mudlet API implementation
│       ├── compatibility.lua # Legacy script support
│       └── extensions.lua   # Evennia-specific extensions
```

### Global Structure
System-wide shared modules and utilities:

```
evennia/contrib/lua_engine/
├── templates/               # Default directory templates
│   ├── module_template.lua
│   ├── trigger_template.lua
│   └── alias_template.lua
├── standard_library/        # Extended LUA standard library
│   ├── json.lua            # JSON encoding/decoding
│   ├── http.lua            # HTTP request utilities
│   └── crypto.lua          # Cryptographic functions
└── examples/               # Example implementations
    ├── simple_trigger.lua
    ├── complex_alias.lua
    └── module_example.lua
```

## LUA-Python Bridge Architecture

### Runtime Management
The bridge manages multiple LUA runtimes with the following characteristics:

#### Runtime Isolation
- Each player session gets its own LUA runtime
- Shared modules cached across sessions for efficiency
- Automatic cleanup of idle runtimes
- Memory usage monitoring and limits

#### Execution Model
```python
class LuaRuntimeManager:
    """Manages LUA runtime instances"""

    def __init__(self):
        self.runtimes = {}  # session_id -> LuaRuntime
        self.shared_modules = {}  # module_name -> compiled_module

    def get_runtime(self, session_id: str) -> LuaRuntime:
        """Get or create isolated runtime for session"""
        if session_id not in self.runtimes:
            self.runtimes[session_id] = self._create_runtime()
        return self.runtimes[session_id]

    def execute_script(self, session_id: str, script: str, context: dict = None) -> Any:
        """Execute script in session's runtime"""
        runtime = self.get_runtime(session_id)
        if context:
            self._inject_context(runtime, context)
        return runtime.execute(script)
```

### Security Sandbox Implementation

#### Disabled Functions
The sandbox prevents access to dangerous LUA functions:
```lua
-- These functions are disabled in the sandbox
local dangerous_functions = {
    "os.execute", "os.remove", "os.rename",
    "io.open", "io.popen", "io.tmpfile",
    "debug.getfenv", "debug.getregistry",
    "package.loadlib", "require"
}
```

#### Custom require() Function
A secure module loading system:
```lua
function require(module_name)
    -- Validate module path
    if not is_valid_path(module_name) then
        error("Invalid module path: " .. module_name)
    end

    -- Check against whitelist
    if not is_whitelisted_module(module_name) then
        error("Module not allowed: " .. module_name)
    end

    -- Load and cache module
    if not loaded_modules[module_name] then
        loaded_modules[module_name] = load_module(module_name)
    end

    return loaded_modules[module_name]
end
```

#### Resource Limits
- Execution time limits (e.g., 5 seconds per script)
- Memory usage caps per runtime
- Maximum script size restrictions
- Rate limiting for frequent script execution

### Module System Architecture

#### Module Metadata
Each module includes metadata for dependency management:
```lua
-- Module: combat.damage_calculator
-- Version: 1.2.0
-- Author: Game Developer
-- Dependencies: utils.math >= 1.0.0, api.player >= 2.0.0
-- Description: Calculates damage for combat system
-- License: MIT

local M = {}

-- Module implementation
function M.calculate_damage(attacker, defender, weapon)
    -- Implementation here
end

return M
```

#### Dependency Resolution
Topological sort-based dependency resolution:
```python
class ModuleResolver:
    def resolve_dependencies(self, module_name: str) -> List[str]:
        """Resolve module dependencies in load order"""
        dependencies = self.get_dependencies(module_name)
        return self.topological_sort(dependencies)

    def topological_sort(self, dependencies: Dict[str, List[str]]) -> List[str]:
        """Sort modules by dependency order"""
        # Implementation using Kahn's algorithm
        pass
```

### Hot-Reload Mechanism

#### File System Monitoring
Automatic reloading of modified scripts:
```python
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class LuaFileHandler(FileSystemEventHandler):
    def on_modified(self, event):
        if event.src_path.endswith('.lua'):
            self.reload_module(event.src_path)

    def reload_module(self, file_path: str):
        """Reload module and notify dependent runtimes"""
        module_name = self.path_to_module(file_path)

        # Recompile module
        compiled_module = self.compile_lua_file(file_path)

        # Update cache
        self.shared_modules[module_name] = compiled_module

        # Notify active runtimes
        self.notify_runtimes(module_name, compiled_module)
```

#### Selective Reloading
Only reload affected modules and their dependencies:
- Track module dependencies during loading
- Build dependency graph for efficient reloading
- Notify clients of reload events for UI updates

### LUA State Persistence

#### State Storage Strategy
Persistent state management between sessions:
```python
class LuaStateManager:
    def save_state(self, session_id: str, runtime: LuaRuntime):
        """Serialize and save LUA state"""
        state = {
            'globals': self.extract_globals(runtime),
            'modules': self.get_loaded_modules(runtime),
            'timers': self.get_active_timers(runtime),
            'timestamp': time.time()
        }
        self.storage.save(session_id, state)

    def restore_state(self, session_id: str, runtime: LuaRuntime):
        """Restore LUA state to runtime"""
        state = self.storage.load(session_id)
        if state:
            self.inject_globals(runtime, state['globals'])
            self.load_modules(runtime, state['modules'])
            self.restore_timers(runtime, state['timers'])
```

#### State Versioning
Handle script updates with state migration:
- Version metadata for state compatibility
- Automatic migration scripts for state updates
- Fallback to default state for incompatible versions

### Event System Integration

#### LUA Event Handlers
Bidirectional event communication:
```lua
-- Register LUA event handler
evennia.on('player_entered_room', function(player, room)
    echo("Player " .. player.name .. " entered " .. room.name)
end)

-- Trigger Python event from LUA
evennia.trigger_event('custom_event', {data = 'value'})
```

#### Event Routing
Centralized event management:
```python
class EventRouter:
    def __init__(self):
        self.lua_handlers = {}  # event_name -> [lua_functions]
        self.python_handlers = {}  # event_name -> [python_functions]

    def register_lua_handler(self, event_name: str, lua_function):
        """Register LUA function for event"""
        if event_name not in self.lua_handlers:
            self.lua_handlers[event_name] = []
        self.lua_handlers[event_name].append(lua_function)

    def trigger_event(self, event_name: str, data: dict = None):
        """Trigger event to all registered handlers"""
        self._trigger_lua_handlers(event_name, data)
        self._trigger_python_handlers(event_name, data)
```

### Performance Optimization

#### Runtime Pooling
Efficient runtime management:
- Pre-allocated runtime pool for quick allocation
- Least-recently-used eviction policy
- Connection pooling for database access from LUA

#### Compilation Caching
Script compilation optimization:
- Bytecode caching for frequently used scripts
- Incremental compilation for modified modules
- Memory-mapped file access for large scripts

#### Garbage Collection Tuning
Automatic memory management:
- Generational garbage collection configuration
- Memory pressure monitoring and adjustment
- Emergency cleanup for memory exhaustion

## Development Workflow

### Development Mode Features
Enhanced tools for script development:
- Syntax checking and error highlighting
- Interactive debugger integration
- Performance profiling tools
- Hot-reload with dependency tracking

### Testing Framework
Comprehensive testing support:
```python
class LuaTestRunner:
    def run_script_tests(self, test_files: List[str]):
        """Run LUA script unit tests"""
        for test_file in test_files:
            runtime = self.create_test_runtime()
            results = runtime.execute_file(test_file)
            self.report_results(results)
```

### Documentation Generation
Automatic documentation from script comments:
- Extract function signatures and descriptions
- Generate API reference documentation
- Create dependency diagrams and module relationships

## Migration and Compatibility

### From Standard Evennia
Gradual migration path:
1. Enable LUA engine in settings
2. Create basic directory structure
3. Migrate simple scripts first
4. Gradually increase complexity
5. Full migration with testing

### Mudlet Script Compatibility
Seamless import of existing scripts:
- Automatic syntax conversion where needed
- Compatibility shims for Mudlet-specific functions
- Gradual enhancement with Evennia features

## Future Extensions

### Planned Enhancements
- WebAssembly compilation for better performance
- Distributed script execution across multiple servers
- Advanced debugging with breakpoints and watchpoints
- Visual script editor integration
- Machine learning-based script optimization

This architecture provides a solid foundation for LUA scripting in Evennia while maintaining security, performance, and compatibility with existing Mudlet scripts.