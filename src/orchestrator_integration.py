"""
Integration layer between OrchestratorAgent and TutoringEngine
Coordinates multi-agent system for tutoring sessions
"""

from typing import Dict, Any, Optional
from src.agents.orchestrator_agent import OrchestratorAgent
from src.agents.tutor_agent import TutorAgent
from src.agents.grader_agent import GraderAgent
from src.agents.memory_agent import MemoryAgent
from src.agents.explain_agent import ExplainAgent
from src.agents.hint_agent import HintAgent
from src.tutoring import TutoringEngine
from src.config import SUPPORTED_EXAMS, validate_exam_id
from src.logger import get_logger


class OrchestratorIntegration:
    """
    Integration layer that coordinates the multi-agent system
    with the tutoring engine for end-to-end tutoring sessions
    """

    def __init__(self, memory_manager, bedrock_client=None, exam_id="aif-c01"):
        """
        Initialize integration layer with all agents.

        Args:
            memory_manager: Memory manager for persistence
            bedrock_client: Optional boto3 Bedrock client (will create if not provided)
            exam_id: Active exam (default: "aif-c01")
        """
        self.logger = get_logger("OrchestratorIntegration")
        self.logger.info("Initializing OrchestratorIntegration")

        exam_id = validate_exam_id(exam_id)
        self.exam_config = SUPPORTED_EXAMS[exam_id]

        # Initialize agents
        self.tutor = TutorAgent(bedrock_client)
        self.grader = GraderAgent(bedrock_client)
        self.memory_agent = MemoryAgent(memory_manager)   # renamed from self.memory
        self.orchestrator = OrchestratorAgent(bedrock_client)
        self.explain_agent = ExplainAgent(bedrock_client)
        self.hint_agent = HintAgent(bedrock_client)

        # Initialize tutoring engine with exam context
        self.tutoring_engine = TutoringEngine(memory_manager, exam_config=self.exam_config)
        self.memory_manager = memory_manager

        # Register tools with orchestrator
        self._register_tools()

        # Session state
        self.current_session = None
        self.session_active = False

        self.logger.info("OrchestratorIntegration initialized successfully",
                         exam=self.exam_config["code"])

    def _register_tools(self) -> None:
        """Register all agent tools with orchestrator"""
        self.logger.info("Registering tools with orchestrator")
        self.orchestrator.register_tool('generate_quiz', self._generate_quiz_tool)
        self.orchestrator.register_tool('grade_answer', self._grade_answer_tool)
        self.orchestrator.register_tool('get_weak_areas', self._get_weak_areas_tool)
        self.orchestrator.register_tool('get_progress', self._get_progress_tool)
        self.orchestrator.register_tool('explain_concept', self._explain_concept_tool)
        self.orchestrator.register_tool('get_hint', self._get_hint_tool)
        self.logger.debug("All tools registered successfully")

    def _generate_quiz_tool(self, topic: str, difficulty: str = 'Medium',
                            num_questions: int = 5) -> Dict[str, Any]:
        """Tool: Generate quiz questions on a topic"""
        self.logger.info("Executing generate_quiz tool", topic=topic,
                         difficulty=difficulty, num_questions=num_questions)

        # Apply streak-based adaptive difficulty, seeded from user level
        user_level = self.current_session.get('user_level') if self.current_session else None
        effective = self.tutoring_engine.get_difficulty_level(topic, user_level=user_level)
        if effective != difficulty:
            order = ["Easy", "Medium", "Hard"]
            arrow = "↑" if order.index(effective) > order.index(difficulty) else "↓"
            print(f"[Difficulty {arrow} {effective}]")

        task = {
            'type': 'generate_quiz',
            'topic': topic,
            'difficulty': effective,
            'num_questions': num_questions
        }
        result = self.tutor.invoke(task)
        self.logger.debug("generate_quiz tool completed successfully")
        return result

    def _grade_answer_tool(self, question: str, user_answer: str,
                           correct_answer: str, topic: str) -> Dict[str, Any]:
        """Tool: Grade a user's answer"""
        self.logger.info("Executing grade_answer tool", topic=topic)

        # Detect valid options from question text (lines like "A) ...", "B) ...")
        import re
        valid_options = re.findall(r'^\s*([A-Ea-e])\)', question, re.MULTILINE)
        if valid_options:
            valid_letters = {o.upper() for o in valid_options}
            # Extract the letter the user chose (e.g. "E", "e)", "E)")
            answer_match = re.match(r'^\s*([A-Za-z])\b', user_answer.strip())
            if answer_match:
                chosen = answer_match.group(1).upper()
                if chosen not in valid_letters:
                    return {
                        'correct': False,
                        'feedback': (
                            f"'{chosen}' is not a valid option for this question. "
                            f"Please choose from: {', '.join(sorted(valid_letters))}."
                        ),
                        'invalid_option': True,
                    }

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

        # Append to quiz_history with domain for session report
        domain = self.tutoring_engine.get_topic_domain(topic)
        self.memory_manager.memory.setdefault('quiz_history', []).append({
            'topic': topic,
            'domain': domain,
            'correct': result.get('correct', False),
        })

        self.memory_manager.save()
        self.logger.debug("grade_answer tool completed successfully")
        return result

    def _get_weak_areas_tool(self) -> Dict[str, Any]:
        """Tool: Get user's weak areas"""
        self.logger.debug("Executing get_weak_areas tool")
        task = {'type': 'get_weak_areas'}
        result = self.memory_agent.invoke(task)
        self.logger.debug("get_weak_areas tool completed")
        return result

    def _get_progress_tool(self) -> Dict[str, Any]:
        """Tool: Get user's progress summary"""
        self.logger.debug("Executing get_progress tool")
        task = {'type': 'get_progress'}
        result = self.memory_agent.invoke(task)
        self.logger.debug("get_progress tool completed")
        return result

    def _explain_concept_tool(self, concept: str, context: str = '') -> dict:
        """Tool: Explain a concept in depth for the current exam."""
        self.logger.info("Executing explain_concept tool", concept=concept)
        return self.explain_agent.invoke({
            'type': 'explain_concept',
            'concept': concept,
            'exam_name': self.exam_config['display_name'],
            'exam_code': self.exam_config['code'],
            'context': context,
        })

    def _get_hint_tool(self, question: str, topic: str) -> dict:
        """Tool: Get a hint for a quiz question without revealing the answer."""
        self.logger.info("Executing get_hint tool", topic=topic)
        return self.hint_agent.invoke({
            'type': 'get_hint',
            'question': question,
            'topic': topic,
            'exam_code': self.exam_config['code'],
        })

    def start_session(self, user_level: str = 'Beginner',
                      topic: Optional[str] = None) -> Dict[str, Any]:
        """Start a new tutoring session"""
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

        self.logger.info("Session state initialized", user_level=user_level, topic=topic)

        # Start orchestrator session
        try:
            result = self.orchestrator.invoke({
                'type': 'orchestrate_session',
                'user_level': user_level,
                'topic': topic,
                'exam_name': self.exam_config['display_name'],
                'exam_code': self.exam_config['code'],
            })

            self.logger.info("Session started successfully")

            return {
                'status': 'session_started',
                'user_level': user_level,
                'topic': topic,
                'exam_code': self.exam_config['code'],
                'orchestrator_response': result
            }
        except Exception as e:
            self.logger.error("Failed to start session", error=str(e))
            self.session_active = False
            raise

    def process_user_input(self, user_input: str) -> Dict[str, Any]:
        """Process user input during a session"""
        self.logger.info("Processing user input", input_length=len(user_input))

        if not self.session_active:
            self.logger.warning("No active session, cannot process input")
            return {'error': 'No active session'}

        try:
            result = self.orchestrator.invoke({
                'type': 'process_user_input',
                'user_input': user_input,
                'exam_name': self.exam_config['display_name'],
                'exam_code': self.exam_config['code'],
                'user_level': self.current_session.get('user_level', 'Beginner'),
                'topic': self.current_session.get('topic', ''),
            })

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
        """End the current tutoring session"""
        self.logger.info("Ending session")

        if not self.session_active:
            self.logger.warning("No active session to end")
            return {'error': 'No active session'}

        try:
            progress = self._get_progress_tool()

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
        """Get current session state"""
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
        """Get user's overall progress summary"""
        self.logger.debug("Retrieving progress summary")
        return self.tutoring_engine.get_progress_summary()

    def get_weak_areas(self) -> list:
        """Get user's weak areas"""
        self.logger.debug("Retrieving weak areas")
        return self.tutoring_engine.get_weak_topics()
