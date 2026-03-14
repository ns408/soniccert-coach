"""
Tutor Agent - Specialized in generating educational content
Uses Amazon Nova Pro for content generation
"""

from typing import Dict, Any
from .base import Agent
from src.logger import get_logger


class TutorAgent(Agent):
    """Specialized agent for generating quiz questions and explanations"""
    
    def __init__(self, bedrock_client=None):
        # Use Nova Pro for content generation
        super().__init__("us.amazon.nova-pro-v1:0", bedrock_client)
        self.logger = get_logger("TutorAgent")
    
    def invoke(self, task: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Invoke tutor agent with a task
        
        Args:
            task: Task specification with 'type' and parameters
            context: Optional context (tutoring engine, memory, etc.)
            
        Returns:
            Result with generated content
        """
        task_type = task.get('type')
        self.logger.info("Invoking tutor task", task_type=task_type)
        
        try:
            if task_type == 'generate_quiz':
                result = self.generate_quiz(
                    topic=task['topic'],
                    difficulty=task.get('difficulty', 'Medium'),
                    num_questions=task.get('num_questions', 5)
                )
            elif task_type == 'explain_concept':
                result = self.explain_concept(task['concept'])
            else:
                raise ValueError(f"Unknown task type: {task_type}")
            
            self.logger.info("Tutor task completed successfully", task_type=task_type)
            return result
        except Exception as e:
            self.logger.error("Tutor task failed", task_type=task_type, error=str(e))
            raise
    
    def generate_quiz(self, topic: str, difficulty: str = 'Medium', num_questions: int = 5) -> Dict[str, Any]:
        """
        Generate quiz questions on a topic
        
        Args:
            topic: Topic to generate questions about
            difficulty: Difficulty level (Easy, Medium, Hard)
            num_questions: Number of questions to generate
            
        Returns:
            Dict with 'questions' and 'answers'
        """
        self.logger.info("Generating quiz", topic=topic, difficulty=difficulty, 
                        num_questions=num_questions)
        
        system_prompt = """You are an expert tutor for the AWS Certified AI Practitioner exam.
Generate high-quality multiple-choice questions that match the exam format and difficulty."""
        
        user_message = f"""Generate {num_questions} multiple-choice questions about: {topic}

Difficulty level: {difficulty}
Exam: AWS Certified AI Practitioner (AIF-C01)

Requirements:
- Each question should have 4 options (A, B, C, D)
- Only one correct answer per question
- Include realistic distractors
- Focus on practical scenarios
- Match exam difficulty level

Format each question as:
Q[number]: [question text]
A) [option]
B) [option]
C) [option]
D) [option]

After all questions, provide:
ANSWERS: [comma-separated correct letters, e.g., "A, C, B, D, A"]
"""
        
        try:
            response = self._call_bedrock(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=0.7,
                max_tokens=2000
            )
            
            self.logger.info("Quiz generated successfully", topic=topic, 
                            response_length=len(response))
            
            return {
                'content': response,
                'topic': topic,
                'difficulty': difficulty,
                'num_questions': num_questions
            }
        except Exception as e:
            self.logger.error("Failed to generate quiz", topic=topic, error=str(e))
            raise
    
    def explain_concept(self, concept: str) -> Dict[str, Any]:
        """
        Explain an AWS AI certification concept
        
        Args:
            concept: Concept to explain
            
        Returns:
            Dict with 'explanation'
        """
        self.logger.info("Explaining concept", concept=concept)
        
        system_prompt = """You are an expert tutor for the AWS Certified AI Practitioner exam.
Explain concepts clearly and concisely with practical examples."""
        
        user_message = f"""Explain this AWS AI certification concept: {concept}

Requirements:
- Use simple language
- Include a practical example
- Relate to AWS services when relevant
- Keep concise and focused
- Be conversational and engaging

Focus on helping someone prepare for the AWS Certified AI Practitioner exam.
"""
        
        try:
            response = self._call_bedrock(
                system_prompt=system_prompt,
                user_message=user_message,
                temperature=0.7,
                max_tokens=1000
            )
            
            self.logger.info("Concept explained successfully", concept=concept,
                            response_length=len(response))
            
            return {
                'explanation': response,
                'concept': concept
            }
        except Exception as e:
            self.logger.error("Failed to explain concept", concept=concept, error=str(e))
            raise
