"""
Integration tests for multi-agent system
Tests agent interactions and workflows with mocked Bedrock
"""

import pytest
from unittest.mock import Mock, patch, MagicMock


class TestMultiAgentIntegration:
    """Integration tests for multi-agent workflows"""
    
    @patch('boto3.client')
    def test_orchestrator_with_all_agents(self, mock_boto_client):
        """Test orchestrator coordinating all agents"""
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
        
        # Register all tools
        orchestrator.register_tool('generate_quiz', tutor.generate_quiz)
        orchestrator.register_tool('grade_answer', grader.grade_answer)
        orchestrator.register_tool('get_weak_areas', memory.get_weak_areas)
        orchestrator.register_tool('get_progress', memory.get_progress_summary)
        
        # Verify all tools registered
        assert len(orchestrator.tools) == 4
        assert 'generate_quiz' in orchestrator.tools
        assert 'grade_answer' in orchestrator.tools
        assert 'get_weak_areas' in orchestrator.tools
        assert 'get_progress' in orchestrator.tools
    
    @patch('boto3.client')
    def test_quiz_generation_workflow(self, mock_boto_client):
        """Test workflow: Orchestrator → Tutor → Generate Quiz"""
        mock_bedrock_orchestrator = Mock()
        mock_bedrock_tutor = Mock()
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        from src.agents.tutor_agent import TutorAgent
        
        # Mock Bedrock response with tool use
        bedrock_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-1',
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
        
        # Mock final response
        final_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Here are your quiz questions...'}
                    ]
                }
            }
        }
        
        # Need 2 responses: initial tool use request, then final response after tool execution
        mock_bedrock_orchestrator.converse.side_effect = [bedrock_response, final_response]
        
        # Setup agents with separate mocks
        orchestrator = OrchestratorAgent(mock_bedrock_orchestrator)
        tutor = TutorAgent(mock_bedrock_tutor)
        
        # Mock tutor response
        tutor_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Q1: What is Bedrock?\nA) AWS service\nB) Rock'}
                    ]
                }
            }
        }
        mock_bedrock_tutor.converse.return_value = tutor_response
        
        # Register tool
        orchestrator.register_tool('generate_quiz', tutor.generate_quiz)
        
        # Invoke orchestrator
        result = orchestrator.invoke({
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        })
        
        # Verify workflow
        assert result['tool_used'] is True
        assert result['tool_name'] == 'generate_quiz'
        assert result['tool_status'] == 'success'
    
    @patch('boto3.client')
    def test_answer_grading_workflow(self, mock_boto_client):
        """Test workflow: Orchestrator → Grader → Grade Answer"""
        mock_bedrock_orchestrator = Mock()
        mock_bedrock_grader = Mock()
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        from src.agents.grader_agent import GraderAgent
        
        # Mock Bedrock response with tool use
        bedrock_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-2',
                                'name': 'grade_answer',
                                'input': {
                                    'question': 'What is Bedrock?',
                                    'user_answer': 'A',
                                    'correct_answer': 'A',
                                    'topic': 'AWS Services'
                                }
                            }
                        }
                    ]
                }
            }
        }
        
        # Mock final response
        final_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Correct! Well done.'}
                    ]
                }
            }
        }
        
        # Need 2 responses: initial tool use request, then final response after tool execution
        mock_bedrock_orchestrator.converse.side_effect = [bedrock_response, final_response]
        
        # Setup agents with separate mocks
        orchestrator = OrchestratorAgent(mock_bedrock_orchestrator)
        grader = GraderAgent(mock_bedrock_grader)
        
        # Mock grader response
        grader_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Correct! Bedrock is an AWS service.'}
                    ]
                }
            }
        }
        mock_bedrock_grader.converse.return_value = grader_response
        
        # Register tool
        orchestrator.register_tool('grade_answer', grader.grade_answer)
        
        # Invoke orchestrator
        result = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'Grade my answer'
        })
        
        # Verify workflow
        assert result['tool_used'] is True
        assert result['tool_name'] == 'grade_answer'
        assert result['tool_status'] == 'success'
    
    @patch('boto3.client')
    def test_progress_tracking_workflow(self, mock_boto_client):
        """Test workflow: Orchestrator → Memory → Get Progress"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        from src.agents.memory_agent import MemoryAgent
        
        # Mock Bedrock response with tool use
        bedrock_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-3',
                                'name': 'get_progress',
                                'input': {}
                            }
                        }
                    ]
                }
            }
        }
        
        # Mock final response
        final_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Your progress: 80% accuracy on 10 questions'}
                    ]
                }
            }
        }
        
        mock_bedrock.converse.side_effect = [bedrock_response, final_response]
        
        # Setup agents
        orchestrator = OrchestratorAgent(mock_bedrock)
        
        mock_memory_manager = Mock()
        mock_memory_manager.memory = {
            'sessions': 1,
            'total_questions': 10,
            'correct_answers': 8,
            'weak_areas': {'Bedrock': 2},
            'topics_covered': ['Bedrock'],
            'quiz_history': []
        }
        memory = MemoryAgent(mock_memory_manager)
        
        # Register tool
        orchestrator.register_tool('get_progress', memory.get_progress_summary)
        
        # Invoke orchestrator
        result = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'Show my progress'
        })
        
        # Verify workflow
        assert result['tool_used'] is True
        assert result['tool_name'] == 'get_progress'
        assert result['tool_status'] == 'success'


class TestConversationFlow:
    """Test multi-turn conversation flows"""
    
    @patch('boto3.client')
    def test_multi_turn_session(self, mock_boto_client):
        """Test multi-turn tutoring session"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        
        # Mock responses for multiple turns
        responses = [
            {  # Turn 1: Text response
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Let me generate a quiz for you.'}
                        ]
                    }
                }
            },
            {  # Turn 2: Tool use
                'output': {
                    'message': {
                        'content': [
                            {
                                'toolUse': {
                                    'toolUseId': 'tool-1',
                                    'name': 'generate_quiz',
                                    'input': {'topic': 'Bedrock', 'num_questions': 1}
                                }
                            }
                        ]
                    }
                }
            },
            {  # Turn 2 continued: Final response
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Here is your quiz question...'}
                        ]
                    }
                }
            },
            {  # Turn 3: Text response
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
        
        orchestrator = OrchestratorAgent(mock_bedrock)
        
        # Mock tool
        mock_tool = Mock(return_value="Q1: What is Bedrock?")
        orchestrator.register_tool('generate_quiz', mock_tool)
        
        # Turn 1
        result1 = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'Start a session'
        })
        assert result1['type'] == 'text_response'
        assert len(orchestrator.conversation_history) == 2
        
        # Turn 2
        result2 = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'Generate a quiz'
        })
        assert result2['type'] == 'tool_response'
        assert len(orchestrator.conversation_history) == 6  # 2 + 2 + 2
        
        # Turn 3
        result3 = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'My answer is A'
        })
        assert result3['type'] == 'text_response'
        assert len(orchestrator.conversation_history) == 8  # 6 + 2
    
    @patch('boto3.client')
    def test_conversation_history_persistence(self, mock_boto_client):
        """Test that conversation history is maintained across turns"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        
        mock_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Response'}
                    ]
                }
            }
        }
        mock_bedrock.converse.return_value = mock_response
        
        orchestrator = OrchestratorAgent(mock_bedrock)
        
        # Multiple turns
        for i in range(3):
            orchestrator.invoke({
                'type': 'process_user_input',
                'user_input': f'Message {i}'
            })
        
        # Verify history grows
        assert len(orchestrator.conversation_history) == 6  # 3 turns × 2 messages
        
        # Verify message order
        assert orchestrator.conversation_history[0]['role'] == 'user'
        assert orchestrator.conversation_history[1]['role'] == 'assistant'
        assert orchestrator.conversation_history[2]['role'] == 'user'
        assert orchestrator.conversation_history[3]['role'] == 'assistant'


class TestErrorRecovery:
    """Test error handling and recovery"""
    
    @patch('boto3.client')
    def test_tool_execution_failure_recovery(self, mock_boto_client):
        """Test recovery from tool execution failure"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        
        # First response: tool use
        first_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-1',
                                'name': 'generate_quiz',
                                'input': {'topic': 'Bedrock'}
                            }
                        }
                    ]
                }
            }
        }
        
        # Second response: recovery message
        second_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'I encountered an error. Let me try again.'}
                    ]
                }
            }
        }
        
        mock_bedrock.converse.side_effect = [first_response, second_response]
        
        orchestrator = OrchestratorAgent(mock_bedrock)
        
        # Register failing tool
        def failing_tool(**kwargs):
            raise ValueError("Tool failed")
        
        orchestrator.register_tool('generate_quiz', failing_tool)
        
        # Invoke - should handle error gracefully
        result = orchestrator.invoke({
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        })
        
        # Verify error was handled
        assert result['tool_status'] == 'error'
        assert 'Tool failed' in result['tool_result']
        assert 'response' in result
    
    @patch('boto3.client')
    def test_unregistered_tool_handling(self, mock_boto_client):
        """Test handling of unregistered tool"""
        mock_bedrock = Mock()
        mock_boto_client.return_value = mock_bedrock
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        
        # Response: tool use for unregistered tool
        first_response = {
            'output': {
                'message': {
                    'content': [
                        {
                            'toolUse': {
                                'toolUseId': 'tool-1',
                                'name': 'unknown_tool',
                                'input': {}
                            }
                        }
                    ]
                }
            }
        }
        
        # Recovery response
        second_response = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'That tool is not available.'}
                    ]
                }
            }
        }
        
        mock_bedrock.converse.side_effect = [first_response, second_response]
        
        orchestrator = OrchestratorAgent(mock_bedrock)
        
        # Invoke without registering the tool
        result = orchestrator.invoke({
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        })
        
        # Verify error handling
        assert result['tool_status'] == 'error'
        assert 'not registered' in result['tool_result']


class TestToolChaining:
    """Test chaining multiple tools in sequence"""
    
    @patch('boto3.client')
    def test_sequential_tool_calls(self, mock_boto_client):
        """Test calling multiple tools in sequence"""
        mock_bedrock_orchestrator = Mock()
        mock_bedrock_tutor = Mock()
        mock_bedrock_grader = Mock()
        
        from src.agents.orchestrator_agent import OrchestratorAgent
        from src.agents.tutor_agent import TutorAgent
        from src.agents.grader_agent import GraderAgent
        
        orchestrator = OrchestratorAgent(mock_bedrock_orchestrator)
        tutor = TutorAgent(mock_bedrock_tutor)
        grader = GraderAgent(mock_bedrock_grader)
        
        # Register tools
        orchestrator.register_tool('generate_quiz', tutor.generate_quiz)
        orchestrator.register_tool('grade_answer', grader.grade_answer)
        
        # Mock responses for orchestrator - need 4 total (2 per invoke call)
        responses = [
            # First invoke: generate quiz
            {
                'output': {
                    'message': {
                        'content': [
                            {
                                'toolUse': {
                                    'toolUseId': 'tool-1',
                                    'name': 'generate_quiz',
                                    'input': {'topic': 'Bedrock', 'num_questions': 1}
                                }
                            }
                        ]
                    }
                }
            },
            {
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Here is your quiz...'}
                        ]
                    }
                }
            },
            # Second invoke: grade answer
            {
                'output': {
                    'message': {
                        'content': [
                            {
                                'toolUse': {
                                    'toolUseId': 'tool-2',
                                    'name': 'grade_answer',
                                    'input': {
                                        'question': 'Q1',
                                        'user_answer': 'A',
                                        'correct_answer': 'A',
                                        'topic': 'Bedrock'
                                    }
                                }
                            }
                        ]
                    }
                }
            },
            {
                'output': {
                    'message': {
                        'content': [
                            {'text': 'Correct!'}
                        ]
                    }
                }
            }
        ]
        
        mock_bedrock_orchestrator.converse.side_effect = responses
        
        # Mock tool implementations with separate bedrock clients
        mock_bedrock_tutor.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Q1: What is Bedrock?'}
                    ]
                }
            }
        }
        
        mock_bedrock_grader.converse.return_value = {
            'output': {
                'message': {
                    'content': [
                        {'text': 'Correct answer!'}
                    ]
                }
            }
        }
        
        # First call
        result1 = orchestrator.invoke({
            'type': 'orchestrate_session',
            'user_level': 'Beginner',
            'topic': 'Bedrock'
        })
        assert result1['tool_name'] == 'generate_quiz'
        
        # Second call
        result2 = orchestrator.invoke({
            'type': 'process_user_input',
            'user_input': 'Grade my answer'
        })
        assert result2['tool_name'] == 'grade_answer'


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
