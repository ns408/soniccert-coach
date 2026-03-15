"""
Shared pytest configuration and fixtures
"""

import pytest
import os
from unittest.mock import Mock


@pytest.fixture
def aws_credentials_available():
    """Check if AWS credentials are available"""
    return os.environ.get('AWS_ACCESS_KEY_ID') is not None


@pytest.fixture
def mock_bedrock():
    """Provide a mock Bedrock client"""
    return Mock()


@pytest.fixture
def mock_memory_manager():
    """Provide a mock memory manager"""
    mock = Mock()
    mock.exam_id = "aif-c01"
    mock.memory = {
        'sessions': 1,
        'total_questions': 10,
        'correct_answers': 8,
        'weak_areas': {'Bedrock': 2, 'Lambda': 1},
        'topics_covered': ['Bedrock', 'Lambda'],
        'quiz_history': []
    }
    mock.save = Mock()
    return mock


@pytest.fixture
def bedrock_response_text():
    """Provide a standard Bedrock text response"""
    return {
        'output': {
            'message': {
                'content': [
                    {'text': 'This is a test response from Bedrock.'}
                ]
            }
        },
        'ResponseMetadata': {
            'HTTPStatusCode': 200
        }
    }


@pytest.fixture
def bedrock_response_tool_use():
    """Provide a Bedrock response with tool use"""
    return {
        'output': {
            'message': {
                'content': [
                    {
                        'toolUse': {
                            'toolUseId': 'test-tool-id',
                            'name': 'test_tool',
                            'input': {'param': 'value'}
                        }
                    }
                ]
            }
        },
        'ResponseMetadata': {
            'HTTPStatusCode': 200
        }
    }


@pytest.fixture
def bedrock_response_error():
    """Provide a Bedrock error response"""
    return {
        'Error': {
            'Code': 'ValidationException',
            'Message': 'Invalid request'
        }
    }


def pytest_configure(config):
    """Configure pytest"""
    # Add custom markers
    config.addinivalue_line(
        "markers", "e2e: mark test as end-to-end (requires AWS)"
    )
    config.addinivalue_line(
        "markers", "connectivity: mark test as connectivity test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers", "unit: mark test as unit test"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    for item in items:
        # Auto-mark tests based on file location
        if "test_connectivity" in str(item.fspath):
            item.add_marker(pytest.mark.connectivity)
        elif "test_integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "test_e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        elif "test_agents" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
