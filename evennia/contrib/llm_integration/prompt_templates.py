"""
Prompt Template System for LLM Integration

Provides templating system for consistent and reusable LLM prompts.
"""

import os
import logging
from typing import Dict, Any, Optional
from pathlib import Path

try:
    from jinja2 import Environment, FileSystemLoader, Template
    JINJA2_AVAILABLE = True
except ImportError:
    JINJA2_AVAILABLE = False
    Environment = None
    FileSystemLoader = None
    Template = None

logger = logging.getLogger(__name__)


class PromptTemplateManager:
    """
    Manages prompt templates for LLM interactions.

    Supports Jinja2 templating with validation and organization.
    """

    def __init__(self, template_dir: str = None):
        """
        Initialize the template manager.

        Args:
            template_dir: Directory containing template files
        """
        if not JINJA2_AVAILABLE:
            logger.warning("Jinja2 not available, template system disabled")
            self.enabled = False
            return

        self.enabled = True
        self.template_dir = Path(template_dir) if template_dir else Path(__file__).parent / 'templates'

        # Ensure template directory exists
        self.template_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Jinja2 environment
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=False  # We want raw text for prompts
        )

        # Add custom filters
        self._add_custom_filters()

        # Cache for loaded templates
        self._template_cache: Dict[str, Template] = {}

        logger.info(f"Prompt template manager initialized with directory: {self.template_dir}")

    def _add_custom_filters(self):
        """Add custom Jinja2 filters for prompt templating."""

        def format_list(items, separator='\n- ', prefix='- '):
            """Format a list with custom separators."""
            if not items:
                return ""
            return separator + prefix.join(str(item) for item in items)

        def word_count(text):
            """Count words in text."""
            return len(str(text).split())

        def character_count(text):
            """Count characters in text."""
            return len(str(text))

        # Register filters
        self.env.filters['format_list'] = format_list
        self.env.filters['word_count'] = word_count
        self.env.filters['character_count'] = character_count

    def render_template(self, template_name: str, **context) -> str:
        """
        Render a template with context variables.

        Args:
            template_name: Name of the template file (without .j2 extension)
            **context: Context variables for template rendering

        Returns:
            Rendered template string

        Raises:
            Exception: If template rendering fails
        """
        if not self.enabled:
            raise Exception("Template system not enabled")

        try:
            # Get template from cache or load it
            if template_name not in self._template_cache:
                template_path = f"{template_name}.j2"
                self._template_cache[template_name] = self.env.get_template(template_path)

            template = self._template_cache[template_name]

            # Render with context
            rendered = template.render(**context)

            logger.debug(f"Rendered template: {template_name}")
            return rendered

        except Exception as e:
            logger.error(f"Template rendering failed for {template_name}: {e}")
            raise Exception(f"Failed to render template {template_name}: {e}")

    def validate_template(self, template_name: str, required_vars: list = None) -> Dict[str, Any]:
        """
        Validate a template and check for required variables.

        Args:
            template_name: Name of the template to validate
            required_vars: List of required variable names

        Returns:
            Validation result dictionary
        """
        result = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'variables_found': []
        }

        if not self.enabled:
            result['valid'] = False
            result['errors'].append("Template system not enabled")
            return result

        try:
            # Try to load template
            template_path = f"{template_name}.j2"
            template = self.env.get_template(template_path)

            # Check for syntax errors by attempting to render with empty context
            try:
                template.render()
            except Exception as e:
                result['valid'] = False
                result['errors'].append(f"Syntax error: {e}")

            # Extract variables from template (basic implementation)
            template_source = template.generate()
            variables = self._extract_variables(template_source)

            result['variables_found'] = variables

            # Check required variables
            if required_vars:
                missing_vars = set(required_vars) - set(variables)
                if missing_vars:
                    result['warnings'].append(f"Missing variables: {list(missing_vars)}")

        except Exception as e:
            result['valid'] = False
            result['errors'].append(f"Template load error: {e}")

        return result

    def _extract_variables(self, template_source: str) -> list:
        """
        Extract variable names from template source (basic implementation).

        Args:
            template_source: Template source code

        Returns:
            List of variable names found
        """
        import re

        # Find variables in {{ variable }} format
        variable_pattern = r'\{\{\s*([^}]+?)\s*\}\}'
        matches = re.findall(variable_pattern, template_source)

        variables = []
        for match in matches:
            # Extract variable name (handle filters and such)
            var_name = match.split('|')[0].split('.')[0].strip()
            if var_name and var_name not in variables:
                variables.append(var_name)

        return variables

    def list_templates(self) -> list:
        """
        List all available templates.

        Returns:
            List of template names (without .j2 extension)
        """
        if not self.enabled or not self.template_dir.exists():
            return []

        templates = []
        for file_path in self.template_dir.glob("*.j2"):
            template_name = file_path.stem
            templates.append(template_name)

        return sorted(templates)

    def get_template_info(self, template_name: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific template.

        Args:
            template_name: Name of the template

        Returns:
            Template information dictionary or None if not found
        """
        if not self.enabled:
            return None

        try:
            template_path = self.template_dir / f"{template_name}.j2"
            if not template_path.exists():
                return None

            # Get file stats
            stat = template_path.stat()

            # Load and analyze template
            validation = self.validate_template(template_name)

            return {
                'name': template_name,
                'path': str(template_path),
                'size': stat.st_size,
                'modified': stat.st_mtime,
                'valid': validation['valid'],
                'errors': validation['errors'],
                'variables': validation['variables_found']
            }

        except Exception as e:
            logger.error(f"Failed to get template info for {template_name}: {e}")
            return None

    def create_template(self, template_name: str, content: str, overwrite: bool = False) -> bool:
        """
        Create a new template file.

        Args:
            template_name: Name of the template (without .j2 extension)
            content: Template content
            overwrite: Whether to overwrite existing template

        Returns:
            True if created successfully
        """
        if not self.enabled:
            return False

        try:
            template_path = self.template_dir / f"{template_name}.j2"

            if template_path.exists() and not overwrite:
                logger.warning(f"Template {template_name} already exists")
                return False

            with open(template_path, 'w', encoding='utf-8') as f:
                f.write(content)

            # Clear from cache if it was loaded
            if template_name in self._template_cache:
                del self._template_cache[template_name]

            logger.info(f"Created template: {template_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to create template {template_name}: {e}")
            return False

    def delete_template(self, template_name: str) -> bool:
        """
        Delete a template file.

        Args:
            template_name: Name of the template to delete

        Returns:
            True if deleted successfully
        """
        if not self.enabled:
            return False

        try:
            template_path = self.template_dir / f"{template_name}.j2"

            if not template_path.exists():
                logger.warning(f"Template {template_name} does not exist")
                return False

            template_path.unlink()

            # Clear from cache
            if template_name in self._template_cache:
                del self._template_cache[template_name]

            logger.info(f"Deleted template: {template_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete template {template_name}: {e}")
            return False