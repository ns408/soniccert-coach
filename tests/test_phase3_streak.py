"""
Phase 3 Streak Tests — adaptive difficulty based on consecutive correct/wrong answers.
Uses plain-dict mock_memory_manager (no PropertyMock).
"""

import pytest
from unittest.mock import Mock
from src.config import SUPPORTED_EXAMS
from src.tutoring import TutoringEngine


def _make_engine(exam_id="aif-c01", memory_override=None):
    """Build a TutoringEngine with a plain-dict mock memory manager."""
    mm = Mock()
    mm.memory = memory_override if memory_override is not None else {
        'sessions': 0,
        'total_questions': 0,
        'correct_answers': 0,
        'weak_areas': {},
        'topics_covered': [],
        'quiz_history': [],
        # no 'streaks' key — setdefault handles it
    }
    mm.save = Mock()
    return TutoringEngine(mm, exam_config=SUPPORTED_EXAMS[exam_id])


class TestStreakAdaptiveDifficulty:

    def test_streak_escalates_after_three_correct(self):
        """3 correct answers on same topic → difficulty one level above baseline."""
        engine = _make_engine("aif-c01")  # baseline: Medium
        topic = "Amazon Bedrock features"
        # Record 3 all-correct rounds (1 question each)
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        assert engine.get_difficulty_level(topic) == "Hard"

    def test_streak_drops_after_two_wrong(self):
        """2 wrong answers on same topic → difficulty one level below baseline."""
        engine = _make_engine("aif-c01")  # baseline: Medium
        topic = "Amazon Bedrock features"
        engine.record_quiz_result(topic, 0, 1)
        engine.record_quiz_result(topic, 0, 1)
        assert engine.get_difficulty_level(topic) == "Easy"

    def test_streak_stays_at_hard_ceiling(self):
        """AIP-C01 (Hard baseline) + 3 correct → stays Hard (no overflow)."""
        engine = _make_engine("aip-c01")  # baseline: Hard
        topic = "Prompt engineering strategies"
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        assert engine.get_difficulty_level(topic) == "Hard"

    def test_streak_stays_at_easy_floor(self):
        """Easy baseline + 2 wrong → stays Easy (no underflow)."""
        easy_config = {
            "syllabus_id": "aws_ai_practitioner",
            "display_name": "Test Exam",
            "code": "TEST-01",
            "difficulty_baseline": "Easy",
        }
        mm = Mock()
        mm.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': [],
        }
        mm.save = Mock()
        engine = TutoringEngine(mm, exam_config=easy_config)
        topic = "some topic"
        engine.record_quiz_result(topic, 0, 1)
        engine.record_quiz_result(topic, 0, 1)
        assert engine.get_difficulty_level(topic) == "Easy"

    def test_streak_correct_resets_wrong(self):
        """2 wrong then 1 correct → wrong streak resets to 0, no longer drops."""
        engine = _make_engine("aif-c01")  # baseline: Medium
        topic = "Amazon Bedrock features"
        engine.record_quiz_result(topic, 0, 1)
        engine.record_quiz_result(topic, 0, 1)
        # At this point difficulty would be Easy; now record a correct answer
        engine.record_quiz_result(topic, 1, 1)
        # wrong streak reset → back to baseline logic (no streak escalation yet)
        level = engine.get_difficulty_level(topic)
        # correct streak is 1 (< 3), wrong streak is 0 (< 2) → baseline or weak-area logic
        assert level in ("Easy", "Medium")  # not Hard; wrong streak cleared

    def test_streak_wrong_resets_correct(self):
        """3 correct then 1 wrong → correct streak resets, no longer escalates."""
        engine = _make_engine("aif-c01")  # baseline: Medium
        topic = "Amazon Bedrock features"
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        engine.record_quiz_result(topic, 1, 1)
        # correct streak = 3 → Hard
        assert engine.get_difficulty_level(topic) == "Hard"
        # Now record a wrong answer
        engine.record_quiz_result(topic, 0, 1)
        # correct streak reset → no longer at Hard ceiling from streak
        level = engine.get_difficulty_level(topic)
        assert level != "Hard"

    def test_streak_resets_on_topic_change(self):
        """Streaks are per-topic; topic B streak unaffected by topic A answers."""
        engine = _make_engine("aif-c01")
        topic_a = "Amazon Bedrock features"
        topic_b = "Prompt engineering"
        # Build up a streak on topic A
        engine.record_quiz_result(topic_a, 1, 1)
        engine.record_quiz_result(topic_a, 1, 1)
        engine.record_quiz_result(topic_a, 1, 1)
        # Topic B has no streak — should be at baseline
        assert engine.get_difficulty_level(topic_b) == "Medium"
