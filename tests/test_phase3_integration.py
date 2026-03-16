"""
Phase 3 Integration Tests
Tests end-to-end tutoring system with multi-agent orchestration
"""

import pytest
from unittest.mock import Mock, patch, MagicMock


class TestOrchestratorIntegration:
    """Test OrchestratorIntegration layer"""
    
    @patch('boto3.client')
    def test_integration_initialization(self, mock_boto_client):
        """Test that integration layer initializes all components"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Verify all components initialized
        assert integration.tutor is not None
        assert integration.grader is not None
        assert integration.memory_agent is not None
        assert integration.orchestrator is not None
        assert integration.tutoring_engine is not None
        assert integration.memory_manager is not None
    
    @patch('boto3.client')
    def test_tools_registered(self, mock_boto_client):
        """Test that all tools are registered with orchestrator"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Verify tools registered
        assert 'generate_quiz' in integration.orchestrator.tools
        assert 'grade_answer' in integration.orchestrator.tools
        assert 'get_weak_areas' in integration.orchestrator.tools
        assert 'get_progress' in integration.orchestrator.tools
    
    @patch('boto3.client')
    def test_start_session(self, mock_boto_client):
        """Test starting a tutoring session"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        # Mock orchestrator response
        mock_bedrock.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Welcome to your tutoring session!'}
                    ]
                }
            }
        }
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Start session
        result = integration.start_session(user_level='Beginner', topic='Bedrock')
        
        # Verify session started
        assert result['status'] == 'session_started'
        assert result['user_level'] == 'Beginner'
        assert result['topic'] == 'Bedrock'
        assert integration.session_active is True
        assert integration.current_session is not None
    
    @patch('boto3.client')
    def test_process_user_input(self, mock_boto_client):
        """Test processing user input during session"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        # Mock responses
        responses = [
            {  # Start session response
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Welcome!'}
                        ]
                    }
                }
            },
            {  # Process input response
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Great answer!'}
                        ]
                    }
                }
            }
        ]
        mock_bedrock.converse.side_effect = responses
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Start session
        integration.start_session(user_level='Beginner', topic='Bedrock')
        
        # Process user input
        result = integration.process_user_input('My answer is A')
        
        # Verify response
        assert result['type'] == 'text_response'
        assert 'response' in result
        assert len(integration.current_session['answers']) == 1
    
    @patch('boto3.client')
    def test_end_session(self, mock_boto_client):
        """Test ending a tutoring session"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        mock_bedrock.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Welcome!'}
                    ]
                }
            }
        }
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Start session
        integration.start_session(user_level='Beginner', topic='Bedrock')
        assert integration.session_active is True
        
        # End session
        result = integration.end_session()
        
        # Verify session ended
        assert result['status'] == 'session_ended'
        assert integration.session_active is False
        assert integration.current_session is None
    
    @patch('boto3.client')
    def test_get_session_state(self, mock_boto_client):
        """Test getting session state"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        mock_bedrock.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Welcome!'}
                    ]
                }
            }
        }
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # No active session
        state = integration.get_session_state()
        assert state['status'] == 'no_active_session'
        
        # Start session
        integration.start_session(user_level='Beginner', topic='Bedrock')
        
        # Get session state
        state = integration.get_session_state()
        assert state['status'] == 'active'
        assert state['session'] is not None
        assert 'conversation_history_length' in state


class TestEndToEndTutoringFlow:
    """Test complete tutoring flow"""
    
    @patch('boto3.client')
    def test_complete_tutoring_session(self, mock_boto_client):
        """Test complete tutoring session flow"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        # Mock responses for session flow
        responses = [
            {  # Start session
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Welcome to your tutoring session!'}
                        ]
                    }
                }
            },
            {  # User input 1
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Good answer!'}
                        ]
                    }
                }
            },
            {  # User input 2
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Let me explain that concept...'}
                        ]
                    }
                }
            }
        ]
        mock_bedrock.converse.side_effect = responses
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Start session
        start_result = integration.start_session(user_level='Beginner', topic='Bedrock')
        assert start_result['status'] == 'session_started'
        assert integration.session_active is True
        
        # Process first input
        result1 = integration.process_user_input('What is Bedrock?')
        assert 'response' in result1
        assert len(integration.current_session['answers']) == 1
        
        # Process second input
        result2 = integration.process_user_input('Tell me more')
        assert 'response' in result2
        assert len(integration.current_session['answers']) == 2
        
        # End session
        end_result = integration.end_session()
        assert end_result['status'] == 'session_ended'
        assert integration.session_active is False
        assert end_result['answers_count'] == 2


class TestToolExecution:
    """Test tool execution through integration"""
    
    @patch('boto3.client')
    def test_generate_quiz_tool(self, mock_boto_client):
        """Test quiz generation tool"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        mock_bedrock.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Q1: What is Bedrock?\nA) AWS service\nB) Rock'}
                    ]
                }
            }
        }
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        
        from src.orchestrator_integration import OrchestratorIntegration
        
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        
        # Call tool directly
        result = integration._generate_quiz_tool('Bedrock', 'Medium', 1)
        
        assert result is not None
        assert 'topic' in result
    
    @patch('boto3.client')
    def test_grade_answer_tool(self, mock_boto_client):
        """Test answer grading tool — pure Python, no Bedrock call."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock

        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        mock_memory_manager.save = Mock()

        from src.orchestrator_integration import OrchestratorIntegration

        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)

        # Pre-populate answer key (as generate_quiz would do)
        integration._current_quiz_answers = {'1': 'A'}

        # Q1: prefix required for answer-key lookup
        result = integration._grade_answer_tool(
            'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage',
            'A',
            'Bedrock',
        )

        assert result is not None
        assert result.get('correct') is True
        mock_memory_manager.save.assert_called()

    @patch('boto3.client')
    def test_generate_quiz_stores_answers_strips_correct_lines(self, mock_boto_client):
        """generate_quiz strips CORRECT: lines and stores answers server-side"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock

        quiz_content = (
            "Q1: What is Bedrock?\n"
            "A) AWS service\nB) Rock\nC) Database\nD) Storage\n"
            "CORRECT: A\n"
            "Q2: What is SageMaker?\n"
            "A) IDE\nB) ML platform\nC) Database\nD) CDN\n"
            "CORRECT: B"
        )
        mock_bedrock.converse.return_value = {
            'output': {'message': {'content': [{'text': quiz_content}]}}
        }

        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
        }

        from src.orchestrator_integration import OrchestratorIntegration
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)

        result = integration._generate_quiz_tool('Bedrock', 'Medium', 2)

        # CORRECT: lines must not appear in what the LLM sees
        assert 'CORRECT' not in result['content']
        # Answers stored server-side
        assert integration._current_quiz_answers == {'1': 'A', '2': 'B'}

    @patch('boto3.client')
    def test_grade_answer_uses_stored_key(self, mock_boto_client):
        """grade_answer looks up correct answer from _current_quiz_answers — no Bedrock call."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock

        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
        }
        mock_memory_manager.save = Mock()

        from src.orchestrator_integration import OrchestratorIntegration
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        integration._current_quiz_answers = {'1': 'A'}

        # Correct answer — pure Python, no Bedrock call
        result = integration._grade_answer_tool(
            'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage',
            'A', 'Bedrock',
        )
        assert result.get('correct') is True
        assert 'correct_answer' not in result

        # Wrong answer
        result = integration._grade_answer_tool(
            'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage',
            'B', 'Bedrock',
        )
        assert result.get('correct') is False

        # Grading is pure Python — no Bedrock calls at all
        mock_bedrock.converse.assert_not_called()

    @patch('boto3.client')
    def test_grade_answer_missing_key_returns_error(self, mock_boto_client):
        """grade_answer returns an error dict when no answer key is available"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock

        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
        }

        from src.orchestrator_integration import OrchestratorIntegration
        integration = OrchestratorIntegration(mock_memory_manager, mock_bedrock)
        # No answers stored

        result = integration._grade_answer_tool(
            'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage',
            'A', 'Bedrock',
        )
        assert result.get('error') is True
        assert 'answer key not found' in result.get('feedback', '')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])


class TestPhase3ToolRegistration:
    """Phase 3: verify ExplainAgent and HintAgent tools are wired in."""

    def _make_integration(self, mock_bedrock):
        mock_mm = Mock()
        mock_mm.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
        }
        mock_mm.save = Mock()
        from src.orchestrator_integration import OrchestratorIntegration
        return OrchestratorIntegration(mock_mm, mock_bedrock)

    @patch('boto3.client')
    def test_explain_concept_tool_registered(self, mock_boto_client):
        """'explain_concept' is registered in orchestrator.tools."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        integration = self._make_integration(mock_bedrock)
        assert 'explain_concept' in integration.orchestrator.tools

    @patch('boto3.client')
    def test_get_hint_tool_registered(self, mock_boto_client):
        """'get_hint' is registered in orchestrator.tools."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        integration = self._make_integration(mock_bedrock)
        assert 'get_hint' in integration.orchestrator.tools

    @patch('boto3.client')
    def test_explain_concept_tool_calls_agent(self, mock_boto_client):
        """_explain_concept_tool delegates to explain_agent with correct exam context."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        integration = self._make_integration(mock_bedrock)

        integration.explain_agent.invoke = Mock(return_value={'explanation': 'test', 'exam_code': 'AIF-C01'})
        integration._explain_concept_tool('RAG')

        integration.explain_agent.invoke.assert_called_once()
        call_task = integration.explain_agent.invoke.call_args[0][0]
        assert call_task['concept'] == 'RAG'
        assert call_task['exam_name'] == integration.exam_config['display_name']
        assert call_task['exam_code'] == integration.exam_config['code']

    @patch('boto3.client')
    def test_get_hint_tool_calls_agent(self, mock_boto_client):
        """_get_hint_tool delegates to hint_agent with correct exam context."""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        integration = self._make_integration(mock_bedrock)

        integration.hint_agent.invoke = Mock(return_value={'hint': 'think about retrieval'})
        integration._get_hint_tool('What is RAG?', 'RAG patterns')

        integration.hint_agent.invoke.assert_called_once()
        call_task = integration.hint_agent.invoke.call_args[0][0]
        assert call_task['question'] == 'What is RAG?'
        assert call_task['topic'] == 'RAG patterns'
        assert call_task['exam_code'] == integration.exam_config['code']
