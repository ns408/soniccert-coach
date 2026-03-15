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

        prompt = (
            f"A student studying for {exam_code} is stuck on this question:\n\n"
            f"{question}\n\n"
            f"Topic: {topic}\n\n"
            f"Give a helpful hint that points them toward the answer WITHOUT revealing it. "
            f"Suggest a relevant AWS concept, a property to consider, or an elimination strategy. "
            f"Maximum 3 sentences."
        )

        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.4, "maxTokens": 200},
        )
        text = response['output']['message']['content'][0]['text']
        return {'hint': text}
