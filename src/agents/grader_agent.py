"""
Grader Agent - Specialized in evaluating answers and providing feedback
Uses Amazon Nova Pro for evaluation
"""

from typing import Dict, Any
from .base import Agent
from src.logger import get_logger


class GraderAgent(Agent):
    """Specialized agent for grading answers and providing feedback"""
    
    def __init__(self, bedrock_client=None):
        # Use Nova Pro for grading
        super().__init__("us.amazon.nova-pro-v1:0", bedrock_client)
        self.logger = get_logger("GraderAgent")
    
    def invoke(self, task: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke grader agent with a task
        
        Args:
            task: Task specification with 'type' and parameters
            context: Optional context
            
        Returns:
            Result with grading feedback
        """
        task_type = task.get('type')
        self.logger.info("Invoking grader task", task_type=task_type)
        
        try:
            if task_type == 'grade_answer':
                result = self.grade_answer(
                    question=task['question'],
                    user_answer=task['user_answer'],
                    correct_answer=task['correct_answer'],
                    topic=task.get('topic', 'AWS AI Practitioner')
                )
            else:
                raise ValueError(f"Unknown task type: {task_type}")
            
            self.logger.info("Grader task completed successfully", task_type=task_type)
            return result
        except Exception as e:
            self.logger.error("Grader task failed", task_type=task_type, error=str(e))
            raise
    
    def grade_answer(self, question: str, user_answer: str, correct_answer: str, topic: str) -> Dict[str, Any]:
        """
        Grade a user's answer and provide feedback
        
        Args:
            question: The question text
            user_answer: User's answer
            correct_answer: Correct answer
            topic: Topic being tested
            
        Returns:
            Dict with 'correct', 'feedback', and 'explanation'
        """
        self.logger.info("Grading answer", topic=topic, 
                        question_length=len(question),
                        answer_length=len(user_answer))
        
        system_prompt = """You are an expert grader for the AWS Certified AI Practitioner exam.
Provide clear, encouraging feedback that helps students learn."""
        
        user_message = f"""Grade this answer for an AWS AI Practitioner exam question.

Topic: {topic}
Question: {question}
Correct Answer: {correct_answer}
User's Answer: {user_answer}

Provide:
1. Score (Correct/Incorrect)
2. Brief explanation of why the answer is right/wrong
3. Key concept to remember
4. Reference to exam domain if applicable

Be encouraging and educational. If incorrect, explain the correct concept clearly.
Keep response concise and focused.
"""
        
        try:
            response = self._call_bedrock(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=0.3,  # Lower temperature for consistent grading
                max_tokens=500
            )
            
            # Determine if answer is correct
            is_correct = user_answer.strip().upper() == correct_answer.strip().upper()
            
            self.logger.info("Answer graded", topic=topic, is_correct=is_correct,
                            feedback_length=len(response))
            
            return {
                'correct': is_correct,
                'feedback': response,
                'user_answer': user_answer,
                'correct_answer': correct_answer
            }
        except Exception as e:
            self.logger.error("Failed to grade answer", topic=topic, error=str(e))
            raise
