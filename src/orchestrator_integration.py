"""
Integration layer between OrchestratorAgent and TutoringEngine
Coordinates multi-agent system for tutoring sessions
"""

from typing import Dict, Any, Optional
from src.agents.orchestrator_agent import OrchestratorAgent
from src.agents.tutor_agent import TutorAgent
from src.agents.grader_agent import GraderAgent
from src.agents.memory_agent import MemoryAgent
from src.tutoring import TutoringEngine
from src.logger import get_logger


class OrchestratorIntegration:
    """
    Integration layer that coordinates the multi-agent system
    with the tutoring engine for end-to-end tutoring sessions
    """
    
    def __init__(self, memory_manager, bedrock_client=None):
        """
        Initialize integration layer with all agents
        
        Args:
            memory_manager: Memory manager for persistence
            bedrock_client: Optional boto3 Bedrock client (will create if not provided)
        """
        self.logger = get_logger("OrchestratorIntegration")
        self.logger.info("Initializing OrchestratorIntegration")
        
        # Initialize agents
        self.tutor = TutorAgent(bedrock_client)
        self.grader = GraderAgent(bedrock_client)
        self.memory = MemoryAgent(memory_manager)
        self.orchestrator = OrchestratorAgent(bedrock_client)
        
        # Initialize tutoring engine
        self.tutoring_engine = TutoringEngine(memory_manager)
        self.memory_manager = memory_manager
        
        # Register tools with orchestrator
        self._register_tools()
        
        # Session state
        self.current_session = None
        self.session_active = False
        
        self.logger.info("OrchestratorIntegration initialized successfully")
    
    def _register_tools(self) -> None:
        """Register all agent tools with orchestrator"""
        self.logger.info("Registering tools with orchestrator")
        self.orchestrator.register_tool('generate_quiz', self._generate_quiz_tool)
        self.orchestrator.register_tool('grade_answer', self._grade_answer_tool)
        self.orchestrator.register_tool('get_weak_areas', self._get_weak_areas_tool)
        self.orchestrator.register_tool('get_progress', self._get_progress_tool)
        self.logger.debug("All tools registered successfully")
    
    def _generate_quiz_tool(self, topic: str, difficulty: str = 'Medium', 
                           num_questions: int = 5) -> Dict[str, Any]:
        """
        Tool: Generate quiz questions on a topic
        
        Args:
            topic: Topic to generate quiz on
            difficulty: Difficulty level (Easy, Medium, Hard)
            num_questions: Number of questions to generate
            
        Returns:
            Quiz content with questions and answers
        """
        self.logger.info("Executing generate_quiz tool", topic=topic, 
                        difficulty=difficulty, num_questions=num_questions)
        
        task = {
            'type': 'generate_quiz',
            'topic': topic,
            'difficulty': difficulty,
            'num_questions': num_questions
        }
        result = self.tutor.invoke(task)
        
        self.logger.debug("generate_quiz tool completed successfully")
        return result
    
    def _grade_answer_tool(self, question: str, user_answer: str, 
                          correct_answer: str, topic: str) -> Dict[str, Any]:
        """
        Tool: Grade a user's answer
        
        Args:
            question: The quiz question
            user_answer: User's answer
            correct_answer: Correct answer
            topic: Topic of the question
            
        Returns:
            Grading result with feedback
        """
        self.logger.info("Executing grade_answer tool", topic=topic)
        
        task = {
            'type': 'grade_answer',
            'question': question,
            'user_answer': user_answer,
            'correct_answer': correct_answer,
            'topic': topic
        }
        result = self.grader.invoke(task)
        
        # Record result in memory
        if result.get('correct'):
            self.memory_manager.memory['correct_answers'] += 1
            self.logger.debug("Correct answer recorded")
        self.memory_manager.memory['total_questions'] += 1
        
        # Update weak areas
        if not result.get('correct'):
            weak_areas = self.memory_manager.memory.get('weak_areas', {})
            weak_areas[topic] = weak_areas.get(topic, 0) + 1
            self.memory_manager.memory['weak_areas'] = weak_areas
            self.logger.debug("Weak area updated", topic=topic)
        
        self.memory_manager.save()
        self.logger.debug("grade_answer tool completed successfully")
        return result
    
    def _get_weak_areas_tool(self) -> Dict[str, Any]:
        """
        Tool: Get user's weak areas
        
        Returns:
            List of weak areas sorted by error count
        """
        self.logger.debug("Executing get_weak_areas tool")
        task = {'type': 'get_weak_areas'}
        result = self.memory.invoke(task)
        self.logger.debug("get_weak_areas tool completed")
        return result
    
    def _get_progress_tool(self) -> Dict[str, Any]:
        """
        Tool: Get user's progress summary
        
        Returns:
            Progress summary with statistics
        """
        self.logger.debug("Executing get_progress tool")
        task = {'type': 'get_progress'}
        result = self.memory.invoke(task)
        self.logger.debug("get_progress tool completed")
        return result
    
    def start_session(self, user_level: str = 'Beginner', 
                     topic: Optional[str] = None) -> Dict[str, Any]:
        """
        Start a new tutoring session
        
        Args:
            user_level: User's proficiency level (Beginner, Intermediate, Advanced)
            topic: Optional specific topic to focus on
            
        Returns:
            Session initialization result
        """
        self.logger.info("Starting new session", user_level=user_level, topic=topic)
        
        if self.session_active:
            self.logger.warning("Session already active, cannot start new session")
            return {'error': 'Session already active'}
        
        # Select topic if not provided
        if not topic:
            topic = self.tutoring_engine.select_quiz_topic()
            self.logger.debug("Topic selected automatically", topic=topic)
        
        # Initialize session state
        self.current_session = {
            'user_level': user_level,
            'topic': topic,
            'questions': [],
            'answers': [],
            'started_at': None
        }
        self.session_active = True
        
        # Increment session counter
        self.memory_manager.memory['sessions'] += 1
        self.memory_manager.save()
        
        self.logger.info("Session state initialized", 
                        user_level=user_level, topic=topic)
        
        # Start orchestrator session
        try:
            result = self.orchestrator.invoke({
                'type': 'orchestrate_session',
                'user_level': user_level,
                'topic': topic
            })
            
            self.logger.info("Session started successfully")
            
            return {
                'status': 'session_started',
                'user_level': user_level,
                'topic': topic,
                'orchestrator_response': result
            }
        except Exception as e:
            self.logger.error("Failed to start session", error=str(e))
            self.session_active = False
            raise
    
    def process_user_input(self, user_input: str) -> Dict[str, Any]:
        """
        Process user input during a session
        
        Args:
            user_input: User's message or answer
            
        Returns:
            Orchestrator response with next action
        """
        self.logger.info("Processing user input", input_length=len(user_input))
        
        if not self.session_active:
            self.logger.warning("No active session, cannot process input")
            return {'error': 'No active session'}
        
        try:
            # Process through orchestrator
            result = self.orchestrator.invoke({
                'type': 'process_user_input',
                'user_input': user_input
            })
            
            # Store in session
            self.current_session['answers'].append({
                'input': user_input,
                'response': result
            })
            
            self.logger.info("User input processed successfully", 
                            response_type=result.get('type'))
            
            return result
        except Exception as e:
            self.logger.error("Failed to process user input", error=str(e))
            raise
    
    def end_session(self) -> Dict[str, Any]:
        """
        End the current tutoring session
        
        Returns:
            Session summary
        """
        self.logger.info("Ending session")
        
        if not self.session_active:
            self.logger.warning("No active session to end")
            return {'error': 'No active session'}
        
        try:
            # Get final progress
            progress = self._get_progress_tool()
            
            # Reset session state
            session_summary = {
                'status': 'session_ended',
                'topic': self.current_session['topic'],
                'answers_count': len(self.current_session['answers']),
                'progress': progress
            }
            
            self.logger.info("Session ended", 
                            topic=self.current_session['topic'],
                            answers_count=len(self.current_session['answers']))
            
            self.current_session = None
            self.session_active = False
            self.orchestrator.reset_conversation()
            
            return session_summary
        except Exception as e:
            self.logger.error("Failed to end session", error=str(e))
            raise
    
    def get_session_state(self) -> Dict[str, Any]:
        """
        Get current session state
        
        Returns:
            Current session information
        """
        self.logger.debug("Retrieving session state")
        
        if not self.session_active:
            return {'status': 'no_active_session'}
        
        state = {
            'status': 'active',
            'session': self.current_session,
            'conversation_history_length': len(self.orchestrator.conversation_history)
        }
        
        self.logger.debug("Session state retrieved", 
                         conversation_length=state['conversation_history_length'])
        return state
    
    def get_progress_summary(self) -> Dict[str, Any]:
        """
        Get user's overall progress summary
        
        Returns:
            Progress summary with statistics
        """
        self.logger.debug("Retrieving progress summary")
        return self.tutoring_engine.get_progress_summary()
    
    def get_weak_areas(self) -> list:
        """
        Get user's weak areas
        
        Returns:
            List of weak areas sorted by error count
        """
        self.logger.debug("Retrieving weak areas")
        return self.tutoring_engine.get_weak_topics()
