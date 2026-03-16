"""
Unit tests for multi-agent system
Tests each agent independently before integration
"""

import pytest
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock


class TestBaseAgent:
    """Test base agent functionality"""
    
    def test_agent_initialization(self):
        """Test that agents initialize with correct model IDs"""
        from src.agents.tutor_agent import TutorAgent
        from src.agents.grader_agent import GraderAgent
        
        # Mock bedrock client
        mock_bedrock = Mock()
        
        tutor = TutorAgent(mock_bedrock)
        assert tutor.model_id == "us.amazon.nova-lite-v1:0"
        
        grader = GraderAgent(mock_bedrock)
        assert grader.model_id == "us.amazon.nova-lite-v1:0"
    
    @patch('boto3.client')
    def test_bedrock_client_creation(self, mock_boto_client):
        """Test that bedrock client is created if not provided"""
        from src.agents.tutor_agent import TutorAgent
        
        mock_boto_client.return_value = Mock()
        tutor = TutorAgent()
        
        mock_boto_client.assert_called_once_with('bedrock-runtime', region_name='us-east-1')


class TestTutorAgent:
    """Test tutor agent functionality"""
    
    def setup_method(self):
        """Setup for each test"""
        self.mock_bedrock = Mock()
        from src.agents.tutor_agent import TutorAgent
        self.tutor = TutorAgent(self.mock_bedrock)
    
    def test_generate_quiz_task(self):
        """Test quiz generation task"""
        # Mock bedrock response
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage\n\nANSWERS: A'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'generate_quiz',
            'topic': 'Bedrock',
            'difficulty': 'Medium',
            'num_questions': 1
        }
        
        result = self.tutor.invoke(task)
        
        assert result['topic'] == 'Bedrock'
        assert result['difficulty'] == 'Medium'
        assert 'content' in result
        self.mock_bedrock.converse.assert_called_once()
    
    def test_explain_concept_task(self):
        """Test concept explanation task"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Bedrock is an AWS service that provides access to foundation models...'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'explain_concept',
            'concept': 'Bedrock'
        }
        
        result = self.tutor.invoke(task)
        
        assert result['concept'] == 'Bedrock'
        assert 'explanation' in result
        self.mock_bedrock.converse.assert_called_once()
    
    def test_invalid_task_type(self):
        """Test that invalid task type raises error"""
        task = {
            'type': 'invalid_task'
        }
        
        with pytest.raises(ValueError):
            self.tutor.invoke(task)


class TestGraderAgent:
    """Test grader agent functionality"""
    
    def setup_method(self):
        """Setup for each test"""
        self.mock_bedrock = Mock()
        from src.agents.grader_agent import GraderAgent
        self.grader = GraderAgent(self.mock_bedrock)
    
    def test_grade_correct_answer(self):
        """Test grading a correct answer"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Correct! Bedrock is indeed an AWS service...'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'grade_answer',
            'question': 'What is Bedrock?',
            'user_answer': 'A',
            'correct_answer': 'A',
            'topic': 'AWS Services'
        }
        
        result = self.grader.invoke(task)
        
        assert result['correct'] is True
        assert result['user_answer'] == 'A'
        assert result['correct_answer'] == 'A'
        assert 'feedback' in result
    
    def test_grade_incorrect_answer(self):
        """Test grading an incorrect answer"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Incorrect. Bedrock is not a rock...'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'grade_answer',
            'question': 'What is Bedrock?',
            'user_answer': 'B',
            'correct_answer': 'A',
            'topic': 'AWS Services'
        }
        
        result = self.grader.invoke(task)
        
        assert result['correct'] is False
        assert result['user_answer'] == 'B'
        assert result['correct_answer'] == 'A'


class TestMemoryAgent:
    """Test memory agent functionality"""
    
    def setup_method(self):
        """Setup for each test"""
        self.mock_memory_manager = Mock()
        self.mock_memory_manager.memory = {
            'sessions': 1,
            'total_questions': 10,
            'correct_answers': 8,
            'weak_areas': {'Bedrock': 2, 'RAG': 1},
            'topics_covered': ['Bedrock', 'RAG'],
            'quiz_history': []
        }
        
        from src.agents.memory_agent import MemoryAgent
        self.memory_agent = MemoryAgent(self.mock_memory_manager)
    
    def test_get_weak_areas(self):
        """Test retrieving weak areas"""
        task = {'type': 'get_weak_areas'}
        result = self.memory_agent.invoke(task)
        
        weak_areas = result['weak_areas']
        assert len(weak_areas) == 2
        assert weak_areas[0][0] == 'Bedrock'  # Highest error count
        assert weak_areas[0][1] == 2
    
    def test_get_progress_summary(self):
        """Test retrieving progress summary"""
        task = {'type': 'get_progress'}
        result = self.memory_agent.invoke(task)
        
        progress = result['progress']
        assert progress['sessions'] == 1
        assert progress['total_questions'] == 10
        assert progress['correct_answers'] == 8
        assert progress['accuracy'] == 80.0
        assert progress['topics_covered'] == 2
    
    def test_record_quiz_result(self):
        """Test recording quiz results"""
        task = {
            'type': 'record_quiz_result',
            'topic': 'Lambda',
            'correct': 4,
            'total': 5
        }
        
        result = self.memory_agent.invoke(task)
        
        assert result['status'] == 'recorded'
        self.mock_memory_manager.save.assert_called_once()


class TestAgentIntegration:
    """Integration tests for agent interactions"""
    
    @patch('boto3.client')
    def test_tutor_and_grader_workflow(self, mock_boto_client):
        """Test workflow: Tutor generates quiz, Grader evaluates answer"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        # Mock tutor response
        tutor_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Q1: What is Bedrock?\nA) AWS service\nB) Rock\nC) Database\nD) Storage\n\nANSWERS: A'}
                    ]
                }
            }
        }
        
        # Mock grader response
        grader_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Correct! Bedrock is an AWS service...'}
                    ]
                }
            }
        }
        
        mock_bedrock.converse.side_effect = [tutor_response, grader_response]
        
        from src.agents.tutor_agent import TutorAgent
        from src.agents.grader_agent import GraderAgent
        
        tutor = TutorAgent(mock_bedrock)
        grader = GraderAgent(mock_bedrock)
        
        # Generate quiz
        quiz_task = {
            'type': 'generate_quiz',
            'topic': 'Bedrock',
            'num_questions': 1
        }
        quiz_result = tutor.invoke(quiz_task)
        assert 'content' in quiz_result
        
        # Grade answer
        grade_task = {
            'type': 'grade_answer',
            'question': 'What is Bedrock?',
            'user_answer': 'A',
            'correct_answer': 'A'
        }
        grade_result = grader.invoke(grade_task)
        assert grade_result['correct'] is True


if __name__ == '__main__':
    pytest.main([__file__, '-v'])



class TestOrchestratorAgent:
    """Test orchestrator agent with tool use"""
    
    def setup_method(self):
        """Setup for each test"""
        self.mock_bedrock = Mock()
        from src.agents.orchestrator_agent import OrchestratorAgent
        self.orchestrator = OrchestratorAgent(self.mock_bedrock)
    
    def test_orchestrator_initialization(self):
        """Test orchestrator initializes with correct model"""
        from src.agents.orchestrator_agent import OrchestratorAgent
        assert self.orchestrator.model_id == "us.amazon.nova-pro-v1:0"
        assert self.orchestrator.tools == {}
        assert self.orchestrator.conversation_history == []
    
    def test_register_tool(self):
        """Test registering a tool"""
        mock_tool = Mock(return_value="tool result")
        self.orchestrator.register_tool('test_tool', mock_tool)
        
        assert 'test_tool' in self.orchestrator.tools
        assert self.orchestrator.tools['test_tool'] == mock_tool
    
    def test_tool_config_building(self):
        """Test tool configuration is built correctly"""
        mock_tool = Mock()
        self.orchestrator.register_tool('generate_quiz', mock_tool)
        
        tool_config = self.orchestrator.tool_config
        assert 'tools' in tool_config
        assert 'toolChoice' in tool_config
        assert len(tool_config['tools']) == 1
        assert tool_config['tools'][0]['toolSpec']['name'] == 'generate_quiz'
    
    def test_orchestrate_session_without_tool_use(self):
        """Test orchestrating a session when model doesn't use tools"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Let me start by generating a quiz for you...'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        }
        
        result = self.orchestrator.invoke(task)
        
        assert result['type'] == 'text_response'
        assert result['tool_used'] is False
        assert 'response' in result
        assert len(self.orchestrator.conversation_history) == 2  # user + assistant
    
    def test_orchestrate_session_with_tool_use(self):
        """Test orchestrating a session when model uses tools"""
        # First response: model wants to use generate_quiz tool
        first_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-123',
                                'name': 'generate_quiz',
                                'input': {
                                    'topic': 'Bedrock',
                                    'difficulty': 'Medium',
                                    'num_questions': 3
                                }
                            }
                        }
                    ]
                }
            }
        }
        
        # Second response: model's final response after tool execution
        second_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Here are your quiz questions...'}
                    ]
                }
            }
        }
        
        self.mock_bedrock.converse.side_effect = [first_response, second_response]
        
        # Register a mock tool
        mock_quiz_tool = Mock(return_value="Q1: What is Bedrock?\nA) AWS service\nB) Rock")
        self.orchestrator.register_tool('generate_quiz', mock_quiz_tool)
        
        task = {
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        }
        
        result = self.orchestrator.invoke(task)
        
        assert result['type'] == 'tool_response'
        assert result['tool_used'] is True
        assert result['tool_name'] == 'generate_quiz'
        assert result['tool_status'] == 'success'
        mock_quiz_tool.assert_called_once_with(
            topic='Bedrock',
            difficulty='Medium',
            num_questions=3
        )
    
    def test_process_user_input(self):
        """Test processing user input"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'That answer is correct!'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'process_user_input',
            'user_input': 'My answer is A'
        }
        
        result = self.orchestrator.invoke(task)
        
        assert result['type'] == 'text_response'
        assert 'response' in result
    
    def test_tool_execution_error_handling(self):
        """Test handling of tool execution errors"""
        # Model wants to use a tool
        first_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-456',
                                'name': 'generate_quiz',
                                'input': {'topic': 'Bedrock'}
                            }
                        }
                    ]
                }
            }
        }
        
        # Second response after error
        second_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'I encountered an error generating the quiz.'}
                    ]
                }
            }
        }
        
        self.mock_bedrock.converse.side_effect = [first_response, second_response]
        
        # Register a tool that raises an error
        def failing_tool(**kwargs):
            raise ValueError("Tool execution failed")
        
        self.orchestrator.register_tool('generate_quiz', failing_tool)
        
        task = {
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        }
        
        result = self.orchestrator.invoke(task)
        
        assert result['tool_status'] == 'error'
        assert 'Tool execution failed' in result['tool_result']
    
    def test_unregistered_tool_error(self):
        """Test handling of unregistered tool"""
        # Model wants to use an unregistered tool
        first_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-789',
                                'name': 'unknown_tool',
                                'input': {}
                            }
                        }
                    ]
                }
            }
        }
        
        # Second response
        second_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'I tried to use a tool that is not available.'}
                    ]
                }
            }
        }
        
        self.mock_bedrock.converse.side_effect = [first_response, second_response]
        
        task = {
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        }
        
        result = self.orchestrator.invoke(task)
        
        assert result['tool_status'] == 'error'
        assert 'not registered' in result['tool_result']
    
    def test_conversation_history_tracking(self):
        """Test that conversation history is properly maintained"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Response 1'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        # First interaction
        task1 = {
            'type': 'process_user_input',
            'user_input': 'First question'
        }
        self.orchestrator.invoke(task1)
        
        assert len(self.orchestrator.conversation_history) == 2  # user + assistant
        
        # Second interaction
        task2 = {
            'type': 'process_user_input',
            'user_input': 'Second question'
        }
        self.orchestrator.invoke(task2)
        
        assert len(self.orchestrator.conversation_history) == 4  # 2 + 2
    
    def test_reset_conversation(self):
        """Test resetting conversation history"""
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Response'}
                    ]
                }
            }
        }
        self.mock_bedrock.converse.return_value = mock_response
        
        task = {
            'type': 'process_user_input',
            'user_input': 'Test'
        }
        self.orchestrator.invoke(task)
        
        assert len(self.orchestrator.conversation_history) > 0
        
        self.orchestrator.reset_conversation()
        
        assert len(self.orchestrator.conversation_history) == 0
    
    def test_invalid_task_type(self):
        """Test that invalid task type raises error"""
        task = {
            'type': 'invalid_type'
        }
        
        with pytest.raises(ValueError):
            self.orchestrator.invoke(task)


class TestMultiAgentWorkflow:
    """Integration tests for complete multi-agent workflows"""
    
    @patch('boto3.client')
    def test_complete_tutoring_workflow(self, mock_boto_client):
        """Test complete workflow: orchestrator -> tutor -> grader -> memory"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        from src.agents.tutor_agent import TutorAgent
        from src.agents.grader_agent import GraderAgent
        from src.agents.memory_agent import MemoryAgent
        
        # Setup agents
        orchestrator = OrchestratorAgent(mock_bedrock)
        tutor = TutorAgent(mock_bedrock)
        grader = GraderAgent(mock_bedrock)
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 1,
            'total_questions': 0,
            'correct_answers': 0,
            'weak_areas': {},
            'topics_covered': [],
            'quiz_history': []
        }
        memory = MemoryAgent(mock_memory_manager)
        
        # Register tools with orchestrator
        orchestrator.register_tool('generate_quiz', tutor.generate_quiz)
        orchestrator.register_tool('grade_answer', grader.grade_answer)
        orchestrator.register_tool('get_weak_areas', memory.get_weak_areas)
        orchestrator.register_tool('get_progress', memory.get_progress_summary)
        
        # Verify all tools are registered
        assert len(orchestrator.tools) == 4
        assert 'generate_quiz' in orchestrator.tools
        assert 'grade_answer' in orchestrator.tools
        assert 'get_weak_areas' in orchestrator.tools
        assert 'get_progress' in orchestrator.tools
