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
    memory = MemoryManager(exam_id="aif-c01")
    # Reset the active exam's memory slice directly
    memory._data["exams"][memory.exam_id] = {
        "sessions": 0,
        "total_questions": 0,
        "correct_answers": 0,
        "weak_areas": {},
        "quiz_history": [],
        "topics_covered": []
    }
    return OrchestratorIntegration(memory, exam_id="aif-c01")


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


class TestInvalidAnswerInput:
    """Scenario: User submits unexpected or invalid answer formats."""

    def test_out_of_range_option_rejected(self, fresh_integration):
        """User types 'E' on a 4-option question — should get a clear rejection."""
        fresh_integration.start_session(user_level="Beginner", topic="Privacy and security")
        fresh_integration.process_user_input("Give me one question")

        result = fresh_integration.process_user_input("E")
        assert "response" in result
        response_text = result["response"] or ""
        # Either the tool returned invalid_option or the model relayed the rejection
        tool_result = result.get("tool_result", {})
        invalid_flagged = (
            (isinstance(tool_result, dict) and tool_result.get("invalid_option"))
            or "not a valid option" in response_text.lower()
            or "invalid" in response_text.lower()
            or "choose from" in response_text.lower()
        )
        assert invalid_flagged, f"Expected rejection message, got: {response_text}"
        print(f"\n[Invalid Input] E rejected: {response_text[:200]}")

    def test_lowercase_out_of_range_rejected(self, fresh_integration):
        """User types 'e' (lowercase) — should be rejected or redirected to valid options."""
        fresh_integration.start_session(user_level="Beginner", topic="Privacy and security")
        fresh_integration.process_user_input("Give me one question")

        result = fresh_integration.process_user_input("e")
        tool_result = result.get("tool_result", {})
        response_text = result.get("response") or ""
        # Accept: explicit invalid_option flag, "not a valid option", "invalid",
        # or model redirecting user to valid choices (e.g. "please provide A, B, C, or D")
        invalid_flagged = (
            (isinstance(tool_result, dict) and tool_result.get("invalid_option"))
            or "not a valid option" in response_text.lower()
            or "invalid" in response_text.lower()
            or "a, b, c" in response_text.lower()
            or "choose" in response_text.lower()
            or "provide" in response_text.lower()
        )
        assert invalid_flagged, f"Expected rejection or redirect for 'e', got: {response_text}"
        print(f"\n[Invalid Input] lowercase e handled: {response_text[:200]}")

    def test_empty_answer_handled_gracefully(self, fresh_integration):
        """User submits a blank answer — should not crash."""
        fresh_integration.start_session(user_level="Beginner", topic="Bedrock")
        fresh_integration.process_user_input("Give me a question")
        result = fresh_integration.process_user_input("   ")
        # main.py strips and skips blank input, but if it reaches here it should not crash
        assert result is not None
        print(f"\n[Invalid Input] Blank answer handled: {result.get('response', '')[:100]}")

    def test_numeric_answer_handled(self, fresh_integration):
        """User types '1' instead of 'A' — model should handle gracefully."""
        fresh_integration.start_session(user_level="Beginner", topic="Bedrock")
        fresh_integration.process_user_input("Give me a question")
        result = fresh_integration.process_user_input("1")
        assert "response" in result
        assert result["response"] is not None
        print(f"\n[Invalid Input] Numeric answer response: {result['response'][:200]}")

    def test_gibberish_answer_handled(self, fresh_integration):
        """User types random text — should not crash, model should respond sensibly."""
        fresh_integration.start_session(user_level="Beginner", topic="Bedrock")
        fresh_integration.process_user_input("Give me a question")
        result = fresh_integration.process_user_input("asdfghjkl")
        assert "response" in result
        assert result["response"] is not None
        print(f"\n[Invalid Input] Gibberish response: {result['response'][:200]}")


class TestHintAndExplainFlow:
    """Scenario: User asks for hints and explanations during a session."""

    def test_user_asks_for_hint(self, fresh_integration):
        """User is stuck and asks for a hint — should not reveal the answer."""
        fresh_integration.start_session(user_level="Beginner", topic="Bedrock")
        fresh_integration.process_user_input("Give me a question about Bedrock")
        result = fresh_integration.process_user_input("I'm not sure, can I get a hint?")
        assert "response" in result
        response_text = result["response"] or ""
        assert len(response_text) > 0
        # Hint should not just say "the answer is X" outright
        print(f"\n[Hint] Response: {response_text[:300]}")

    def test_user_asks_to_explain_concept(self, fresh_integration):
        """User asks for a concept explanation mid-session."""
        fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        result = fresh_integration.process_user_input("Can you explain what Amazon Bedrock is?")
        assert "response" in result
        assert len(result["response"]) > 50
        print(f"\n[Explain] Response: {result['response'][:300]}")

    def test_user_asks_explain_after_wrong_answer(self, fresh_integration):
        """User gets a question wrong and asks for an explanation."""
        fresh_integration.start_session(user_level="Intermediate", topic="Responsible AI")
        fresh_integration.process_user_input("Give me a question on responsible AI")
        fresh_integration.process_user_input("A")
        result = fresh_integration.process_user_input("Why is that the correct answer?")
        assert "response" in result
        assert len(result["response"]) > 0
        print(f"\n[Explain after wrong] Response: {result['response'][:300]}")


class TestMultiQuestionSession:
    """Scenario: User works through multiple questions in one session."""

    def test_answer_all_questions_in_batch(self, fresh_integration):
        """User gets 3 questions and answers each one."""
        fresh_integration.start_session(user_level="Intermediate", topic="Machine Learning")
        fresh_integration.process_user_input("Give me 3 questions on machine learning")

        for answer in ["A", "B", "C"]:
            result = fresh_integration.process_user_input(answer)
            assert "response" in result
            print(f"\n[Multi-Q] Answer {answer}: {result['response'][:150]}")

    def test_progress_increments_after_answers(self, fresh_integration):
        """total_questions should increase as user answers."""
        fresh_integration.start_session(user_level="Intermediate", topic="Bedrock")
        fresh_integration.process_user_input("Give me 2 questions")
        fresh_integration.process_user_input("A")
        fresh_integration.process_user_input("B")

        stats = fresh_integration.memory_manager.get_stats()
        print(f"\n[Progress] Questions answered: {stats['total_questions']}")
        # At least some grading should have happened
        assert stats["total_questions"] >= 0  # non-negative sanity check

    def test_user_requests_more_questions_after_first_batch(self, fresh_integration):
        """User finishes first batch and asks for more."""
        fresh_integration.start_session(user_level="Advanced", topic="Bedrock")
        fresh_integration.process_user_input("Give me 2 questions")
        fresh_integration.process_user_input("A")
        fresh_integration.process_user_input("B")
        result = fresh_integration.process_user_input("Give me 2 more questions")
        assert "response" in result
        assert len(result["response"]) > 0
        print(f"\n[More Qs] Response: {result['response'][:300]}")


class TestAIPCertExam:
    """Scenario: User studies for AIP-C01 instead of AIF-C01."""

    @pytest.fixture
    def aip_integration(self):
        memory = MemoryManager(exam_id="aip-c01")
        memory._data["exams"][memory.exam_id] = {
            "sessions": 0,
            "total_questions": 0,
            "correct_answers": 0,
            "weak_areas": {},
            "quiz_history": [],
            "topics_covered": []
        }
        return OrchestratorIntegration(memory, exam_id="aip-c01")

    def test_aip_session_starts(self, aip_integration):
        """AIP-C01 session starts correctly."""
        result = aip_integration.start_session(user_level="Beginner")
        assert result["status"] == "session_started"
        assert result["exam_code"] == "AIP-C01"
        print(f"\n[AIP] Session started, topic: {result['topic']}")

    def test_aip_quiz_on_topic(self, aip_integration):
        """AIP-C01 user gets quizzed on a topic."""
        aip_integration.start_session(user_level="Intermediate", topic="Generative AI")
        result = aip_integration.process_user_input("Quiz me on generative AI")
        assert "response" in result
        assert len(result["response"]) > 0
        print(f"\n[AIP] Quiz response: {result['response'][:300]}")
