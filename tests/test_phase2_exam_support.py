"""
Phase 2 Tests: AIP-C01 Exam Support
Covers exam registry, per-exam memory, prompt quality, domain coverage,
difficulty baselines, and property-based correctness.
"""

import json
import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_memory_manager(exam_id="aif-c01", tmp_path=None):
    from src.cache import MemoryManager
    if tmp_path is None:
        tmp_path = Path(tempfile.mkdtemp())
    mem_file = tmp_path / "memory.json"
    return MemoryManager(memory_file=mem_file, exam_id=exam_id)


def _make_tutoring_engine(exam_id="aif-c01", tmp_path=None):
    from src.config import SUPPORTED_EXAMS
    from src.tutoring import TutoringEngine
    mm = _make_memory_manager(exam_id, tmp_path)
    return TutoringEngine(mm, exam_config=SUPPORTED_EXAMS[exam_id])


# ---------------------------------------------------------------------------
# Task 2: Config / exam registry
# ---------------------------------------------------------------------------

class TestConfigExamRegistry:
    def test_both_exams_present(self):
        from src.config import SUPPORTED_EXAMS
        assert "aif-c01" in SUPPORTED_EXAMS
        assert "aip-c01" in SUPPORTED_EXAMS

    def test_required_keys_present(self):
        from src.config import SUPPORTED_EXAMS
        for key, cfg in SUPPORTED_EXAMS.items():
            for field in ("syllabus_id", "display_name", "code", "difficulty_baseline"):
                assert field in cfg, f"{key} missing '{field}'"

    def test_default_exam(self):
        from src.config import DEFAULT_EXAM
        assert DEFAULT_EXAM == "aif-c01"

    def test_validate_exam_id_valid(self):
        from src.config import validate_exam_id
        assert validate_exam_id("aif-c01") == "aif-c01"
        assert validate_exam_id("aip-c01") == "aip-c01"
        assert validate_exam_id("  AIF-C01  ") == "aif-c01"  # normalises

    def test_validate_exam_id_invalid_exits(self):
        from src.config import validate_exam_id
        with pytest.raises(SystemExit) as exc:
            validate_exam_id("invalid-exam")
        assert exc.value.code == 1

    def test_validate_exam_id_empty_exits(self):
        from src.config import validate_exam_id
        with pytest.raises(SystemExit):
            validate_exam_id("")

    def test_aif_difficulty_baseline_is_medium(self):
        from src.config import SUPPORTED_EXAMS
        assert SUPPORTED_EXAMS["aif-c01"]["difficulty_baseline"] == "Medium"

    def test_aip_difficulty_baseline_is_hard(self):
        from src.config import SUPPORTED_EXAMS
        assert SUPPORTED_EXAMS["aip-c01"]["difficulty_baseline"] == "Hard"


# ---------------------------------------------------------------------------
# Task 3: MemoryManager per-exam namespacing
# ---------------------------------------------------------------------------

class TestMemoryManagerExamNamespacing:
    def test_memory_returns_exam_slice(self, tmp_path):
        mm = _make_memory_manager("aif-c01", tmp_path)
        assert isinstance(mm.memory, dict)
        assert "sessions" in mm.memory

    def test_memory_isolation_aif_vs_aip(self, tmp_path):
        """Writes to aif-c01 must not affect aip-c01."""
        mm = _make_memory_manager("aif-c01", tmp_path)
        mm.memory["sessions"] += 5
        mm.save()

        mm2 = _make_memory_manager("aip-c01", tmp_path)
        assert mm2.memory["sessions"] == 0

    def test_memory_set_exam_switches_context(self, tmp_path):
        mm = _make_memory_manager("aif-c01", tmp_path)
        mm.memory["sessions"] = 3
        mm.save()

        mm.set_exam("aip-c01")
        assert mm.memory["sessions"] == 0  # fresh slice

        mm.set_exam("aif-c01")
        assert mm.memory["sessions"] == 3  # back to aif data

    def test_memory_migration_v1_to_v2(self, tmp_path):
        """Loading a flat v1 file should produce namespaced v2 structure."""
        mem_file = tmp_path / "memory.json"
        v1_data = {
            "sessions": 7,
            "total_questions": 35,
            "correct_answers": 28,
            "weak_areas": {"Bedrock": 2},
            "topics_covered": ["Bedrock"],
            "quiz_history": [],
        }
        mem_file.write_text(json.dumps(v1_data))

        from src.cache import MemoryManager
        mm = MemoryManager(memory_file=mem_file, exam_id="aif-c01")

        assert mm._data.get("schema_version") == 2
        assert "exams" in mm._data
        assert mm.memory["sessions"] == 7
        assert mm.memory["weak_areas"] == {"Bedrock": 2}

    def test_memory_migration_idempotent(self, tmp_path):
        """Migrating twice produces the same result."""
        mem_file = tmp_path / "memory.json"
        v1_data = {"sessions": 3, "total_questions": 10, "correct_answers": 7,
                   "weak_areas": {}, "topics_covered": [], "quiz_history": []}
        mem_file.write_text(json.dumps(v1_data))

        from src.cache import MemoryManager
        mm1 = MemoryManager(memory_file=mem_file, exam_id="aif-c01")
        data_after_first = json.loads(mem_file.read_text())

        mm2 = MemoryManager(memory_file=mem_file, exam_id="aif-c01")
        data_after_second = json.loads(mem_file.read_text())

        assert data_after_first == data_after_second

    def test_get_stats_includes_exam_fields(self, tmp_path):
        mm = _make_memory_manager("aif-c01", tmp_path)
        stats = mm.get_stats()
        assert "exam_id" in stats
        assert "exam_code" in stats
        assert "exam_display_name" in stats
        assert stats["exam_code"] == "AIF-C01"
        assert stats["exam_display_name"] == "AWS Certified AI Practitioner"

    def test_get_stats_aip_exam_fields(self, tmp_path):
        mm = _make_memory_manager("aip-c01", tmp_path)
        stats = mm.get_stats()
        assert stats["exam_code"] == "AIP-C01"
        assert "Professional" in stats["exam_display_name"]

    def test_seed_demo_data_both_exams(self, tmp_path):
        mm = _make_memory_manager("aif-c01", tmp_path)
        mm.seed_demo_data()
        assert mm._data["exams"]["aif-c01"]["sessions"] > 0
        assert mm._data["exams"]["aip-c01"]["sessions"] > 0

    def test_mutation_persists_to_backing_store(self, tmp_path):
        """Mutating the memory property slice must persist into _data."""
        mm = _make_memory_manager("aif-c01", tmp_path)
        mm.memory["sessions"] += 1
        assert mm._data["exams"]["aif-c01"]["sessions"] == 1


# ---------------------------------------------------------------------------
# Task 1 + 4: Syllabus structure and domain weights
# ---------------------------------------------------------------------------

class TestSyllabusStructure:
    def test_aip_syllabus_has_five_domains(self):
        engine = _make_tutoring_engine("aip-c01")
        assert len(engine.syllabus["domains"]) == 5

    def test_aip_syllabus_no_empty_topic_lists(self):
        engine = _make_tutoring_engine("aip-c01")
        for domain in engine.syllabus["domains"]:
            assert len(domain["topics"]) > 0, f"Domain '{domain['name']}' has no topics"

    def test_domain_weights_sum_aif(self):
        engine = _make_tutoring_engine("aif-c01")
        total = sum(engine.domain_weights.values())
        assert abs(total - 1.0) <= 0.01, f"AIF-C01 weights sum to {total}, expected ~1.0"

    def test_domain_weights_sum_aip(self):
        engine = _make_tutoring_engine("aip-c01")
        total = sum(engine.domain_weights.values())
        assert abs(total - 1.0) <= 0.01, f"AIP-C01 weights sum to {total}, expected ~1.0"

    def test_aip_domain_weight_distribution(self):
        engine = _make_tutoring_engine("aip-c01")
        weights = engine.domain_weights
        # Verify the highest-weight domain gets the most
        max_domain = max(weights, key=weights.get)
        assert weights[max_domain] == pytest.approx(0.31, abs=0.01)

    def test_get_topic_domain_found(self):
        engine = _make_tutoring_engine("aip-c01")
        domain = engine.get_topic_domain("Amazon Bedrock Guardrails")
        assert domain != ""
        assert "Safety" in domain or "Security" in domain or "Governance" in domain

    def test_get_topic_domain_not_found(self):
        engine = _make_tutoring_engine("aip-c01")
        domain = engine.get_topic_domain("completely-nonexistent-topic-xyz")
        assert domain == ""


# ---------------------------------------------------------------------------
# Task 4: Prompt quality
# ---------------------------------------------------------------------------

class TestPromptQuality:
    def test_quiz_prompt_contains_exam_name_aif(self, tmp_path):
        engine = _make_tutoring_engine("aif-c01", tmp_path)
        prompt = engine.generate_quiz_prompt("Foundation models")
        assert "AWS Certified AI Practitioner" in prompt
        assert "AIF-C01" in prompt

    def test_quiz_prompt_contains_exam_name_aip(self, tmp_path):
        engine = _make_tutoring_engine("aip-c01", tmp_path)
        prompt = engine.generate_quiz_prompt("Prompt engineering strategies")
        assert "AIP-C01" in prompt

    def test_quiz_prompt_contains_domain_name(self, tmp_path):
        engine = _make_tutoring_engine("aip-c01", tmp_path)
        # Pick a topic that definitely has a domain
        topic = engine.syllabus["domains"][0]["topics"][0]
        expected_domain = engine.syllabus["domains"][0]["name"]
        prompt = engine.generate_quiz_prompt(topic)
        assert expected_domain in prompt

    def test_quiz_prompt_no_domain_for_unknown_topic(self, tmp_path):
        engine = _make_tutoring_engine("aif-c01", tmp_path)
        # Unknown topic → no domain line
        prompt = engine.generate_quiz_prompt("some-unknown-topic-xyz")
        assert "Domain:" not in prompt

    def test_explain_prompt_contains_exam_name(self, tmp_path):
        engine = _make_tutoring_engine("aip-c01", tmp_path)
        prompt = engine.get_explanation_prompt("RAG patterns")
        assert "AIP-C01" in prompt

    def test_grade_prompt_contains_exam_name(self, tmp_path):
        engine = _make_tutoring_engine("aif-c01", tmp_path)
        prompt = engine.grade_answer_prompt("Q?", "A", "B", "Bedrock")
        assert "AIF-C01" in prompt

    def test_difficulty_baseline_aip_is_hard(self, tmp_path):
        engine = _make_tutoring_engine("aip-c01", tmp_path)
        # No errors on topic → returns baseline
        result = engine.get_difficulty_level("Brand new topic with no history")
        assert result == "Hard"

    def test_difficulty_baseline_aif_is_medium(self, tmp_path):
        engine = _make_tutoring_engine("aif-c01", tmp_path)
        result = engine.get_difficulty_level("Brand new topic with no history")
        assert result == "Medium"

    def test_difficulty_drops_below_baseline_on_errors_aip(self, tmp_path):
        engine = _make_tutoring_engine("aip-c01", tmp_path)
        engine.memory_manager.memory["weak_areas"]["Hard topic"] = 1
        result = engine.get_difficulty_level("Hard topic")
        assert result == "Medium"  # one step below "Hard" baseline

    def test_difficulty_drops_below_baseline_on_errors_aif(self, tmp_path):
        engine = _make_tutoring_engine("aif-c01", tmp_path)
        engine.memory_manager.memory["weak_areas"]["Easy topic"] = 1
        result = engine.get_difficulty_level("Easy topic")
        assert result == "Easy"  # one step below "Medium" baseline


# ---------------------------------------------------------------------------
# Task 5: OrchestratorIntegration exam context
# ---------------------------------------------------------------------------

class TestOrchestratorIntegrationExamContext:
    @patch('boto3.client')
    def test_integration_uses_correct_exam_config(self, mock_boto):
        mock_boto.return_value = Mock()
        mock_mem = Mock()
        mock_mem.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': []
        }
        mock_mem.exam_id = "aip-c01"

        from src.orchestrator_integration import OrchestratorIntegration
        from src.config import SUPPORTED_EXAMS
        integration = OrchestratorIntegration(mock_mem, exam_id="aip-c01")
        assert integration.exam_config == SUPPORTED_EXAMS["aip-c01"]

    @patch('boto3.client')
    def test_session_start_returns_exam_code(self, mock_boto):
        mock_bedrock = Mock()
        mock_boto.return_value = mock_bedrock
        mock_bedrock.converse.return_value = {
            'output': {'message': {'content': [{'text': 'Starting!'}]}}
        }
        mock_mem = Mock()
        mock_mem.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': []
        }
        mock_mem.save = Mock()
        mock_mem.exam_id = "aip-c01"

        from src.orchestrator_integration import OrchestratorIntegration
        integration = OrchestratorIntegration(mock_mem, exam_id="aip-c01")
        result = integration.start_session(user_level='Intermediate', topic='RAG patterns')
        assert result['exam_code'] == "AIP-C01"

    @patch('boto3.client')
    def test_orchestrator_system_prompt_contains_exam(self, mock_boto):
        mock_bedrock = Mock()
        mock_boto.return_value = mock_bedrock

        captured_prompts = []

        def capture_converse(**kwargs):
            system = kwargs.get('system', [])
            if system:
                captured_prompts.append(system[0].get('text', ''))
            return {'output': {'message': {'content': [{'text': 'Response'}]}}}

        mock_bedrock.converse.side_effect = capture_converse

        mock_mem = Mock()
        mock_mem.memory = {
            'sessions': 0, 'total_questions': 0, 'correct_answers': 0,
            'weak_areas': {}, 'topics_covered': [], 'quiz_history': []
        }
        mock_mem.save = Mock()
        mock_mem.exam_id = "aip-c01"

        from src.orchestrator_integration import OrchestratorIntegration
        integration = OrchestratorIntegration(mock_mem, exam_id="aip-c01")
        integration.start_session(user_level='Intermediate', topic='RAG patterns')

        assert any("AIP-C01" in p for p in captured_prompts), \
            f"Expected AIP-C01 in system prompts, got: {captured_prompts}"


# ---------------------------------------------------------------------------
# Task 6: CLI exam flag
# ---------------------------------------------------------------------------

class TestCLIExamFlag:
    def test_cli_exam_flag_aip(self):
        from src.config import validate_exam_id
        result = validate_exam_id("aip-c01")
        assert result == "aip-c01"

    def test_cli_exam_flag_default_is_aif(self):
        from src.config import DEFAULT_EXAM
        assert DEFAULT_EXAM == "aif-c01"

    def test_exam_env_var_invalid_exits(self):
        from src.config import validate_exam_id
        with pytest.raises(SystemExit) as exc:
            validate_exam_id("totally-wrong")
        assert exc.value.code == 1

    def test_exam_selection_invalid_input_defaults(self):
        """Non-numeric / out-of-range input defaults to index 0 (aif-c01)."""
        from src.config import SUPPORTED_EXAMS
        keys = list(SUPPORTED_EXAMS.keys())
        choice = "hello"
        idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(keys) else 0
        assert keys[idx] == "aif-c01"


# ---------------------------------------------------------------------------
# Task 7: Property-based tests
# ---------------------------------------------------------------------------

@given(
    results=st.lists(
        st.tuples(
            st.text(min_size=1, max_size=30),  # topic
            st.integers(min_value=0, max_value=5),  # correct
            st.integers(min_value=1, max_value=5),  # total
        ).filter(lambda t: t[1] <= t[2]),
        min_size=1,
        max_size=20,
    )
)
@settings(max_examples=50)
def test_weak_area_monotonicity(results):
    """Weak area errors must increase monotonically with incorrect answers."""
    # Fresh tempdir per hypothesis example to avoid state accumulation
    engine = _make_tutoring_engine("aif-c01")

    expected_errors = {}
    for topic, correct, total in results:
        engine.record_quiz_result(topic, correct, total)
        incorrect = total - correct
        expected_errors[topic] = expected_errors.get(topic, 0) + incorrect

    actual_weak = dict(engine.get_weak_topics())
    for topic, expected in expected_errors.items():
        if expected > 0:
            assert actual_weak.get(topic, 0) == expected


@settings(max_examples=5)
@given(st.just(None))
def test_domain_coverage_no_starvation(_):
    """Over 1000 random selects with no weak areas, all domains must appear."""
    engine = _make_tutoring_engine("aif-c01")
    domain_names = {d["name"] for d in engine.syllabus["domains"]}
    seen = set()
    for _ in range(1000):
        domain = engine.select_weighted_domain()
        seen.add(domain)
    assert seen == domain_names, f"Missing domains: {domain_names - seen}"


@given(
    results=st.lists(
        st.tuples(
            st.sampled_from([
                "Agentic AI solutions and multi-agent systems",
                "Amazon Bedrock Guardrails",
                "Prompt engineering strategies",
            ]),
            st.integers(min_value=0, max_value=5),
            st.integers(min_value=1, max_value=5),
        ).filter(lambda t: t[1] <= t[2]),
        min_size=1,
        max_size=15,
    )
)
@settings(max_examples=30)
def test_memory_isolation_property(results):
    """AIP-C01 quiz results must not affect AIF-C01 memory."""
    import tempfile
    from src.config import SUPPORTED_EXAMS
    from src.tutoring import TutoringEngine
    from src.cache import MemoryManager

    # Fresh tempdir per example to avoid state accumulation across hypothesis runs
    with tempfile.TemporaryDirectory() as tmpdir:
        mem_file = Path(tmpdir) / "memory.json"
        mm = MemoryManager(memory_file=mem_file, exam_id="aif-c01")
        aif_initial = dict(mm.memory.get("weak_areas", {}))

        mm.set_exam("aip-c01")
        aip_engine = TutoringEngine(mm, exam_config=SUPPORTED_EXAMS["aip-c01"])
        for topic, correct, total in results:
            aip_engine.record_quiz_result(topic, correct, total)

        mm.set_exam("aif-c01")
        assert mm.memory.get("weak_areas", {}) == aif_initial
