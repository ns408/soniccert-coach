"""
Simple caching layer for SonicCert Coach
Caches quiz questions and explanations to reduce Bedrock API calls
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta


class ResponseCache:
    """Caches Bedrock responses to reduce API calls and costs"""
    
    def __init__(self, cache_dir=None, ttl_days=7):
        """
        Initialize cache
        
        Args:
            cache_dir: Directory for cache files (default: ~/.soniccerts/cache/)
            ttl_days: Time-to-live for cached items in days
        """
        if cache_dir is None:
            cache_dir = Path.home() / ".soniccerts" / "cache"
        
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(days=ttl_days)
        self.cache_file = self.cache_dir / "responses.json"
        self.cache = self._load_cache()
    
    def _load_cache(self):
        """Load cache from disk"""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_cache(self):
        """Save cache to disk"""
        with open(self.cache_file, 'w') as f:
            json.dump(self.cache, indent=2, fp=f)
    
    def _make_key(self, prompt, model_id):
        """Generate cache key from prompt and model"""
        content = f"{model_id}:{prompt}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def _is_expired(self, timestamp):
        """Check if cache entry is expired"""
        cached_time = datetime.fromisoformat(timestamp)
        return datetime.now() - cached_time > self.ttl
    
    def get(self, prompt, model_id):
        """
        Get cached response if available and not expired
        
        Args:
            prompt: The prompt text
            model_id: Model identifier
            
        Returns:
            Cached response or None
        """
        key = self._make_key(prompt, model_id)
        
        if key in self.cache:
            entry = self.cache[key]
            if not self._is_expired(entry['timestamp']):
                entry['hits'] = entry.get('hits', 0) + 1
                self._save_cache()
                return entry['response']
            else:
                # Remove expired entry
                del self.cache[key]
                self._save_cache()
        
        return None
    
    def set(self, prompt, model_id, response):
        """
        Cache a response
        
        Args:
            prompt: The prompt text
            model_id: Model identifier
            response: Response to cache
        """
        key = self._make_key(prompt, model_id)
        
        self.cache[key] = {
            'prompt': prompt[:100],  # Store truncated prompt for reference
            'response': response,
            'timestamp': datetime.now().isoformat(),
            'hits': 0
        }
        
        self._save_cache()
    
    def clear(self):
        """Clear all cached responses"""
        self.cache = {}
        self._save_cache()
    
    def stats(self):
        """Get cache statistics"""
        total = len(self.cache)
        expired = sum(1 for e in self.cache.values() if self._is_expired(e['timestamp']))
        hits = sum(e.get('hits', 0) for e in self.cache.values())
        
        return {
            'total_entries': total,
            'expired_entries': expired,
            'active_entries': total - expired,
            'total_hits': hits
        }
    
    def cleanup(self):
        """Remove expired entries"""
        expired_keys = [
            k for k, v in self.cache.items()
            if self._is_expired(v['timestamp'])
        ]
        
        for key in expired_keys:
            del self.cache[key]
        
        self._save_cache()
        return len(expired_keys)


def should_cache(prompt):
    """
    Determine if a prompt should be cached
    
    Cacheable:
    - Quiz generation (same topic = same questions)
    - Concept explanations (same concept = same explanation)
    
    Not cacheable:
    - Grading (user-specific)
    - Progress queries (user-specific)
    - General conversation (context-dependent)
    """
    prompt_lower = prompt.lower()
    
    # Cache quiz generation
    if 'generate' in prompt_lower and 'question' in prompt_lower:
        return True
    
    # Cache explanations
    if 'explain' in prompt_lower:
        return True
    
    # Don't cache grading, progress, or conversation
    if any(word in prompt_lower for word in ['grade', 'progress', 'correct', 'incorrect']):
        return False
    
    return False


class MemoryManager:
    """Manages user progress and session memory"""
    
    def __init__(self, memory_file=None):
        """
        Initialize memory manager
        
        Args:
            memory_file: Path to memory file (default: ~/.soniccerts/memory.json)
        """
        if memory_file is None:
            memory_file = Path.home() / ".soniccerts" / "memory.json"
        
        self.memory_file = Path(memory_file)
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize memory structure
        self.memory = self._load_memory()
    
    def _load_memory(self):
        """Load memory from disk or create new"""
        if self.memory_file.exists():
            try:
                with open(self.memory_file, 'r') as f:
                    return json.load(f)
            except:
                return self._default_memory()
        return self._default_memory()
    
    def _default_memory(self):
        """Create default memory structure"""
        return {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
    
    def save(self):
        """Save memory to disk"""
        with open(self.memory_file, 'w') as f:
            json.dump(self.memory, f, indent=2)
    
    def reset(self):
        """Reset all memory"""
        self.memory = self._default_memory()
        self.save()
    
    def seed_demo_data(self):
        """Seed memory with realistic demo data for demonstrations"""
        self.memory = {
            'sessions': 5,
            'total_questions': 25,
            'correct_answers': 18,
            'weak_areas': {
                'Bedrock Guardrails': 3,
                'RAG patterns': 2,
                'Model evaluation metrics': 2,
                'Fine-tuning': 1
            },
            'topics_covered': [
                'Amazon Bedrock features',
                'Prompt engineering',
                'Foundation models',
                'Bedrock Guardrails',
                'RAG patterns'
            ],
            'quiz_history': [
                {
                    'date': '2026-03-13T10:00:00',
                    'topic': 'Amazon Bedrock features',
                    'correct': 4,
                    'total': 5,
                    'accuracy': 80.0
                },
                {
                    'date': '2026-03-13T14:00:00',
                    'topic': 'Bedrock Guardrails',
                    'correct': 2,
                    'total': 5,
                    'accuracy': 40.0
                }
            ]
        }
        self.save()

    def get_stats(self):
        """Get memory statistics"""
        total = self.memory.get('total_questions', 0)
        correct = self.memory.get('correct_answers', 0)
        accuracy = (correct / total * 100) if total > 0 else 0
        
        return {
            'sessions': self.memory.get('sessions', 0),
            'total_questions': total,
            'correct_answers': correct,
            'accuracy': accuracy,
            'topics_covered': len(self.memory.get('topics_covered', [])),
            'weak_areas': len(self.memory.get('weak_areas', {}))
        }
