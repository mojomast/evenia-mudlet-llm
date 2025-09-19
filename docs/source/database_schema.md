# Database Schema Extensions

## Overview

This document outlines the database schema extensions required to support Mudlet integration, LUA scripting, and LLM features in Evennia. The extensions include new tables for script storage, AI content management, and user customization while maintaining compatibility with existing Evennia models.

## Schema Design Principles

### Compatibility
- Preserve all existing Evennia tables and relationships
- Add new tables without modifying core Evennia schemas
- Use proper foreign key relationships to existing models
- Ensure backwards compatibility for migrations

### Performance
- Implement appropriate indexes for query optimization
- Use JSON fields for flexible data storage where appropriate
- Consider read/write patterns for each table
- Plan for data growth and archival strategies

### Maintainability
- Clear naming conventions for new tables
- Comprehensive documentation for each field
- Proper constraints and validation rules
- Migration scripts with rollback capabilities

## LUA Script Storage Schema

### LuaScript Model
Storage for LUA script metadata and content:

```python
class LuaScript(models.Model):
    """Storage for LUA scripts with metadata"""

    # Basic information
    name = models.CharField(max_length=255, help_text="Script name")
    version = models.CharField(max_length=50, default="1.0.0", help_text="Script version")
    author = models.CharField(max_length=255, blank=True, help_text="Script author")

    # Content and metadata
    content = models.TextField(help_text="LUA script content")
    description = models.TextField(blank=True, help_text="Script description")
    script_type = models.CharField(
        max_length=50,
        choices=[
            ('trigger', 'Trigger Script'),
            ('alias', 'Alias Script'),
            ('timer', 'Timer Script'),
            ('module', 'Reusable Module'),
            ('mudlet_compat', 'Mudlet Compatibility'),
        ],
        help_text="Type of LUA script"
    )

    # Relationships
    game = models.ForeignKey(
        'evennia.Game',
        on_delete=models.CASCADE,
        related_name='lua_scripts',
        help_text="Game this script belongs to"
    )
    owner = models.ForeignKey(
        'evennia.Player',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lua_scripts',
        help_text="Player who owns this script"
    )

    # Status and permissions
    is_active = models.BooleanField(default=True, help_text="Whether script is active")
    is_public = models.BooleanField(default=False, help_text="Whether script is publicly shareable")
    permission_level = models.CharField(
        max_length=20,
        choices=[
            ('private', 'Private'),
            ('shared', 'Shared with group'),
            ('public', 'Public'),
        ],
        default='private',
        help_text="Script sharing permissions"
    )

    # Metadata
    tags = models.JSONField(default=list, help_text="Script tags for categorization")
    dependencies = models.JSONField(default=list, help_text="Required dependencies")
    config_schema = models.JSONField(default=dict, help_text="Configuration schema")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Performance tracking
    execution_count = models.PositiveIntegerField(default=0, help_text="Times script has been executed")
    last_executed = models.DateTimeField(null=True, blank=True)
    avg_execution_time = models.FloatField(default=0.0, help_text="Average execution time in seconds")

    class Meta:
        unique_together = ['game', 'name', 'version']
        indexes = [
            models.Index(fields=['game', 'script_type']),
            models.Index(fields=['owner', 'is_active']),
            models.Index(fields=['is_public', 'updated_at']),
            models.Index(fields=['tags'], name='lua_script_tags_gin'),
        ]

    def __str__(self):
        return f"{self.name} v{self.version}"
```

### LuaScriptExecution Model
Track script execution for debugging and performance monitoring:

```python
class LuaScriptExecution(models.Model):
    """Track LUA script executions for debugging and analytics"""

    script = models.ForeignKey(
        LuaScript,
        on_delete=models.CASCADE,
        related_name='executions'
    )
    session = models.ForeignKey(
        'evennia.Session',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Session that executed the script"
    )

    # Execution details
    executed_at = models.DateTimeField(auto_now_add=True)
    execution_time = models.FloatField(help_text="Execution time in seconds")
    success = models.BooleanField(default=True, help_text="Whether execution was successful")

    # Context information
    trigger_type = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('manual', 'Manual Execution'),
            ('trigger', 'Trigger Fired'),
            ('alias', 'Alias Executed'),
            ('timer', 'Timer Fired'),
            ('event', 'Event Handler'),
        ],
        help_text="What triggered the execution"
    )
    context_data = models.JSONField(default=dict, help_text="Execution context")

    # Error information
    error_message = models.TextField(blank=True, help_text="Error message if execution failed")
    error_line = models.PositiveIntegerField(null=True, blank=True, help_text="Line number of error")
    stack_trace = models.TextField(blank=True, help_text="Full stack trace")

    # Resource usage
    memory_used = models.PositiveIntegerField(default=0, help_text="Memory used in bytes")
    instructions_count = models.PositiveIntegerField(default=0, help_text="LUA instructions executed")

    class Meta:
        indexes = [
            models.Index(fields=['script', 'executed_at']),
            models.Index(fields=['success', 'executed_at']),
            models.Index(fields=['execution_time']),
        ]

    def __str__(self):
        status = "SUCCESS" if self.success else "FAILED"
        return f"{self.script.name} - {status} at {self.executed_at}"
```

### LuaModuleDependency Model
Track dependencies between LUA modules:

```python
class LuaModuleDependency(models.Model):
    """Track dependencies between LUA modules"""

    dependent_script = models.ForeignKey(
        LuaScript,
        on_delete=models.CASCADE,
        related_name='depends_on'
    )
    dependency_script = models.ForeignKey(
        LuaScript,
        on_delete=models.CASCADE,
        related_name='depended_by'
    )

    # Dependency information
    version_requirement = models.CharField(
        max_length=100,
        blank=True,
        help_text="Version requirement (e.g., '>=1.0.0')"
    )
    is_optional = models.BooleanField(default=False, help_text="Whether dependency is optional")

    # Resolution status
    resolved_at = models.DateTimeField(null=True, blank=True, help_text="When dependency was resolved")
    resolution_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending Resolution'),
            ('resolved', 'Resolved'),
            ('failed', 'Failed to Resolve'),
            ('conflicted', 'Version Conflict'),
        ],
        default='pending'
    )

    class Meta:
        unique_together = ['dependent_script', 'dependency_script']
        indexes = [
            models.Index(fields=['resolution_status']),
            models.Index(fields=['resolved_at']),
        ]
```

## LLM Integration Schema

### LLMConversation Model
Store conversation history for LLM interactions:

```python
class LLMConversation(models.Model):
    """Store conversation history for LLM interactions"""

    # Conversation identification
    conversation_id = models.CharField(
        max_length=255,
        unique=True,
        help_text="Unique conversation identifier"
    )
    title = models.CharField(max_length=255, blank=True, help_text="Conversation title")

    # Participants
    initiator = models.ForeignKey(
        'evennia.Player',
        on_delete=models.CASCADE,
        related_name='llm_conversations_initiated'
    )
    participants = models.ManyToManyField(
        'evennia.Player',
        related_name='llm_conversations_participated',
        blank=True,
        help_text="Other participants in the conversation"
    )

    # Context information
    context_type = models.CharField(
        max_length=50,
        choices=[
            ('npc_interaction', 'NPC Interaction'),
            ('worldbuilding', 'Worldbuilding Session'),
            ('content_generation', 'Content Generation'),
            ('gm_assistance', 'GM Assistance'),
            ('general', 'General Chat'),
        ],
        help_text="Type of conversation context"
    )
    context_object_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="ID of related Evennia object (room, character, etc.)"
    )
    context_data = models.JSONField(default=dict, help_text="Additional context information")

    # Conversation metadata
    created_at = models.DateTimeField(auto_now_add=True)
    last_activity = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True, help_text="Whether conversation is active")
    message_count = models.PositiveIntegerField(default=0, help_text="Number of messages")

    # Settings and preferences
    preferred_provider = models.CharField(max_length=50, blank=True, help_text="Preferred LLM provider")
    temperature = models.FloatField(default=0.7, help_text="LLM temperature setting")
    max_tokens = models.PositiveIntegerField(default=1000, help_text="Maximum tokens per response")

    class Meta:
        indexes = [
            models.Index(fields=['initiator', 'created_at']),
            models.Index(fields=['context_type', 'context_object_id']),
            models.Index(fields=['is_active', 'last_activity']),
        ]

    def __str__(self):
        return f"{self.title or 'Conversation'} with {self.initiator}"
```

### LLMMessage Model
Individual messages within conversations:

```python
class LLMMessage(models.Model):
    """Individual messages in LLM conversations"""

    conversation = models.ForeignKey(
        LLMConversation,
        on_delete=models.CASCADE,
        related_name='messages'
    )

    # Message content
    role = models.CharField(
        max_length=20,
        choices=[
            ('user', 'User Message'),
            ('assistant', 'AI Assistant'),
            ('system', 'System Message'),
            ('function', 'Function Call'),
        ],
        help_text="Role of the message sender"
    )
    content = models.TextField(help_text="Message content")
    content_type = models.CharField(
        max_length=20,
        choices=[
            ('text', 'Plain Text'),
            ('json', 'JSON Data'),
            ('function_call', 'Function Call'),
            ('function_result', 'Function Result'),
        ],
        default='text',
        help_text="Type of content"
    )

    # Metadata
    sent_at = models.DateTimeField(auto_now_add=True)
    token_count = models.PositiveIntegerField(default=0, help_text="Number of tokens in message")

    # Provider information
    provider = models.CharField(max_length=50, blank=True, help_text="LLM provider used")
    model = models.CharField(max_length=100, blank=True, help_text="LLM model used")
    provider_response_id = models.CharField(max_length=255, blank=True, help_text="Provider's response ID")

    # Function call information (if applicable)
    function_name = models.CharField(max_length=100, blank=True, help_text="Called function name")
    function_args = models.JSONField(default=dict, help_text="Function arguments")
    function_result = models.JSONField(default=dict, help_text="Function execution result")

    # Quality and feedback
    user_rating = models.IntegerField(
        null=True,
        blank=True,
        choices=[(1, 'Poor'), (2, 'Fair'), (3, 'Good'), (4, 'Very Good'), (5, 'Excellent')],
        help_text="User rating of the message"
    )
    user_feedback = models.TextField(blank=True, help_text="User feedback on the message")

    class Meta:
        ordering = ['sent_at']
        indexes = [
            models.Index(fields=['conversation', 'sent_at']),
            models.Index(fields=['role', 'sent_at']),
            models.Index(fields=['provider', 'model']),
        ]

    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."
```

### LLMCache Model
Cache for LLM responses to improve performance:

```python
class LLMCache(models.Model):
    """Cache for LLM responses to improve performance"""

    # Cache key (hash of prompt and context)
    cache_key = models.CharField(max_length=255, unique=True, help_text="Hash of prompt and context")

    # Cached content
    prompt = models.TextField(help_text="Original prompt")
    response = models.TextField(help_text="Cached response")
    context_hash = models.CharField(max_length=255, help_text="Hash of context data")

    # Metadata
    provider = models.CharField(max_length=50, help_text="LLM provider used")
    model = models.CharField(max_length=100, help_text="LLM model used")
    created_at = models.DateTimeField(auto_now_add=True)
    last_accessed = models.DateTimeField(auto_now=True)
    access_count = models.PositiveIntegerField(default=0, help_text="Number of times accessed")

    # Expiration and performance
    ttl_seconds = models.PositiveIntegerField(default=3600, help_text="Time to live in seconds")
    response_time = models.FloatField(help_text="Original response time")
    token_count = models.PositiveIntegerField(default=0, help_text="Tokens in response")

    # Semantic information
    prompt_embedding = models.JSONField(
        default=list,
        help_text="Vector embedding of the prompt for semantic similarity"
    )
    similarity_threshold = models.FloatField(default=0.85, help_text="Similarity threshold for cache hits")

    class Meta:
        indexes = [
            models.Index(fields=['last_accessed']),
            models.Index(fields=['provider', 'model']),
            models.Index(fields=['ttl_seconds'], name='llm_cache_ttl_idx'),
            models.Index(fields=['prompt_embedding'], name='llm_cache_embedding_gin'),
        ]

    def is_expired(self) -> bool:
        """Check if cache entry has expired"""
        return (timezone.now() - self.created_at).total_seconds() > self.ttl_seconds

    def __str__(self):
        return f"Cache entry for {self.provider}/{self.model}"
```

### AICharacterPersonality Model
Store personality traits for AI characters:

```python
class AICharacterPersonality(models.Model):
    """Store personality traits for AI characters"""

    character = models.OneToOneField(
        'evennia.Character',
        on_delete=models.CASCADE,
        related_name='ai_personality',
        help_text="Evennia character this personality belongs to"
    )

    # Big Five personality traits (0-1 scale)
    openness = models.FloatField(default=0.5, help_text="Openness to experience")
    conscientiousness = models.FloatField(default=0.5, help_text="Conscientiousness")
    extraversion = models.FloatField(default=0.5, help_text="Extraversion")
    agreeableness = models.FloatField(default=0.5, help_text="Agreeableness")
    neuroticism = models.FloatField(default=0.5, help_text="Neuroticism")

    # Game-specific traits
    aggression = models.FloatField(default=0.5, help_text="Combat aggression level")
    loyalty = models.FloatField(default=0.5, help_text="Loyalty to groups/factions")
    intelligence = models.FloatField(default=0.5, help_text="Problem-solving intelligence")
    creativity = models.FloatField(default=0.5, help_text="Creative thinking ability")
    emotional_range = models.FloatField(default=0.5, help_text="Emotional expressiveness")

    # Personality metadata
    personality_type = models.CharField(
        max_length=50,
        blank=True,
        help_text="Archetypal personality type (e.g., 'wise_mentor', 'tricky_merchant')"
    )
    description = models.TextField(blank=True, help_text="Natural language description of personality")

    # Evolution tracking
    created_at = models.DateTimeField(auto_now_add=True)
    last_evolution = models.DateTimeField(auto_now=True)
    evolution_events = models.JSONField(default=list, help_text="Events that shaped personality")

    class Meta:
        indexes = [
            models.Index(fields=['personality_type']),
            models.Index(fields=['openness', 'extraversion']),  # Common query pattern
        ]

    def get_trait_vector(self) -> list:
        """Get personality as vector for ML processing"""
        return [
            self.openness, self.conscientiousness, self.extraversion,
            self.agreeableness, self.neuroticism, self.aggression,
            self.loyalty, self.intelligence, self.creativity,
            self.emotional_range
        ]

    def __str__(self):
        return f"{self.character.name}'s personality ({self.personality_type})"
```

### AICharacterMemory Model
Store episodic and semantic memory for AI characters:

```python
class AICharacterMemory(models.Model):
    """Store episodic and semantic memory for AI characters"""

    character = models.ForeignKey(
        AICharacterPersonality,
        on_delete=models.CASCADE,
        related_name='memories'
    )

    # Memory type
    memory_type = models.CharField(
        max_length=20,
        choices=[
            ('episodic', 'Episodic Memory'),
            ('semantic', 'Semantic Memory'),
            ('emotional', 'Emotional Association'),
        ],
        help_text="Type of memory"
    )

    # Memory content
    content = models.JSONField(help_text="Memory content data")
    description = models.TextField(help_text="Human-readable description")

    # Memory metadata
    importance = models.FloatField(default=0.5, help_text="Memory importance (0-1)")
    emotional_impact = models.FloatField(default=0.0, help_text="Emotional impact (-1 to 1)")
    confidence = models.FloatField(default=1.0, help_text="Confidence in memory accuracy")

    # Temporal information
    created_at = models.DateTimeField(auto_now_add=True)
    occurred_at = models.DateTimeField(null=True, blank=True, help_text="When the memory event occurred")
    last_accessed = models.DateTimeField(auto_now=True)
    access_count = models.PositiveIntegerField(default=0, help_text="Times memory was accessed")

    # Context and relationships
    participants = models.JSONField(default=list, help_text="People/objects involved")
    location = models.CharField(max_length=255, blank=True, help_text="Location where memory occurred")
    related_memories = models.ManyToManyField(
        'self',
        blank=True,
        help_text="Related memories"
    )

    # Decay and evolution
    decay_factor = models.FloatField(default=1.0, help_text="Memory decay factor")
    evolved_from = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='evolved_into',
        help_text="Memory this evolved from"
    )

    class Meta:
        indexes = [
            models.Index(fields=['character', 'memory_type', 'importance']),
            models.Index(fields=['character', 'last_accessed']),
            models.Index(fields=['importance', 'decay_factor']),
            models.Index(fields=['participants'], name='ai_memory_participants_gin'),
        ]

    def apply_decay(self, current_time: datetime):
        """Apply time-based decay to memory"""
        if self.occurred_at:
            time_diff = (current_time - self.occurred_at).total_seconds()
            # Exponential decay over time (adjust parameters as needed)
            self.decay_factor = math.exp(-time_diff / (30 * 24 * 3600))  # 30-day half-life
            self.save()

    def __str__(self):
        return f"{self.character.character.name}: {self.description[:50]}..."
```

### AIRelationship Model
Track relationships between AI characters and players:

```python
class AIRelationship(models.Model):
    """Track relationships between AI characters and players"""

    ai_character = models.ForeignKey(
        AICharacterPersonality,
        on_delete=models.CASCADE,
        related_name='relationships'
    )
    player = models.ForeignKey(
        'evennia.Player',
        on_delete=models.CASCADE,
        related_name='ai_relationships'
    )

    # Relationship dimensions
    trust = models.FloatField(default=0.5, help_text="Trust level (-1 to 1)")
    affection = models.FloatField(default=0.0, help_text="Affection level (-1 to 1)")
    respect = models.FloatField(default=0.0, help_text="Respect level (-1 to 1)")
    fear = models.FloatField(default=0.0, help_text="Fear level (-1 to 1)")

    # Relationship metadata
    relationship_type = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('friend', 'Friend'),
            ('enemy', 'Enemy'),
            ('mentor', 'Mentor'),
            ('student', 'Student'),
            ('ally', 'Ally'),
            ('rival', 'Rival'),
            ('acquaintance', 'Acquaintance'),
        ],
        help_text="Type of relationship"
    )
    description = models.TextField(blank=True, help_text="Relationship description")

    # Interaction tracking
    interaction_count = models.PositiveIntegerField(default=0, help_text="Number of interactions")
    first_interaction = models.DateTimeField(auto_now_add=True)
    last_interaction = models.DateTimeField(auto_now=True)

    # Shared experiences
    shared_experiences = models.JSONField(default=list, help_text="List of shared experiences")
    mutual_friends = models.JSONField(default=list, help_text="Mutual friends/ allies")
    conflicts = models.JSONField(default=list, help_text="Past conflicts")

    class Meta:
        unique_together = ['ai_character', 'player']
        indexes = [
            models.Index(fields=['trust', 'affection']),
            models.Index(fields=['relationship_type']),
            models.Index(fields=['last_interaction']),
        ]

    def update_relationship(self, interaction_type: str, intensity: float):
        """Update relationship based on interaction"""
        if interaction_type == 'positive':
            self.trust = min(1.0, self.trust + intensity * 0.1)
            self.affection = min(1.0, self.affection + intensity * 0.05)
        elif interaction_type == 'negative':
            self.trust = max(-1.0, self.trust - intensity * 0.1)
            self.affection = max(-1.0, self.affection - intensity * 0.05)

        self.interaction_count += 1
        self.last_interaction = timezone.now()
        self.save()

    def __str__(self):
        return f"{self.ai_character.character.name} -> {self.player.username}: {self.relationship_type}"
```

## Content Management Schema

### GeneratedContent Model
Track AI-generated content for approval and versioning:

```python
class GeneratedContent(models.Model):
    """Track AI-generated content for approval and versioning"""

    # Content identification
    content_type = models.CharField(
        max_length=50,
        choices=[
            ('room_description', 'Room Description'),
            ('character_background', 'Character Background'),
            ('quest_description', 'Quest Description'),
            ('item_description', 'Item Description'),
            ('lore_entry', 'Lore Entry'),
            ('dialogue', 'NPC Dialogue'),
        ],
        help_text="Type of generated content"
    )
    content_id = models.CharField(max_length=255, help_text="Unique content identifier")

    # Content data
    title = models.CharField(max_length=255, blank=True, help_text="Content title")
    content = models.TextField(help_text="Generated content text")
    metadata = models.JSONField(default=dict, help_text="Content metadata")

    # Generation information
    generator = models.ForeignKey(
        'evennia.Player',
        on_delete=models.SET_NULL,
        null=True,
        related_name='generated_content'
    )
    generation_prompt = models.TextField(blank=True, help_text="Prompt used for generation")
    provider = models.CharField(max_length=50, blank=True, help_text="LLM provider used")
    model = models.CharField(max_length=100, blank=True, help_text="LLM model used")

    # Approval workflow
    status = models.CharField(
        max_length=20,
        choices=[
            ('draft', 'Draft'),
            ('pending_review', 'Pending Review'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
            ('published', 'Published'),
        ],
        default='draft',
        help_text="Content approval status"
    )

    # Review information
    reviewer = models.ForeignKey(
        'evennia.Player',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_content'
    )
    review_comments = models.TextField(blank=True, help_text="Review comments")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Version control
    version = models.PositiveIntegerField(default=1, help_text="Content version number")
    parent_version = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='child_versions',
        help_text="Parent version this was derived from"
    )

    # Usage tracking
    usage_count = models.PositiveIntegerField(default=0, help_text="Times content was used")
    last_used = models.DateTimeField(null=True, blank=True)
    user_ratings = models.JSONField(default=dict, help_text="User ratings and feedback")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['content_type', 'content_id', 'version']
        indexes = [
            models.Index(fields=['content_type', 'status']),
            models.Index(fields=['generator', 'created_at']),
            models.Index(fields=['status', 'updated_at']),
            models.Index(fields=['usage_count']),
        ]

    def __str__(self):
        return f"{self.content_type}: {self.title} v{self.version}"
```

### ContentApprovalWorkflow Model
Manage content approval processes:

```python
class ContentApprovalWorkflow(models.Model):
    """Manage content approval processes"""

    content = models.OneToOneField(
        GeneratedContent,
        on_delete=models.CASCADE,
        related_name='approval_workflow'
    )

    # Workflow configuration
    approval_type = models.CharField(
        max_length=20,
        choices=[
            ('automatic', 'Automatic Approval'),
            ('single_reviewer', 'Single Reviewer'),
            ('multiple_reviewers', 'Multiple Reviewers'),
            ('committee', 'Review Committee'),
        ],
        default='single_reviewer',
        help_text="Type of approval workflow"
    )

    # Reviewers
    required_reviewers = models.ManyToManyField(
        'evennia.Player',
        related_name='assigned_reviews',
        help_text="Players assigned to review this content"
    )
    min_approvals = models.PositiveIntegerField(default=1, help_text="Minimum approvals required")

    # Current status
    current_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending Review'),
            ('in_review', 'Under Review'),
            ('approved', 'Approved'),
            ('rejected', 'Rejected'),
            ('escalated', 'Escalated'),
        ],
        default='pending'
    )

    # Review tracking
    reviews = models.JSONField(default=list, help_text="List of completed reviews")
    approval_count = models.PositiveIntegerField(default=0, help_text="Number of approvals")
    rejection_count = models.PositiveIntegerField(default=0, help_text="Number of rejections")

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    deadline = models.DateTimeField(null=True, blank=True, help_text="Review deadline")

    # Escalation
    escalation_level = models.PositiveIntegerField(default=0, help_text="Current escalation level")
    escalated_to = models.ManyToManyField(
        'evennia.Player',
        related_name='escalated_reviews',
        blank=True,
        help_text="Players review was escalated to"
    )

    class Meta:
        indexes = [
            models.Index(fields=['current_status']),
            models.Index(fields=['deadline']),
        ]

    def add_review(self, reviewer: 'Player', decision: str, comments: str = None):
        """Add a review to the workflow"""
        review = {
            'reviewer_id': reviewer.id,
            'reviewer_name': reviewer.username,
            'decision': decision,
            'comments': comments,
            'reviewed_at': timezone.now().isoformat()
        }

        self.reviews.append(review)

        if decision == 'approve':
            self.approval_count += 1
        elif decision == 'reject':
            self.rejection_count += 1

        self._check_completion()
        self.save()

    def _check_completion(self):
        """Check if workflow is complete"""
        if self.approval_count >= self.min_approvals:
            self.current_status = 'approved'
            self.completed_at = timezone.now()
        elif self.rejection_count > len(self.required_reviewers) - self.min_approvals:
            self.current_status = 'rejected'
            self.completed_at = timezone.now()

    def __str__(self):
        return f"Approval workflow for {self.content}"
```

## User Interface Customization Schema

### UserInterfaceSettings Model
Store user UI customization preferences:

```python
class UserInterfaceSettings(models.Model):
    """Store user UI customization preferences"""

    user = models.OneToOneField(
        'evennia.Player',
        on_delete=models.CASCADE,
        related_name='ui_settings'
    )

    # Layout preferences
    layout_preset = models.CharField(
        max_length=50,
        choices=[
            ('classic_mudlet', 'Classic Mudlet'),
            ('minimal', 'Minimal'),
            ('maximal', 'Maximal'),
            ('custom', 'Custom'),
        ],
        default='classic_mudlet',
        help_text="UI layout preset"
    )
    custom_layout = models.JSONField(default=dict, help_text="Custom layout configuration")

    # Color scheme
    color_scheme = models.CharField(
        max_length=50,
        choices=[
            ('mudlet_dark', 'Mudlet Dark'),
            ('mudlet_light', 'Mudlet Light'),
            ('high_contrast', 'High Contrast'),
            ('custom', 'Custom'),
        ],
        default='mudlet_dark',
        help_text="Color scheme"
    )
    custom_colors = models.JSONField(default=dict, help_text="Custom color definitions")

    # Font settings
    font_family = models.CharField(max_length=100, default='Monaco, monospace', help_text="Font family")
    font_size = models.PositiveIntegerField(default=12, help_text="Base font size")

    # Window preferences
    window_positions = models.JSONField(default=dict, help_text="Saved window positions")
    window_sizes = models.JSONField(default=dict, help_text="Saved window sizes")
    window_visibility = models.JSONField(default=dict, help_text="Window visibility settings")

    # Feature toggles
    features_enabled = models.JSONField(
        default=dict,
        help_text="Enabled/disabled features"
    )

    # Keyboard shortcuts
    keyboard_shortcuts = models.JSONField(default=dict, help_text="Custom keyboard shortcuts")

    # Notification preferences
    notifications = models.JSONField(
        default=dict,
        help_text="Notification settings"
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['layout_preset']),
            models.Index(fields=['color_scheme']),
        ]

    def get_setting(self, key: str, default=None):
        """Get a specific setting value"""
        # Navigate nested settings structure
        keys = key.split('.')
        value = self.custom_layout
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set_setting(self, key: str, value):
        """Set a specific setting value"""
        keys = key.split('.')
        settings = self.custom_layout

        # Navigate to the correct nesting level
        for k in keys[:-1]:
            if k not in settings:
                settings[k] = {}
            settings = settings[k]

        settings[keys[-1]] = value
        self.save()

    def __str__(self):
        return f"{self.user.username}'s UI settings"
```

## Migration Strategy

### Migration Planning

#### Phase 1: Core Schema Creation
Initial migration to create new tables:

```python
# 0001_initial_schema.py
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('evennia', 'current_evennia_migration'),
    ]

    operations = [
        migrations.CreateModel(
            name='LuaScript',
            fields=[
                # ... field definitions
            ],
        ),
        migrations.CreateModel(
            name='LLMConversation',
            fields=[
                # ... field definitions
            ],
        ),
        # ... create other models
    ]
```

#### Phase 2: Relationship Establishment
Add foreign key relationships and constraints:

```python
# 0002_relationships_and_constraints.py
class Migration(migrations.Migration):
    dependencies = [
        ('mudlet_integration', '0001_initial_schema'),
    ]

    operations = [
        migrations.AddField(
            model_name='luascript',
            name='game',
            field=models.ForeignKey(
                'evennia.Game',
                on_delete=models.CASCADE,
                related_name='lua_scripts'
            ),
        ),
        # ... add other relationships
    ]
```

#### Phase 3: Index Optimization
Add performance indexes:

```python
# 0003_performance_indexes.py
class Migration(migrations.Migration):
    dependencies = [
        ('mudlet_integration', '0002_relationships_and_constraints'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='luascript',
            index=models.Index(fields=['game', 'script_type']),
        ),
        # ... add other indexes
    ]
```

#### Phase 4: Data Migration
Migrate existing data if needed:

```python
# 0004_data_migration.py
from django.db import migrations

def migrate_existing_scripts(apps, schema_editor):
    """Migrate any existing script data"""
    # Implementation for migrating existing data

class Migration(migrations.Migration):
    dependencies = [
        ('mudlet_integration', '0003_performance_indexes'),
    ]

    operations = [
        migrations.RunPython(migrate_existing_scripts),
    ]
```

### Rollback Strategy

#### Safe Rollback
Ensure migrations can be safely rolled back:

```python
# 0005_rollback_safety.py
class Migration(migrations.Migration):
    dependencies = [
        ('mudlet_integration', '0004_data_migration'),
    ]

    operations = [
        migrations.AlterField(
            model_name='luascript',
            name='content',
            field=models.TextField(help_text='LUA script content (compressed if large)'),
        ),
    ]
```

### Performance Considerations

#### Query Optimization
- Use `select_related()` and `prefetch_related()` for foreign key queries
- Implement database-level pagination for large result sets
- Cache frequently accessed data (LLM responses, script metadata)

#### Storage Optimization
- Compress large text fields (script content, conversation history)
- Use appropriate field types (JSON for structured data, Text for large content)
- Implement data archival for old records

#### Monitoring and Maintenance
- Add database health checks
- Implement automated cleanup of expired cache entries
- Monitor query performance and adjust indexes as needed

This schema provides a solid foundation for the enhanced Evennia features while maintaining compatibility with existing installations.