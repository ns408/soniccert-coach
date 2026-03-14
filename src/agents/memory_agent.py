"""
Memory Agent - Manages persistent state and progress tracking
Pure Python logic, no LLM needed
"""

from typing import Dict, Any, List, Tuple
from src.logger import get_logger


class MemoryAgent:
    """Manages persistent state and progress tracking (no LLM)"""
    
    def __init__(self, memory_manager):
        """
        Initialize memory agent
        
        Args:
            memory_manager: MemoryManager instance for persistence
        """
        self.memory = memory_manager
        self.logger = get_logger("MemoryAgent")
    
    def invoke(self, task: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke memory agent with a task
        
        Args:
            task: Task specification with 'type' and parameters
            context: Optional context
            
        Returns:
            Result with requested data
        """
        task_type = task.get('type')
        self.logger.info("Invoking memory task", task_type=task_type)
        
        try:
            if task_type == 'get_weak_areas':
                result = {'weak_areas': self.get_weak_areas()}
            elif task_type == 'get_progress':
                result = {'progress': self.get_progress_summary()}
            elif task_type == 'record_quiz_result':
                self.record_quiz_result(
                    topic=task['topic'],
                    correct=task['correct'],
                    total=task['total']
                )
                result = {'status': 'recorded'}
            elif task_type == 'get_topics_list':
                result = {'topics': self.get_topics_list()}
            else:
                raise ValueError(f"Unknown task type: {task_type}")
            
            self.logger.info("Memory task completed successfully", task_type=task_type)
            return result
        except Exception as e:
            self.logger.error("Memory task failed", task_type=task_type, error=str(e))
            raise
    
    def get_weak_areas(self) -> List[Tuple[str, int]]:
        """
        Get user's weak areas sorted by error count
        
        Returns:
            List of (topic, error_count) tuples
        """
        self.logger.debug("Retrieving weak areas")
        weak_areas = self.memory.memory.get("weak_areas", {})
        result = sorted(weak_areas.items(), key=lambda x: x[1], reverse=True)
        self.logger.info("Weak areas retrieved", count=len(result))
        return result
    
    def get_progress_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive progress summary
        
        Returns:
            Dict with progress statistics
        """
        self.logger.debug("Generating progress summary")
        mem = self.memory.memory
        total = mem.get("total_questions", 0)
        correct = mem.get("correct_answers", 0)
        accuracy = (correct / total * 100) if total > 0 else 0
        
        weak_topics = self.get_weak_areas()[:3]  # Top 3 weak areas
        
        result = {
            'sessions': mem.get('sessions', 0),
            'total_questions': total,
            'correct_answers': correct,
            'accuracy': accuracy,
            'topics_covered': len(mem.get('topics_covered', [])),
            'weak_areas': weak_topics
        }
        
        self.logger.info("Progress summary generated", 
                        total_questions=total,
                        accuracy=f"{accuracy:.1f}%",
                        sessions=result['sessions'])
        return result
    
    def record_quiz_result(self, topic: str, correct: int, total: int):
        """
        Update memory with quiz results
        
        Args:
            topic: Topic that was quizzed
            correct: Number of correct answers
            total: Total number of questions
        """
        from datetime import datetime
        
        self.logger.info("Recording quiz result", topic=topic, 
                        correct=correct, total=total,
                        accuracy=f"{(correct/total*100):.1f}%")
        
        mem = self.memory.memory
        
        # Update totals
        mem["total_questions"] = mem.get("total_questions", 0) + total
        mem["correct_answers"] = mem.get("correct_answers", 0) + correct
        
        # Update weak areas
        if "weak_areas" not in mem:
            mem["weak_areas"] = {}
        
        if topic not in mem["weak_areas"]:
            mem["weak_areas"][topic] = 0
        
        incorrect = total - correct
        if incorrect > 0:
            mem["weak_areas"][topic] += incorrect
            self.logger.debug("Weak area updated", topic=topic, 
                            errors=mem["weak_areas"][topic])
        
        # Add to history
        if "quiz_history" not in mem:
            mem["quiz_history"] = []
        
        mem["quiz_history"].append({
            "date": datetime.now().isoformat(),
            "topic": topic,
            "correct": correct,
            "total": total,
            "accuracy": (correct / total * 100) if total > 0 else 0
        })
        
        # Keep only last 50 quizzes
        mem["quiz_history"] = mem["quiz_history"][-50:]
        
        # Track topics covered
        if "topics_covered" not in mem:
            mem["topics_covered"] = []
        
        if topic not in mem["topics_covered"]:
            mem["topics_covered"].append(topic)
            self.logger.debug("New topic covered", topic=topic)
        
        self.memory.save()
        self.logger.info("Quiz result recorded and saved")
    
    def get_topics_list(self) -> List[str]:
        """
        Get list of all available topics
        
        Returns:
            List of topic names
        """
        # This would typically come from the tutoring engine
        # For now, return empty list (will be populated by orchestrator)
        return []
