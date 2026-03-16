"""
HintAgent — mid-question hints that scaffold learning without revealing answers.
Uses Nova Lite for fast, concise hints.
"""

from src.agents.base import Agent
from src.config import config
from src.logger import get_logger


class HintAgent(Agent):
    """Provides hints that guide students without giving away answers."""

    def __init__(self, bedrock_client=None):
        super().__init__(config.model_lite, bedrock_client)
        self.logger = get_logger("HintAgent")

    def invoke(self, task: dict, context=None) -> dict:
        """
        Generate a hint for a quiz question.

        Args:
            task: {
                'type': 'get_hint',
                'question': str,
                'topic': str,
                'exam_code': str
            }

        Returns:
            {'hint': str}
        """
        question = task.get('question', '')
        topic = task.get('topic', '')
        exam_code = task.get('exam_code', '')

        self.logger.info("Generating hint", topic=topic, exam_code=exam_code)

        system_prompt = (
            f"You are a certification coach for {exam_code}. "
            "Give helpful hints that scaffold learning without revealing the answer."
        )
        user_message = (
            f"A student is stuck on this question:\n\n"
            f"{question}\n\n"
            f"Topic: {topic}\n\n"
            f"Give a hint that points toward the answer WITHOUT revealing it. "
            f"Suggest a relevant AWS concept, a property to consider, or an elimination strategy. "
            f"Maximum 3 sentences."
        )

        text = self._call_bedrock(
            system_prompt=system_prompt,
            user_message=user_message,
            temperature=0.4,
            max_tokens=200,
        )
        return {'hint': text}
