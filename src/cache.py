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
    """Manages user progress and session memory, namespaced per exam."""

    def __init__(self, memory_file=None, exam_id="aif-c01"):
        """
        Initialize memory manager.

        Args:
            memory_file: Path to memory file (default: ~/.soniccerts/memory.json)
            exam_id: Active exam context (default: "aif-c01")
        """
        if memory_file is None:
            memory_file = Path.home() / ".soniccerts" / "memory.json"

        self.memory_file = Path(memory_file)
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)
        self.exam_id = exam_id

        # _data is the full backing store; access per-exam data via .memory
        self._data = self._load_memory()

    # ------------------------------------------------------------------
    # Internal load / migrate
    # ------------------------------------------------------------------

    def _load_memory(self):
        """Load memory from disk, migrating v1 flat schema to v2 if needed."""
        if self.memory_file.exists():
            try:
                with open(self.memory_file, 'r') as f:
                    raw = json.load(f)
                if 'schema_version' not in raw:
                    # v1 flat schema — migrate and persist immediately
                    migrated = self._migrate_v1_to_v2(raw)
                    self._data = migrated
                    self.save()
                    try:
                        from src.logger import get_logger
                        get_logger("MemoryManager").info("Migrated memory from v1 to v2 schema")
                    except Exception:
                        pass
                    return migrated
                return raw
            except Exception:
                return self._default_data()
        return self._default_data()

    def _migrate_v1_to_v2(self, old_data: dict) -> dict:
        """Wrap flat v1 data under exams["aif-c01"] with schema_version 2."""
        return {
            "schema_version": 2,
            "exams": {
                "aif-c01": {
                    "sessions": old_data.get("sessions", 0),
                    "total_questions": old_data.get("total_questions", 0),
                    "correct_answers": old_data.get("correct_answers", 0),
                    "weak_areas": old_data.get("weak_areas", {}),
                    "topics_covered": old_data.get("topics_covered", []),
                    "quiz_history": old_data.get("quiz_history", []),
                }
            },
        }

    def _default_data(self) -> dict:
        """Create default v2 data structure."""
        return {"schema_version": 2, "exams": {}}

    def _default_exam_memory(self) -> dict:
        """Default memory slice for a single exam."""
        return {
            "sessions": 0,
            "total_questions": 0,
            "correct_answers": 0,
            "weak_areas": {},
            "topics_covered": [],
            "quiz_history": [],
            "streaks": {},
        }

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def memory(self) -> dict:
        """Active exam's memory slice. Creates default slice if not yet present."""
        return self._data["exams"].setdefault(self.exam_id, self._default_exam_memory())

    def set_exam(self, exam_id: str) -> None:
        """Switch active exam context."""
        self.exam_id = exam_id

    def save(self):
        """Save full backing store to disk."""
        with open(self.memory_file, 'w') as f:
            json.dump(self._data, f, indent=2)

    def reset(self):
        """Reset all memory."""
        self._data = self._default_data()
        self.save()

    def seed_demo_data(self):
        """Seed both exams with realistic demo data for demonstrations."""
        self._data = {
            "schema_version": 2,
            "exams": {
                "aif-c01": {
                    "sessions": 5,
                    "total_questions": 25,
                    "correct_answers": 18,
                    "weak_areas": {
                        "Bedrock Guardrails": 3,
                        "RAG patterns": 2,
                        "Model evaluation metrics": 2,
                        "Fine-tuning": 1,
                    },
                    "topics_covered": [
                        "Amazon Bedrock features",
                        "Prompt engineering",
                        "Foundation models",
                        "Bedrock Guardrails",
                        "RAG patterns",
                    ],
                    "quiz_history": [
                        {
                            "date": "2026-03-13T10:00:00",
                            "topic": "Amazon Bedrock features",
                            "correct": 4,
                            "total": 5,
                            "accuracy": 80.0,
                        },
                        {
                            "date": "2026-03-13T14:00:00",
                            "topic": "Bedrock Guardrails",
                            "correct": 2,
                            "total": 5,
                            "accuracy": 40.0,
                        },
                    ],
                },
                "aip-c01": {
                    "sessions": 2,
                    "total_questions": 10,
                    "correct_answers": 6,
                    "weak_areas": {
                        "RAG evaluation and retrieval quality testing": 2,
                        "Agentic AI solutions and multi-agent systems": 1,
                    },
                    "topics_covered": [
                        "Prompt engineering strategies",
                        "Agentic AI solutions and multi-agent systems",
                        "RAG evaluation and retrieval quality testing",
                    ],
                    "quiz_history": [
                        {
                            "date": "2026-03-14T09:00:00",
                            "topic": "Prompt engineering strategies",
                            "correct": 4,
                            "total": 5,
                            "accuracy": 80.0,
                        },
                    ],
                },
            },
        }
        self.save()

    def get_stats(self) -> dict:
        """Get statistics for the active exam, including exam identity fields."""
        from src.config import SUPPORTED_EXAMS
        mem = self.memory
        total = mem.get("total_questions", 0)
        correct = mem.get("correct_answers", 0)
        exam_cfg = SUPPORTED_EXAMS.get(self.exam_id, {})
        return {
            "exam_id": self.exam_id,
            "exam_code": exam_cfg.get("code", self.exam_id.upper()),
            "exam_display_name": exam_cfg.get("display_name", ""),
            "sessions": mem.get("sessions", 0),
            "total_questions": total,
            "correct_answers": correct,
            "accuracy": (correct / total * 100) if total > 0 else 0,
            "topics_covered": len(mem.get("topics_covered", [])),
            "weak_areas": len(mem.get("weak_areas", {})),
        }
