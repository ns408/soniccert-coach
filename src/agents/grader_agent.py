"""
Grader Agent - Evaluates answer correctness via local comparison.
No Bedrock call is made here; detailed explanations are handled on-demand
by ExplainAgent when the user asks for them.
"""

from typing import Dict, Any
from .base import Agent
from src.config import config
from src.logger import get_logger


class GraderAgent(Agent):
    """Evaluates quiz answers and returns a concise correct/wrong result."""

    def __init__(self, bedrock_client=None):
        super().__init__(config.model_lite, bedrock_client)
        self.logger = get_logger("GraderAgent")

    def invoke(self, task: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke grader agent with a task.

        Args:
            task: {'type': 'grade_answer', 'question', 'user_answer', 'correct_answer', 'topic'}

        Returns:
            {'correct': bool, 'user_answer': str}
        """
        task_type = task.get('type')
        self.logger.info("Invoking grader task", task_type=task_type)

        try:
            if task_type == 'grade_answer':
                result = self.grade_answer(
                    user_answer=task['user_answer'],
                    correct_answer=task['correct_answer'],
                    topic=task.get('topic', ''),
                )
            else:
                raise ValueError(f"Unknown task type: {task_type}")

            self.logger.info("Grader task completed", task_type=task_type,
                             correct=result['correct'])
            return result
        except Exception as e:
            self.logger.error("Grader task failed", task_type=task_type, error=str(e))
            raise

    def grade_answer(self, user_answer: str, correct_answer: str,
                     topic: str = '') -> Dict[str, Any]:
        """
        Determine whether the user's answer is correct.

        Correctness is a simple string comparison — no Bedrock call.
        Detailed explanations are deferred to ExplainAgent on user request.

        Args:
            user_answer: The letter the user chose (e.g. 'A')
            correct_answer: The correct letter (e.g. 'C')
            topic: Topic label (used for logging only)

        Returns:
            {'correct': bool, 'user_answer': str}
        """
        is_correct = user_answer.strip().upper() == correct_answer.strip().upper()
        self.logger.info("Answer graded", topic=topic, is_correct=is_correct)
        return {
            'correct': is_correct,
            'user_answer': user_answer,
        }
