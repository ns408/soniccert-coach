"""
User scenario tests — simulates real user interactions end-to-end.
Tests the full stack: OrchestratorIntegration → Agents → Bedrock.

Run with: python -m pytest tests/test_user_scenarios.py -v -s
"""

import pytest
from src.cache import MemoryManager
from src.orchestrator_integration import OrchestratorIntegration


@pytest.fixture
def fresh_integration():
    """Fresh integration instance with clean memory for each test."""
    memory = MemoryManager()
    memory.memory = {
        "sessions": 0,
        "total_questions": 0,
        "correct_answers": 0,
        "weak_areas": {},
        "quiz_history": [],
        "topics_covered": []
    }
    return OrchestratorIntegration(memory)


class TestBeginnerUserFlow:
    """Scenario: A beginner starts their first session."""

    def test_beginner_starts_session_no_topic(self, fresh_integration):
        """Beginner picks no specific topic — system selects one adaptively."""
        result = fresh_integration.start_session(user_level="Beginner")
        assert result["status"] == "session_started"
        assert result["user_level"] == "Beginner"
        assert result["topic"] is not None
        print(f"\n[Beginner] Auto-selected topic: {result['topic']}")

    def test_beginner_asks_for_quiz(self, fresh_integration):
        """Beginner asks to be quizzed."""
        fresh_integration.start_session(user_level="Beginner", topic="Machine Learning")
        result = fresh_integration.process_user_input("Can you quiz me on machine learning?")
        assert "response" in result
        assert len(result["response"]) > 0
        print(f"\n[Beginner] Quiz response:\n{result['response'][:300]}...")

    def test_beginner_asks_for_explanation(self, fresh_integration):
        """Beginner asks what a concept means."""
        fresh_integration.start_session(user_level="Beginner", topic="AI Concepts")
        result = fresh_integration.process_user_input("What is the difference between AI, ML, and deep learning?")
        assert "response" in result
        assert len(result["response"]) > 0
        print(f"\n[Beginner] Explanation:\n{result['response'][:300]}...")


class TestIntermediateUserFlow:
    """Scenario: An intermediate user targets a specific weak area."""

    def test_intermediate_targets_bedrock(self, fresh_integration):
        """Intermediate user focuses on Bedrock."""
        result = fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        assert result["status"] == "session_started"
        assert result["topic"] is not None
        print(f"\n[Intermediate] Topic: {result['topic']}")

    def test_intermediate_submits_answer(self, fresh_integration):
        """Intermediate user answers a question and gets graded feedback."""
        fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        # Ask for a question first
        fresh_integration.process_user_input("Give me a question about Amazon Bedrock")
        # Submit an answer
        result = fresh_integration.process_user_input("My answer is B")
        assert "response" in result
        print(f"\n[Intermediate] Grading response:\n{result['response'][:300]}...")

    def test_intermediate_checks_progress(self, fresh_integration):
        """Intermediate user checks their progress mid-session."""
        fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        fresh_integration.process_user_input("Quiz me on Bedrock")
        progress = fresh_integration.get_progress_summary()
        assert "Sessions completed" in progress
        print(f"\n[Intermediate] Progress:\n{progress}")


class TestAdvancedUserFlow:
    """Scenario: Advanced user drills into a specific domain."""

    def test_advanced_targets_responsible_ai(self, fresh_integration):
        """Advanced user focuses on Responsible AI."""
        result = fresh_integration.start_session(
            user_level="Advanced", topic="Responsible AI"
        )
        assert result["status"] == "session_started"
        print(f"\n[Advanced] Topic: {result['topic']}")

    def test_advanced_multi_turn_conversation(self, fresh_integration):
        """Advanced user has a back-and-forth conversation."""
        fresh_integration.start_session(user_level="Advanced", topic="Responsible AI")

        r1 = fresh_integration.process_user_input("Quiz me on responsible AI practices")
        assert "response" in r1
        print(f"\n[Advanced] Turn 1:\n{r1['response'][:200]}...")

        r2 = fresh_integration.process_user_input("Can you explain why that answer is correct?")
        assert "response" in r2
        print(f"\n[Advanced] Turn 2:\n{r2['response'][:200]}...")

        r3 = fresh_integration.process_user_input("Give me a harder question on the same topic")
        assert "response" in r3
        print(f"\n[Advanced] Turn 3:\n{r3['response'][:200]}...")


class TestWeakAreaAdaptation:
    """Scenario: System adapts to user's weak areas over time."""

    def test_weak_areas_tracked_after_wrong_answers(self, fresh_integration):
        """Wrong answers should show up in weak areas."""
        # Seed some weak area data
        fresh_integration.memory_manager.memory["weak_areas"] = {
            "Amazon SageMaker": 3,
            "Bedrock": 1
        }
        weak = fresh_integration.get_weak_areas()
        assert len(weak) > 0
        assert weak[0][0] == "Amazon SageMaker"  # highest error count first
        print(f"\n[Weak Areas] {weak}")

    def test_session_focuses_on_weak_area(self, fresh_integration):
        """With weak areas seeded, auto topic selection should favour them."""
        fresh_integration.memory_manager.memory["weak_areas"] = {
            "Amazon SageMaker": 5
        }
        # Run topic selection multiple times — should pick SageMaker most of the time
        topics = [
            fresh_integration.tutoring_engine.select_quiz_topic()
            for _ in range(10)
        ]
        sagemaker_count = topics.count("Amazon SageMaker")
        print(f"\n[Adaptive] SageMaker selected {sagemaker_count}/10 times")
        assert sagemaker_count >= 5  # 70% bias, so at least 5/10


class TestSessionLifecycle:
    """Scenario: Full session from start to end."""

    def test_full_session_lifecycle(self, fresh_integration):
        """Start → interact → end, verify summary is returned."""
        # Start
        start = fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        assert start["status"] == "session_started"

        # Interact
        fresh_integration.process_user_input("Quiz me on Bedrock")
        fresh_integration.process_user_input("A")

        # End
        summary = fresh_integration.end_session()
        assert summary["status"] == "session_ended"
        assert "answers_count" in summary
        assert summary["answers_count"] >= 2
        print(f"\n[Lifecycle] Session ended. Answers: {summary['answers_count']}")

    def test_cannot_start_two_sessions(self, fresh_integration):
        """Starting a second session while one is active should fail gracefully."""
        fresh_integration.start_session(user_level="Beginner")
        result = fresh_integration.start_session(user_level="Advanced")
        assert "error" in result
        print(f"\n[Lifecycle] Double-start error: {result['error']}")
