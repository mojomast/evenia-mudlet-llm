"""
LUA Module Loader and Dependency Manager

Handles discovery, loading, and dependency resolution for LUA modules.
"""

import os
import re
import hashlib
import logging
from typing import Dict, List, Set, Optional, Tuple, Any
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict, deque

logger = logging.getLogger(__name__)


@dataclass
class LuaModuleMetadata:
    """Metadata extracted from LUA module headers."""
    name: str
    version: str
    author: str
    dependencies: Dict[str, str]  # module_name -> version_constraint
    description: str
    file_path: str
    checksum: str


@dataclass
class LuaModule:
    """Represents a loaded LUA module."""
    metadata: LuaModuleMetadata
    content: str
    loaded: bool = False
    dependencies: Set[str] = None

    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = set()


class ModuleLoadError(Exception):
    """Exception raised when module loading fails."""
    pass


class CircularDependencyError(ModuleLoadError):
    """Exception raised when circular dependencies are detected."""
    pass


class ModuleDiscovery:
    """Handles discovery of LUA modules in the file system."""

    def __init__(self, base_paths: List[str]):
        self.base_paths = [Path(path) for path in base_paths]
        self._module_cache: Dict[str, LuaModuleMetadata] = {}
        self._discovery_cache: Dict[str, Dict[str, LuaModuleMetadata]] = {}

    def scan_directories(self, refresh: bool = False) -> Dict[str, LuaModuleMetadata]:
        """
        Recursively scan directories for .lua files and extract metadata.

        Args:
            refresh: If True, refresh the discovery cache

        Returns:
            Dictionary mapping module names to metadata
        """
        if not refresh and self._discovery_cache:
            return self._discovery_cache

        modules = {}

        for base_path in self.base_paths:
            if not base_path.exists():
                continue

            for lua_file in base_path.rglob("*.lua"):
                try:
                    metadata = self._extract_metadata(lua_file)
                    if metadata:
                        modules[metadata.name] = metadata
                except Exception as e:
                    logger.warning(f"Failed to parse module {lua_file}: {e}")

        self._discovery_cache = modules
        return modules

    def _extract_metadata(self, file_path: Path) -> Optional[LuaModuleMetadata]:
        """
        Extract metadata from LUA file header comments.

        Expected format:
        --[[
        Module: module.name
        Version: 1.0.0
        Author: developer_name
        Dependencies: utils.math >= 1.0.0, combat.core ^2.0.0
        Description: Module description
        ]]--
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Calculate checksum
            checksum = hashlib.md5(content.encode('utf-8')).hexdigest()

            # Extract header comment block
            header_match = re.search(r'--\[\[(.*?)\]\]', content, re.DOTALL)
            if not header_match:
                return None

            header_content = header_match.group(1)

            # Parse metadata fields
            metadata = {}
            for line in header_content.split('\n'):
                line = line.strip()
                if ':' in line:
                    key, value = line.split(':', 1)
                    metadata[key.strip().lower()] = value.strip()

            # Validate required fields
            if 'module' not in metadata:
                return None

            name = metadata['module']
            version = metadata.get('version', '1.0.0')
            author = metadata.get('author', 'unknown')
            description = metadata.get('description', '')

            # Parse dependencies
            dependencies = {}
            if 'dependencies' in metadata and metadata['dependencies']:
                dep_str = metadata['dependencies']
                for dep in dep_str.split(','):
                    dep = dep.strip()
                    if dep:
                        # Split by last space to separate name from constraint
                        parts = dep.rsplit(' ', 1)
                        if len(parts) == 2:
                            dep_name, constraint = parts
                            dependencies[dep_name.strip()] = constraint.strip()
                        else:
                            dependencies[dep.strip()] = '*'

            return LuaModuleMetadata(
                name=name,
                version=version,
                author=author,
                dependencies=dependencies,
                description=description,
                file_path=str(file_path),
                checksum=checksum
            )

        except Exception as e:
            logger.warning(f"Error parsing metadata from {file_path}: {e}")
            return None


class DependencyResolver:
    """Handles dependency resolution and topological sorting."""

    def __init__(self, module_discovery: ModuleDiscovery):
        self.discovery = module_discovery
        self._resolution_cache: Dict[str, List[str]] = {}

    def resolve_dependencies(self, module_name: str,
                           available_modules: Dict[str, LuaModuleMetadata],
                           refresh: bool = False) -> List[str]:
        """
        Resolve dependencies for a module using topological sort.

        Args:
            module_name: Name of the module to resolve
            available_modules: All available modules
            refresh: If True, refresh the resolution cache

        Returns:
            List of module names in load order (dependencies first)

        Raises:
            CircularDependencyError: If circular dependencies detected
            ModuleLoadError: If dependency resolution fails
        """
        if not refresh and module_name in self._resolution_cache:
            return self._resolution_cache[module_name]

        if module_name not in available_modules:
            raise ModuleLoadError(f"Module '{module_name}' not found")

        # Build dependency graph
        graph = defaultdict(list)
        visited = set()
        visiting = set()

        def build_graph(mod_name: str):
            if mod_name in visiting:
                raise CircularDependencyError(f"Circular dependency detected involving '{mod_name}'")
            if mod_name in visited:
                return

            visiting.add(mod_name)

            if mod_name not in available_modules:
                raise ModuleLoadError(f"Dependency '{mod_name}' not found")

            metadata = available_modules[mod_name]
            for dep_name in metadata.dependencies.keys():
                graph[mod_name].append(dep_name)
                build_graph(dep_name)

            visiting.remove(mod_name)
            visited.add(mod_name)

        # Build graph starting from requested module
        build_graph(module_name)

        # Perform topological sort
        load_order = self._topological_sort(graph)
        self._resolution_cache[module_name] = load_order

        return load_order

    def _topological_sort(self, graph: Dict[str, List[str]]) -> List[str]:
        """Perform topological sort on dependency graph."""
        in_degree = defaultdict(int)
        for node in graph:
            for dep in graph[node]:
                in_degree[dep] += 1

        # Find nodes with no incoming edges
        queue = deque([node for node in graph if in_degree[node] == 0])
        result = []

        while queue:
            node = queue.popleft()
            result.append(node)

            # Remove edges from this node
            for neighbor in graph.get(node, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        # Check for cycles
        if len(result) != len(graph):
            remaining = set(graph.keys()) - set(result)
            raise CircularDependencyError(f"Dependency cycle detected in: {remaining}")

        return result

    def check_version_compatibility(self, module_name: str,
                                  required_version: str,
                                  available_version: str) -> bool:
        """
        Check if available version satisfies version constraint.

        Supports basic semantic versioning with operators:
        - >=1.0.0 (greater or equal)
        - ^1.0.0 (compatible with 1.x.x)
        - ~1.0.0 (compatible with 1.0.x)
        - * (any version)

        Args:
            module_name: Name of the module
            required_version: Version constraint
            available_version: Available version

        Returns:
            True if compatible, False otherwise
        """
        if required_version == '*':
            return True

        try:
            # Parse semantic versions
            req_parts = [int(x) for x in required_version.lstrip('>=^~').split('.')]
            avail_parts = [int(x) for x in available_version.split('.')]

            # Pad shorter versions with zeros
            while len(req_parts) < 3:
                req_parts.append(0)
            while len(avail_parts) < 3:
                avail_parts.append(0)

            if required_version.startswith('>='):
                return tuple(avail_parts) >= tuple(req_parts)
            elif required_version.startswith('^'):
                return (avail_parts[0] == req_parts[0] and
                       tuple(avail_parts[1:]) >= tuple(req_parts[1:]))
            elif required_version.startswith('~'):
                return (avail_parts[0] == req_parts[0] and
                       avail_parts[1] == req_parts[1] and
                       avail_parts[2] >= req_parts[2])
            else:
                # Exact version match
                return avail_parts == req_parts

        except (ValueError, IndexError):
            logger.warning(f"Invalid version format for {module_name}: {required_version} vs {available_version}")
            return False


class LuaModuleLoader:
    """Main module loader coordinating discovery and dependency resolution."""

    def __init__(self, game_dir: str):
        self.game_dir = Path(game_dir)
        lua_paths = [
            self.game_dir / 'lua',
            self.game_dir / 'lua' / 'modules',
            self.game_dir / 'lua' / 'shared',
            self.game_dir / 'lua' / 'user',
            self.game_dir / 'lua' / 'mudlet'
        ]

        self.discovery = ModuleDiscovery([str(p) for p in lua_paths if p.exists()])
        self.resolver = DependencyResolver(self.discovery)
        self.loaded_modules: Dict[str, LuaModule] = {}
        self._load_cache: Dict[str, str] = {}  # checksum -> content

    def load_module(self, module_name: str, refresh: bool = False) -> LuaModule:
        """
        Load a module and its dependencies.

        Args:
            module_name: Name of the module to load
            refresh: If True, refresh discovery cache

        Returns:
            Loaded LuaModule instance

        Raises:
            ModuleLoadError: If loading fails
        """
        available_modules = self.discovery.scan_directories(refresh=refresh)

        if module_name not in available_modules:
            raise ModuleLoadError(f"Module '{module_name}' not found")

        # Resolve dependencies
        try:
            load_order = self.resolver.resolve_dependencies(module_name, available_modules, refresh)
        except (CircularDependencyError, ModuleLoadError) as e:
            raise e

        # Load modules in dependency order
        for mod_name in load_order:
            if mod_name not in self.loaded_modules or refresh:
                self._load_single_module(mod_name, available_modules[mod_name])

        return self.loaded_modules[module_name]

    def _load_single_module(self, module_name: str, metadata: LuaModuleMetadata) -> None:
        """Load a single module from disk."""
        try:
            with open(metadata.file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Check if content has changed
            if metadata.checksum in self._load_cache:
                cached_content = self._load_cache[metadata.checksum]
                if cached_content == content:
                    # Use cached version if available
                    if module_name in self.loaded_modules:
                        self.loaded_modules[module_name].loaded = True
                        return

            # Create new module
            module = LuaModule(
                metadata=metadata,
                content=content,
                dependencies=set(metadata.dependencies.keys())
            )

            self.loaded_modules[module_name] = module
            self._load_cache[metadata.checksum] = content

            logger.info(f"Loaded LUA module: {module_name} (v{metadata.version})")

        except Exception as e:
            raise ModuleLoadError(f"Failed to load module '{module_name}': {e}")

    def get_available_modules(self, refresh: bool = False) -> Dict[str, LuaModuleMetadata]:
        """Get all available modules."""
        return self.discovery.scan_directories(refresh=refresh)

    def validate_module(self, module_name: str) -> List[str]:
        """
        Validate a module and its dependencies.

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []
        available_modules = self.discovery.scan_directories()

        if module_name not in available_modules:
            errors.append(f"Module '{module_name}' not found")
            return errors

        metadata = available_modules[module_name]

        # Check dependencies
        for dep_name, constraint in metadata.dependencies.items():
            if dep_name not in available_modules:
                errors.append(f"Dependency '{dep_name}' not found")
                continue

            dep_metadata = available_modules[dep_name]
            if not self.resolver.check_version_compatibility(dep_name, constraint, dep_metadata.version):
                errors.append(f"Version mismatch for '{dep_name}': requires {constraint}, found {dep_metadata.version}")

        # Check for circular dependencies
        try:
            self.resolver.resolve_dependencies(module_name, available_modules, refresh=True)
        except CircularDependencyError as e:
            errors.append(str(e))
        except ModuleLoadError as e:
            errors.append(str(e))

        return errors

    def get_module_info(self, module_name: str) -> Optional[LuaModuleMetadata]:
        """Get metadata for a specific module."""
        available = self.discovery.scan_directories()
        return available.get(module_name)

    def clear_cache(self):
        """Clear all caches."""
        self.discovery._discovery_cache.clear()
        self.resolver._resolution_cache.clear()
        self._load_cache.clear()