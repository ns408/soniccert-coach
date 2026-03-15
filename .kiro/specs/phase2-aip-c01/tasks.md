# Phase 2 Tasks: AIP-C01 Exam Support

## Task List

- [ ] 1. Validate and patch `aws_genai_professional.json` syllabus
  - [ ] 1.1 Cross-check all 5 domains against official AIP-C01 exam guide (already fetched — use design.md domain pages)
  - [ ] 1.2 Verify domain weights match official percentages (31/26/20/12/11)
  - [ ] 1.3 Add any missing tasks/topics identified in the cross-check
  - [ ] 1.4 Write `test_aip_syllabus_structure` — validates JSON schema, 5 domains present, weight sum within 0.01 of 1.0, no empty topic lists

- [ ] 2. Add exam registry and validation to `src/config.py`
  - [ ] 2.1 Add `SUPPORTED_EXAMS` dict with AIF-C01 and AIP-C01 entries (display_name, code, syllabus_id, difficulty_baseline)
  - [ ] 2.2 Add `DEFAULT_EXAM = "aif-c01"`
  - [ ] 2.3 Add `validate_exam_id(exam_id)` function — normalises to lowercase, raises `SystemExit(1)` with clear message if not in `SUPPORTED_EXAMS`
  - [ ] 2.4 Add `exam` field to `Config` dataclass (reads `EXAM` env var, defaults to `DEFAULT_EXAM`)
  - [ ] 2.5 Write `test_config_exam_registry` — both exams present, all required keys exist
  - [ ] 2.6 Write `test_validate_exam_id_valid` and `test_validate_exam_id_invalid_exits`

- [ ] 3. Extend `MemoryManager` for per-exam namespacing
  - [ ] 3.1 Rename internal `self.memory` dict to `self._data` throughout `cache.py`
  - [ ] 3.2 Add `schema_version` detection in `_load_memory()` — call `_migrate_v1_to_v2()` if absent, save immediately, log at INFO
  - [ ] 3.3 Implement `_migrate_v1_to_v2(old_data)` — wraps flat data under `exams["aif-c01"]`, sets `schema_version: 2`
  - [ ] 3.4 Add `exam_id` param to `__init__` (default `"aif-c01"`)
  - [ ] 3.5 Implement `memory` as a `@property` returning `self._data["exams"].setdefault(self.exam_id, self._default_exam_memory())`
  - [ ] 3.6 Add `set_exam(exam_id: str)` method
  - [ ] 3.7 Update `get_stats()` to include `exam_id`, `exam_code`, `exam_display_name` (import `SUPPORTED_EXAMS` from config)
  - [ ] 3.8 Update `seed_demo_data()` to seed realistic data for both exams under `self._data["exams"]`
  - [ ] 3.9 Update `save()` to write `self._data` (not `self.memory`)
  - [ ] 3.10 Write `test_memory_isolation_aif_vs_aip` — write to aif-c01, assert aip-c01 unchanged
  - [ ] 3.11 Write `test_memory_migration_v1_to_v2` — load v1 file, assert v2 structure with aif-c01 data preserved
  - [ ] 3.12 Write `test_memory_migration_idempotent` — migrate twice, assert same result
  - [ ] 3.13 Write `test_memory_set_exam_switches_context` — set_exam changes which slice is returned
  - [ ] 3.14 Write `test_get_stats_includes_exam_fields` — assert exam_code and exam_display_name present
  - [ ] 3.15 Update `conftest.py` `mock_memory_manager` fixture — add `exam_id="aif-c01"` attribute and make `memory` a `PropertyMock` returning the flat dict (preserves all existing tests)

- [ ] 4. Make `TutoringEngine` exam-aware
  - [ ] 4.1 Rename `self.memory` → `self.memory_manager` throughout `tutoring.py`
  - [ ] 4.2 Change constructor to accept `exam_config: dict = None` instead of `exam_id` string; derive `syllabus_id = exam_config["syllabus_id"]`; store as `self._exam_config`
  - [ ] 4.3 Update `get_difficulty_level()` to use `self._exam_config.get("difficulty_baseline", "Medium")` as baseline
  - [ ] 4.4 Add `get_topic_domain(topic: str) -> str` — iterates syllabus domains, returns domain name for topic or `""`
  - [ ] 4.5 Update `generate_quiz_prompt()` — embed `exam_name`, `exam_code`, and `domain` (from `get_topic_domain`)
  - [ ] 4.6 Update `get_explanation_prompt()` — embed `exam_name` and `exam_code`
  - [ ] 4.7 Update `grade_answer_prompt()` — embed `exam_name` and `exam_code`
  - [ ] 4.8 Update all internal `self.memory.memory.get(...)` calls to `self.memory_manager.memory.get(...)`
  - [ ] 4.9 Write `test_quiz_prompt_contains_exam_name_aif`
  - [ ] 4.10 Write `test_quiz_prompt_contains_exam_name_aip`
  - [ ] 4.11 Write `test_quiz_prompt_contains_domain_name` — topic from syllabus, assert domain appears in prompt
  - [ ] 4.12 Write `test_explain_prompt_contains_exam_name`
  - [ ] 4.13 Write `test_grade_prompt_contains_exam_name`
  - [ ] 4.14 Write `test_difficulty_baseline_aip_is_hard` — no errors → returns "Hard"
  - [ ] 4.15 Write `test_difficulty_baseline_aif_is_medium` — no errors → returns "Medium"

- [ ] 5. Update `OrchestratorIntegration` to pass exam context
  - [ ] 5.1 Add `exam_id` param to `__init__` (default `"aif-c01"`); call `validate_exam_id(exam_id)`
  - [ ] 5.2 Resolve `self.exam_config = SUPPORTED_EXAMS[exam_id]` and pass to `TutoringEngine(memory_manager, exam_config=self.exam_config)`
  - [ ] 5.3 Update system prompt in `_orchestrate_session` to include `exam_config["display_name"]` and `exam_config["code"]`
  - [ ] 5.4 Add `exam_code` to the dict returned by `start_session()`
  - [ ] 5.5 Rename `self.memory` → `self.memory_agent` in `OrchestratorIntegration` to avoid confusion with `MemoryManager` (it holds a `MemoryAgent` instance)
  - [ ] 5.6 Write `test_orchestrator_integration_exam_context` — assert tutoring_engine has correct exam_config
  - [ ] 5.7 Write `test_session_start_returns_exam_code` — mock Bedrock, assert `exam_code` in result
  - [ ] 5.8 Write `test_orchestrator_system_prompt_contains_exam` — assert system prompt contains exam display_name

- [ ] 6. Update `src/main.py` for exam selection UX
  - [ ] 6.1 Import `SUPPORTED_EXAMS`, `validate_exam_id` from `src.config`; import `Console`, `Panel` from `rich`
  - [ ] 6.2 Add `--exam` CLI flag (`choices=list(SUPPORTED_EXAMS.keys())`, default `None`)
  - [ ] 6.3 Add `select_exam()` function — interactive numbered menu using `rich`, defaults to `aif-c01`
  - [ ] 6.4 Add exam resolution logic: `--exam` flag → `EXAM` env var → `select_exam()` interactive; call `validate_exam_id()` on result
  - [ ] 6.5 Update welcome banner to use `rich.Panel` showing exam display_name and code
  - [ ] 6.6 Update session start confirmation to print `Exam: {result['exam_code']}`
  - [ ] 6.7 Update `progress` command to print `Progress — {stats['exam_code']}` using `get_stats()`
  - [ ] 6.8 Update `weak` command to print `Weak areas — {stats['exam_code']}`
  - [ ] 6.9 Pass `exam_id=selected_exam` to both `MemoryManager(...)` and `OrchestratorIntegration(...)`
  - [ ] 6.10 Write `test_cli_exam_flag_aip` — parse `--exam aip-c01`, assert resolved exam is `aip-c01`
  - [ ] 6.11 Write `test_cli_exam_flag_default_is_aif` — no flag, assert default is `aif-c01`
  - [ ] 6.12 Write `test_exam_selection_invalid_input_defaults` — non-numeric input → defaults to index 0

- [ ] 7. Add `hypothesis` and write property-based tests
  - [ ] 7.1 Add `hypothesis>=6.0` to `requirements.txt`
  - [ ] 7.2 Write `test_weak_area_monotonicity` (P5) — `@given` any sequence of (topic, correct, total) tuples, assert `weak_areas[topic]` increases by exactly `(total - correct)` for each incorrect result
  - [ ] 7.3 Write `test_domain_coverage_no_starvation` (P6) — 1000 random `select_quiz_topic()` calls with no weak areas, assert all 5 domains appear at least once
  - [ ] 7.4 Write `test_domain_weights_sum_aif` (P3) — load AIF-C01 syllabus, assert weight sum within 0.01 of 1.0
  - [ ] 7.5 Write `test_domain_weights_sum_aip` (P3) — load AIP-C01 syllabus, assert weight sum within 0.01 of 1.0
  - [ ] 7.6 Write `test_memory_isolation_property` (P1) — `@given` any list of quiz results for aip-c01, assert aif-c01 memory unchanged

- [ ] 8. Regression check, demo update, and final validation
  - [ ] 8.1 Run full test suite — all 56 existing tests MUST pass (fix any broken by the `self.memory` → `self._data` rename)
  - [ ] 8.2 Verify new test count ≥ 80 total
  - [ ] 8.3 Update `demo.py` — pass `exam_id='aif-c01'` explicitly; add second block demonstrating AIP-C01 with topic `"RAG and Knowledge Bases"`
  - [ ] 8.4 Update `README.md` — add exam selection section, AIP-C01 mention, and 3-minute demo script showing both exams
  - [ ] 8.5 Manual smoke test: `python src/main.py --exam aif-c01` (verify banner, session start, progress/weak labels)
  - [ ] 8.6 Manual smoke test: `python src/main.py --exam aip-c01` (verify Hard baseline, AIP-C01 in prompts)
  - [ ] 8.7 Manual migration test: create a v1 `~/.soniccerts/memory.json`, run app, verify it migrates cleanly and AIF-C01 data is preserved
