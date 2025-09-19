# LLM Integration Architecture

## Overview

The LLM Integration system provides AI-powered capabilities for Evennia games, including dynamic content generation, intelligent NPC interactions, and automated worldbuilding assistance. The architecture supports multiple LLM providers with consistent interfaces and advanced context management.

## Service Layer Architecture

### Multi-Provider LLM Manager

#### Core Service Implementation
Centralized management of multiple LLM providers:

```python
class LLMManager:
    """Unified interface to multiple LLM providers"""

    def __init__(self, config: Dict[str, Any]):
        self.providers = {}
        self.default_provider = None
        self.fallback_chain = []
        self.setup_providers(config)

    async def generate_response(self, prompt: str,
                              provider: str = None,
                              model: str = None,
                              **kwargs) -> LLMResponse:
        """Generate response using specified or default provider"""
        provider_instance = self._select_provider(provider)

        try:
            response = await provider_instance.generate(prompt, model, **kwargs)
            return LLMResponse(
                content=response,
                provider=provider,
                model=model,
                tokens_used=self._count_tokens(prompt, response),
                generation_time=time.time() - start_time
            )
        except Exception as e:
            return await self._handle_failure(e, prompt, **kwargs)
```

#### Provider Interface
Abstract base class for all LLM providers:

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class LLMProvider(ABC):
    """Abstract base class for LLM providers"""

    @abstractmethod
    async def generate(self, prompt: str, model: str = None, **kwargs) -> str:
        """Generate text response"""
        pass

    @abstractmethod
    def list_models(self) -> List[str]:
        """List available models"""
        pass

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        pass

    @abstractmethod
    async def check_health(self) -> bool:
        """Check provider availability"""
        pass
```

#### Supported Providers
- **OpenAI Provider**: GPT-3.5, GPT-4, GPT-4-turbo
- **Anthropic Provider**: Claude 2, Claude Instant
- **Local Providers**: Ollama, llama.cpp, GPT4All
- **Cloud Providers**: Azure OpenAI, Google Vertex AI

### Load Balancing and Failover

#### Provider Selection Strategy
Intelligent provider selection based on:
- Response quality requirements
- Cost considerations
- Response time requirements
- Current provider load and availability

```python
class ProviderSelector:
    def select_provider(self, requirements: Dict[str, Any]) -> LLMProvider:
        """Select best provider for given requirements"""
        candidates = self._filter_candidates(requirements)

        if requirements.get('priority') == 'cost':
            return min(candidates, key=lambda p: p.cost_per_token)
        elif requirements.get('priority') == 'speed':
            return min(candidates, key=lambda p: p.avg_response_time)
        elif requirements.get('priority') == 'quality':
            return max(candidates, key=lambda p: p.quality_score)

        return self.default_provider
```

#### Automatic Failover
Seamless fallback to alternative providers:
- Primary provider failure detection
- Automatic switch to backup provider
- Request retry with exponential backoff
- User notification of provider switches

## Prompt Template System

### Template Engine Architecture

#### Jinja2-Based Templating
Flexible prompt generation using Jinja2:

```python
from jinja2 import Environment, FileSystemLoader

class PromptTemplateManager:
    def __init__(self, template_dir: str):
        self.env = Environment(loader=FileSystemLoader(template_dir))
        self.templates = {}

    def render_template(self, template_name: str, **context) -> str:
        """Render template with context variables"""
        template = self.env.get_template(template_name)
        return template.render(**context)

    def validate_template(self, template_name: str) -> List[str]:
        """Validate template syntax and required variables"""
        # Check for undefined variables, syntax errors
        pass
```

#### Template Categories
Organized template library:

```
templates/
├── npc/
│   ├── dialogue_response.j2
│   ├── personality_driven.j2
│   └── knowledge_based.j2
├── worldbuilding/
│   ├── room_description.j2
│   ├── quest_generation.j2
│   └── lore_creation.j2
├── content/
│   ├── item_description.j2
│   ├── character_background.j2
│   └── event_description.j2
└── system/
    ├── error_handling.j2
    ├── context_summary.j2
    └── consistency_check.j2
```

### Dynamic Template Selection

#### Context-Aware Template Selection
Automatic template selection based on context:

```python
class TemplateSelector:
    def select_template(self, context: Dict[str, Any]) -> str:
        """Select appropriate template based on context"""
        content_type = context.get('type', 'general')

        if content_type == 'npc_dialogue':
            return self._select_dialogue_template(context)
        elif content_type == 'room_description':
            return self._select_room_template(context)
        elif content_type == 'quest':
            return self._select_quest_template(context)

        return 'general_response.j2'
```

#### Template Variables
Standardized variable system:

```python
# Common template variables
template_vars = {
    'speaker': character_info,
    'listener': player_info,
    'location': current_room,
    'recent_events': event_history,
    'world_state': current_world_state,
    'character_memory': npc_memory,
    'conversation_history': dialogue_history,
    'tone': desired_tone,
    'length': response_length
}
```

## Context Management System

### Conversation Context Tracking

#### Context Storage Architecture
Multi-level context management:

```python
class ContextManager:
    def __init__(self):
        self.short_term = {}  # Recent conversation turns
        self.long_term = {}   # Important facts and relationships
        self.world_state = {} # Current world information
        self.session_context = {} # Per-session state

    def add_context(self, session_id: str, context_type: str, data: Dict):
        """Add context data with automatic cleanup"""
        if context_type == 'conversation':
            self._add_conversation_context(session_id, data)
        elif context_type == 'world':
            self._add_world_context(data)
        elif context_type == 'character':
            self._add_character_context(session_id, data)

    def get_context(self, session_id: str, context_types: List[str] = None) -> Dict:
        """Retrieve relevant context for generation"""
        context = {}

        if not context_types or 'conversation' in context_types:
            context.update(self.short_term.get(session_id, {}))
        if not context_types or 'world' in context_types:
            context.update(self.world_state)
        if not context_types or 'character' in context_types:
            context.update(self.long_term.get(session_id, {}))

        return context
```

#### Context Compression
Intelligent context summarization:

```python
class ContextCompressor:
    def compress_context(self, context: Dict, max_tokens: int) -> Dict:
        """Compress context to fit within token limits"""
        # Remove less important information
        # Summarize long conversations
        # Prioritize recent and relevant information
        compressed = {}

        # Keep essential information
        compressed['essentials'] = self._extract_essentials(context)

        # Summarize conversations if too long
        if len(context.get('conversation', [])) > 10:
            compressed['conversation_summary'] = self._summarize_conversation(
                context['conversation']
            )

        return compressed
```

### Memory Systems

#### Episodic Memory
Event-based memory storage:

```python
class EpisodicMemory:
    def __init__(self):
        self.events = []  # List of (timestamp, event_data) tuples
        self.max_events = 1000

    def add_event(self, event_type: str, participants: List[str],
                  details: Dict, importance: float):
        """Add event to memory with importance scoring"""
        event = {
            'timestamp': time.time(),
            'type': event_type,
            'participants': participants,
            'details': details,
            'importance': importance,
            'decay_factor': 1.0
        }

        self.events.append(event)
        self._apply_decay()
        self._trim_events()

    def recall_events(self, query: Dict, limit: int = 10) -> List[Dict]:
        """Recall relevant events based on query"""
        # Search by participants, time range, event type, etc.
        relevant_events = self._search_events(query)
        return sorted(relevant_events,
                     key=lambda e: e['importance'] * e['decay_factor'],
                     reverse=True)[:limit]
```

#### Semantic Memory
Knowledge and fact storage:

```python
class SemanticMemory:
    def __init__(self):
        self.facts = {}  # fact_key -> fact_data
        self.relationships = {}  # entity -> related_entities

    def add_fact(self, key: str, fact: Dict, confidence: float = 1.0):
        """Add factual knowledge"""
        self.facts[key] = {
            'data': fact,
            'confidence': confidence,
            'last_updated': time.time(),
            'source': 'learned'
        }

    def query_facts(self, query: str) -> List[Dict]:
        """Query stored facts using semantic search"""
        # Use embeddings for semantic similarity
        query_embedding = self.embed_text(query)

        candidates = []
        for key, fact in self.facts.items():
            fact_embedding = self.embed_text(str(fact['data']))
            similarity = self.cosine_similarity(query_embedding, fact_embedding)
            if similarity > 0.7:  # Similarity threshold
                candidates.append((similarity, fact))

        return sorted(candidates, key=lambda x: x[0], reverse=True)
```

## Response Caching Strategy

### Intelligent Caching System

#### Semantic Caching
Cache responses based on semantic similarity:

```python
import redis
from sentence_transformers import SentenceTransformer

class SemanticCache:
    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)
        self.encoder = SentenceTransformer('all-MiniLM-L6-v2')
        self.similarity_threshold = 0.85

    async def get_cached_response(self, prompt: str, context: Dict) -> Optional[str]:
        """Get cached response for similar prompt"""
        prompt_embedding = self.encoder.encode([prompt])[0]

        # Search for similar cached prompts
        cached_keys = self.redis.keys('llm_cache:*')
        best_match = None
        best_similarity = 0

        for key in cached_keys:
            cached_data = json.loads(self.redis.get(key))
            cached_embedding = np.array(cached_data['embedding'])

            similarity = self.cosine_similarity(prompt_embedding, cached_embedding)
            if similarity > best_similarity and similarity > self.similarity_threshold:
                best_similarity = similarity
                best_match = cached_data['response']

        return best_match

    async def cache_response(self, prompt: str, response: str, context: Dict, ttl: int = 3600):
        """Cache response with embedding"""
        prompt_embedding = self.encoder.encode([prompt])[0]

        cache_data = {
            'prompt': prompt,
            'response': response,
            'embedding': prompt_embedding.tolist(),
            'context_hash': self.hash_context(context),
            'timestamp': time.time()
        }

        cache_key = f'llm_cache:{hash(prompt)}'
        self.redis.setex(cache_key, ttl, json.dumps(cache_data))
```

#### Cache Invalidation
Smart cache invalidation based on context changes:

```python
class CacheInvalidator:
    def __init__(self, cache: SemanticCache):
        self.cache = cache
        self.context_hashes = {}

    def invalidate_on_context_change(self, context_type: str, new_context: Dict):
        """Invalidate cache when context changes significantly"""
        new_hash = self.hash_context(new_context)

        if context_type in self.context_hashes:
            old_hash = self.context_hashes[context_type]
            if old_hash != new_hash:
                self._invalidate_related_cache(context_type)

        self.context_hashes[context_type] = new_hash
```

### Multi-Level Caching

#### Memory Cache
Fast in-memory caching for recent responses:

```python
from cachetools import TTLCache

class MemoryCache:
    def __init__(self, max_size: int = 1000, ttl: int = 300):
        self.cache = TTLCache(maxsize=max_size, ttl=ttl)

    def get(self, key: str) -> Optional[str]:
        return self.cache.get(key)

    def set(self, key: str, value: str):
        self.cache[key] = value
```

#### Distributed Cache
Redis-based distributed caching for multi-server deployments:

```python
class DistributedCache:
    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)
        self.local_cache = MemoryCache()

    async def get(self, key: str) -> Optional[str]:
        # Check local cache first
        value = self.local_cache.get(key)
        if value:
            return value

        # Check distributed cache
        value = self.redis.get(key)
        if value:
            # Update local cache
            self.local_cache.set(key, value)
            return value

        return None
```

## AI Character System

### Personality-Driven NPC Architecture

#### Personality Framework
Comprehensive personality modeling:

```python
class PersonalityTraits:
    """Big Five personality traits plus game-specific traits"""

    def __init__(self):
        # Big Five traits (0-1 scale)
        self.openness = 0.7        # Openness to experience
        self.conscientiousness = 0.5 # Conscientiousness
        self.extraversion = 0.8    # Extraversion
        self.agreeableness = 0.6   # Agreeableness
        self.neuroticism = 0.3     # Neuroticism

        # Game-specific traits
        self.aggression = 0.4      # Combat aggression
        self.loyalty = 0.9         # Loyalty to factions/groups
        self.intelligence = 0.7    # Problem-solving ability
        self.creativity = 0.6      # Creative thinking
        self.emotional_range = 0.8 # Emotional expressiveness

    def get_trait_vector(self) -> List[float]:
        """Get personality as vector for ML processing"""
        return [
            self.openness, self.conscientiousness, self.extraversion,
            self.agreeableness, self.neuroticism, self.aggression,
            self.loyalty, self.intelligence, self.creativity,
            self.emotional_range
        ]
```

#### Dynamic Personality Evolution
Personality changes based on experiences:

```python
class PersonalityEvolution:
    def update_personality(self, personality: PersonalityTraits,
                          experience: Dict, intensity: float):
        """Update personality based on experience"""
        # Positive experiences increase positive traits
        if experience['type'] == 'success':
            personality.self_efficacy += intensity * 0.1
            personality.extraversion += intensity * 0.05

        # Negative experiences increase defensive traits
        elif experience['type'] == 'failure':
            personality.neuroticism += intensity * 0.1
            personality.aggression += intensity * 0.05

        # Clamp values to 0-1 range
        self._clamp_personality(personality)
```

### Memory and Relationship System

#### Relationship Tracking
Dynamic NPC-player relationships:

```python
class Relationship:
    def __init__(self, target_id: str):
        self.target_id = target_id
        self.trust = 0.5          # -1 to 1 scale
        self.affection = 0.0      # -1 to 1 scale
        self.respect = 0.0        # -1 to 1 scale
        self.fear = 0.0           # -1 to 1 scale
        self.shared_experiences = []
        self.last_interaction = None
        self.interaction_count = 0

    def update_relationship(self, interaction: Dict):
        """Update relationship based on interaction"""
        # Analyze interaction type and outcome
        interaction_type = interaction['type']
        outcome = interaction.get('outcome', 'neutral')

        # Update appropriate relationship dimensions
        if interaction_type == 'help':
            self.trust += 0.1
            self.affection += 0.05
        elif interaction_type == 'betrayal':
            self.trust -= 0.3
            self.affection -= 0.2

        # Record interaction
        self.shared_experiences.append(interaction)
        self.last_interaction = time.time()
        self.interaction_count += 1
```

#### Knowledge Base Integration
NPC knowledge management:

```python
class NPCKnowledgeBase:
    def __init__(self):
        self.facts = {}           # Known facts
        self.skills = {}          # Known skills/abilities
        self.relationships = {}   # Known relationships
        self.locations = {}       # Known locations
        self.events = []          # Known events

    def learn_fact(self, fact: Dict, source: str, confidence: float):
        """Learn new fact with provenance"""
        fact_key = self._generate_fact_key(fact)

        self.facts[fact_key] = {
            'content': fact,
            'source': source,
            'confidence': confidence,
            'learned_at': time.time(),
            'last_accessed': time.time()
        }

    def query_knowledge(self, query: Dict) -> List[Dict]:
        """Query NPC knowledge base"""
        # Search facts, relationships, locations, etc.
        results = []

        # Fact search
        fact_results = self._search_facts(query)
        results.extend(fact_results)

        # Relationship search
        if 'person' in query:
            relationship_results = self._search_relationships(query['person'])
            results.extend(relationship_results)

        return sorted(results, key=lambda x: x.get('relevance', 0), reverse=True)
```

## Worldbuilding AI Integration

### Procedural Content Generation

#### Content Generation Workflows
Automated content creation pipelines:

```python
class ContentGenerator:
    async def generate_room(self, theme: str, connections: List[str],
                           existing_rooms: List[Dict]) -> Dict:
        """Generate new room with AI assistance"""

        # Build context from existing rooms
        context = self._build_room_context(existing_rooms, connections)

        # Generate room description
        description_prompt = self.template_manager.render_template(
            'room_description.j2',
            theme=theme,
            connections=connections,
            context=context
        )

        description = await self.llm_manager.generate_response(
            description_prompt,
            provider='claude',
            temperature=0.8
        )

        # Generate room properties
        properties = await self._generate_room_properties(description, theme)

        return {
            'name': properties['name'],
            'description': description,
            'exits': properties['exits'],
            'objects': properties['objects'],
            'atmosphere': properties['atmosphere']
        }
```

#### Consistency Checking
Ensure generated content fits the world:

```python
class ConsistencyChecker:
    async def check_consistency(self, new_content: Dict, world_state: Dict) -> Dict:
        """Check if new content is consistent with existing world"""

        # Analyze existing lore and style
        world_analysis = await self._analyze_world_style(world_state)

        # Check consistency with LLM
        consistency_prompt = self.template_manager.render_template(
            'consistency_check.j2',
            new_content=new_content,
            world_analysis=world_analysis
        )

        consistency_result = await self.llm_manager.generate_response(
            consistency_prompt,
            provider='gpt-4',
            temperature=0.2  # Low temperature for factual checking
        )

        return self._parse_consistency_result(consistency_result)
```

### Collaborative Building Tools

#### Content Approval Workflow
Review and approval system for AI-generated content:

```python
class ContentApprovalWorkflow:
    def __init__(self):
        self.pending_content = {}  # content_id -> content_data
        self.reviewers = {}        # content_id -> [reviewer_ids]
        self.approvals = {}        # content_id -> approval_status

    async def submit_for_review(self, content: Dict, submitter_id: str) -> str:
        """Submit AI-generated content for review"""
        content_id = self._generate_content_id()

        self.pending_content[content_id] = {
            'content': content,
            'submitter': submitter_id,
            'submitted_at': time.time(),
            'status': 'pending',
            'reviews': []
        }

        # Auto-assign reviewers based on content type and expertise
        reviewers = await self._assign_reviewers(content, submitter_id)
        self.reviewers[content_id] = reviewers

        # Notify reviewers
        await self._notify_reviewers(content_id, reviewers)

        return content_id

    async def review_content(self, content_id: str, reviewer_id: str,
                           decision: str, comments: str = None):
        """Review submitted content"""
        if content_id not in self.pending_content:
            raise ValueError(f"Content {content_id} not found")

        review = {
            'reviewer': reviewer_id,
            'decision': decision,  # 'approve', 'reject', 'revise'
            'comments': comments,
            'reviewed_at': time.time()
        }

        self.pending_content[content_id]['reviews'].append(review)

        # Check if all reviewers have responded
        if self._all_reviews_complete(content_id):
            await self._finalize_review(content_id)
```

### Content Versioning and Tracking

#### Version Control System
Track changes and versions of AI-generated content:

```python
class ContentVersionControl:
    def __init__(self):
        self.content_versions = {}  # content_id -> [versions]
        self.current_versions = {}  # content_id -> current_version

    def create_version(self, content_id: str, content: Dict,
                      author: str, message: str) -> str:
        """Create new version of content"""
        version_id = self._generate_version_id()

        version = {
            'id': version_id,
            'content': content,
            'author': author,
            'message': message,
            'timestamp': time.time(),
            'parent_version': self.current_versions.get(content_id)
        }

        if content_id not in self.content_versions:
            self.content_versions[content_id] = []

        self.content_versions[content_id].append(version)
        self.current_versions[content_id] = version_id

        return version_id

    def get_version_history(self, content_id: str) -> List[Dict]:
        """Get version history for content"""
        return self.content_versions.get(content_id, [])

    def revert_to_version(self, content_id: str, version_id: str):
        """Revert content to specific version"""
        versions = self.content_versions.get(content_id, [])
        target_version = next((v for v in versions if v['id'] == version_id), None)

        if target_version:
            # Update current version pointer
            self.current_versions[content_id] = version_id
            return target_version['content']

        raise ValueError(f"Version {version_id} not found")
```

This comprehensive architecture provides the foundation for powerful AI integration in Evennia, enabling dynamic content generation, intelligent NPC interactions, and collaborative worldbuilding tools.