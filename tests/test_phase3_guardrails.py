"""
Phase 3 Guardrails Tests
Tests that guardrailConfig is conditionally included in Bedrock calls.
"""

import pytest
from unittest.mock import Mock, patch


def _make_bedrock_response(text="ok"):
    return {
        'output': {'message': {'content': [{'text': text}]}},
        'ResponseMetadata': {'HTTPStatusCode': 200},
    }


def _make_integration(mock_bedrock):
    """Helper: build OrchestratorIntegration with a mock Bedrock client."""
    mock_mm = Mock()
    mock_mm.memory = {
        'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
        'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
    }
    mock_mm.save = Mock()
    from src.orchestrator_integration import OrchestratorIntegration
    return OrchestratorIntegration(mock_mm, mock_bedrock)


class TestGuardrailConfig:

    @patch('boto3.client')
    def test_guardrail_config_passed_when_set(self, mock_boto_client):
        """guardrailConfig present in Bedrock call when GUARDRAIL_ID is set."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _make_bedrock_response()
        mock_boto_client.return_value = mock_bedrock

        integration = _make_integration(mock_bedrock)

        import src.config as cfg_module
        original = cfg_module.config.guardrail_id
        try:
            cfg_module.config.guardrail_id = "test-guardrail-123"
            cfg_module.config.guardrail_version = "1"

            integration.start_session(user_level='Beginner', topic='Bedrock')

            assert mock_bedrock.converse.called
            call_kwargs = mock_bedrock.converse.call_args[1]
            assert 'guardrailConfig' in call_kwargs
        finally:
            cfg_module.config.guardrail_id = original

    @patch('boto3.client')
    def test_no_guardrail_config_when_unset(self, mock_boto_client):
        """guardrailConfig NOT in Bedrock call when GUARDRAIL_ID is empty (default)."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _make_bedrock_response()
        mock_boto_client.return_value = mock_bedrock

        integration = _make_integration(mock_bedrock)

        import src.config as cfg_module
        original = cfg_module.config.guardrail_id
        try:
            cfg_module.config.guardrail_id = ""  # default / unset

            integration.start_session(user_level='Beginner', topic='Bedrock')

            assert mock_bedrock.converse.called
            call_kwargs = mock_bedrock.converse.call_args[1]
            assert 'guardrailConfig' not in call_kwargs
        finally:
            cfg_module.config.guardrail_id = original

    @patch('boto3.client')
    def test_guardrail_config_shape(self, mock_boto_client):
        """When set, guardrailConfig has guardrailIdentifier and guardrailVersion."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _make_bedrock_response()
        mock_boto_client.return_value = mock_bedrock

        integration = _make_integration(mock_bedrock)

        import src.config as cfg_module
        original_id = cfg_module.config.guardrail_id
        original_ver = cfg_module.config.guardrail_version
        try:
            cfg_module.config.guardrail_id = "my-guardrail-id"
            cfg_module.config.guardrail_version = "DRAFT"

            integration.start_session(user_level='Beginner', topic='Bedrock')

            call_kwargs = mock_bedrock.converse.call_args[1]
            gc = call_kwargs['guardrailConfig']
            assert gc['guardrailIdentifier'] == "my-guardrail-id"
            assert gc['guardrailVersion'] == "DRAFT"
        finally:
            cfg_module.config.guardrail_id = original_id
            cfg_module.config.guardrail_version = original_ver
