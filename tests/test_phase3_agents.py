"""
Phase 3 Agent Tests — ExplainAgent and HintAgent unit tests.
All Bedrock calls are mocked; no live AWS calls.
"""

import pytest
from unittest.mock import Mock


def _bedrock_text(text="explanation text"):
    return {
        'output': {'message': {'content': [{'text': text}]}},
        'ResponseMetadata': {'HTTPStatusCode': 200},
    }


# ---------------------------------------------------------------------------
# ExplainAgent
# ---------------------------------------------------------------------------

class TestExplainAgent:

    def test_explain_agent_task_routing(self):
        """invoke with type='explain_concept' returns dict with 'explanation' key."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text("RAG is retrieval-augmented generation.")
        from src.agents.explain_agent import ExplainAgent
        agent = ExplainAgent(bedrock_client=mock_bedrock)
        result = agent.invoke({
            'type': 'explain_concept',
            'concept': 'RAG',
            'exam_name': 'AWS Certified AI Practitioner',
            'exam_code': 'AIF-C01',
        })
        assert 'explanation' in result

    def test_explain_prompt_contains_exam_name(self):
        """Prompt sent to Bedrock contains the exam_name."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.explain_agent import ExplainAgent
        agent = ExplainAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'explain_concept',
            'concept': 'RAG',
            'exam_name': 'AWS Certified AI Practitioner',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        # exam_name is now in the system prompt (not the user message)
        system_text = call_kwargs['system'][0]['text']
        assert 'AWS Certified AI Practitioner' in system_text

    def test_explain_prompt_contains_exam_code(self):
        """Prompt sent to Bedrock contains the exam_code."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.explain_agent import ExplainAgent
        agent = ExplainAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'explain_concept',
            'concept': 'RAG',
            'exam_name': 'AWS Certified AI Practitioner',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        # exam_code appears in both system prompt and user message
        prompt_text = call_kwargs['messages'][0]['content'][0]['text']
        assert 'AIF-C01' in prompt_text

    def test_explain_prompt_four_parts(self):
        """Prompt contains 'example' and 'trap' (or 'misconception')."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.explain_agent import ExplainAgent
        agent = ExplainAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'explain_concept',
            'concept': 'RAG',
            'exam_name': 'AWS Certified AI Practitioner',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        prompt_text = call_kwargs['messages'][0]['content'][0]['text'].lower()
        assert 'example' in prompt_text
        assert 'trap' in prompt_text or 'misconception' in prompt_text

    def test_explain_response_has_exam_code(self):
        """Returned dict has 'exam_code' matching the input."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.explain_agent import ExplainAgent
        agent = ExplainAgent(bedrock_client=mock_bedrock)
        result = agent.invoke({
            'type': 'explain_concept',
            'concept': 'RAG',
            'exam_name': 'AWS Certified AI Practitioner',
            'exam_code': 'AIF-C01',
        })
        assert result.get('exam_code') == 'AIF-C01'


# ---------------------------------------------------------------------------
# HintAgent
# ---------------------------------------------------------------------------

class TestHintAgent:

    def test_hint_agent_task_routing(self):
        """invoke with type='get_hint' returns dict with 'hint' key."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text("Think about retrieval.")
        from src.agents.hint_agent import HintAgent
        agent = HintAgent(bedrock_client=mock_bedrock)
        result = agent.invoke({
            'type': 'get_hint',
            'question': 'What does RAG stand for?',
            'topic': 'RAG patterns',
            'exam_code': 'AIF-C01',
        })
        assert 'hint' in result

    def test_hint_prompt_contains_question(self):
        """Prompt sent to Bedrock contains the question text."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.hint_agent import HintAgent
        agent = HintAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'get_hint',
            'question': 'What does RAG stand for?',
            'topic': 'RAG patterns',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        prompt_text = call_kwargs['messages'][0]['content'][0]['text']
        assert 'What does RAG stand for?' in prompt_text

    def test_hint_prompt_instructs_no_reveal(self):
        """Prompt instructs not to reveal the answer."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.hint_agent import HintAgent
        agent = HintAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'get_hint',
            'question': 'What does RAG stand for?',
            'topic': 'RAG patterns',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        prompt_text = call_kwargs['messages'][0]['content'][0]['text'].upper()
        assert 'WITHOUT' in prompt_text

    def test_hint_prompt_contains_topic(self):
        """Prompt contains the topic."""
        mock_bedrock = Mock()
        mock_bedrock.converse.return_value = _bedrock_text()
        from src.agents.hint_agent import HintAgent
        agent = HintAgent(bedrock_client=mock_bedrock)
        agent.invoke({
            'type': 'get_hint',
            'question': 'What does RAG stand for?',
            'topic': 'RAG patterns',
            'exam_code': 'AIF-C01',
        })
        call_kwargs = mock_bedrock.converse.call_args[1]
        prompt_text = call_kwargs['messages'][0]['content'][0]['text']
        assert 'RAG patterns' in prompt_text
