"""
ExplainAgent — on-demand concept explanation for certification exams.
Uses Nova Pro for detailed, exam-specific explanations.
"""

from src.agents.base import Agent
from src.config import config
from src.logger import get_logger


class ExplainAgent(Agent):
    """Explains certification concepts with exam-specific context."""

    def __init__(self, bedrock_client=None):
        super().__init__(config.model_lite, bedrock_client)
        self.logger = get_logger("ExplainAgent")

    def invoke(self, task: dict, context=None) -> dict:
        """
        Explain a concept for a specific exam.

        Args:
            task: {
                'type': 'explain_concept',
                'concept': str,
                'exam_name': str,
                'exam_code': str,
                'context': str  (optional)
            }

        Returns:
            {'explanation': str, 'exam_code': str}
        """
        concept = task.get('concept', '')
        exam_name = task.get('exam_name', 'AWS certification')
        exam_code = task.get('exam_code', '')
        ctx = task.get('context', '')

        self.logger.info("Explaining concept", concept=concept, exam_code=exam_code)

        prompt = self._build_prompt(concept, exam_name, exam_code, ctx)
        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.5, "maxTokens": 800},
        )
        text = response['output']['message']['content'][0]['text']
        return {'explanation': text, 'exam_code': exam_code}

    def _build_prompt(self, concept: str, exam_name: str, exam_code: str, context: str) -> str:
        ctx_line = f"\nContext: {context}" if context else ""
        return (
            f"You are a certification coach for {exam_name} ({exam_code}).{ctx_line}\n\n"
            f"Explain '{concept}' clearly and concisely:\n"
            f"1. What it is (1-2 sentences)\n"
            f"2. Why it matters for {exam_code} (1-2 sentences)\n"
            f"3. A concrete AWS example or scenario\n"
            f"4. Common exam trap or misconception to watch for\n\n"
            f"Keep it under 200 words. No markdown headers."
        )
