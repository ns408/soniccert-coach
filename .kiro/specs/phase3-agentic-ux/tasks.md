# Phase 3 Tasks: Agentic UX & Exam Expansion

## Prerequisites

- Phase 2 complete: 85 unit tests passing, dual-exam support (AIF-C01, AIP-C01), `MemoryManager` v2 schema
- Working: `OrchestratorAgent`, `TutorAgent`, `GraderAgent`, `MemoryAgent`, `OrchestratorIntegration`
- Key patterns to follow:
  - New agents: inherit from `src.agents.base.Agent`, use `config.model_pro` or `config.model_lite`
  - Tool registration: `OrchestratorIntegration._register_tools()` + `_build_tool_config()` in `OrchestratorAgent`
  - Agent visibility: add `'tool_name': 'AgentName'` to `agent_names` dict in `_handle_tool_use`
  - Tests: mock `boto3.client`, use `mock_memory_manager` fixture from `conftest.py`, never call live Bedrock

---

## Task List

- [ ] 1. Add Oracle GenAI Professional exam (syllabus + config)
  - [ ] 1.1 Create `syllabi/oracle_genai_professional.json` — 4 domains, weights 0.20/0.35/0.25/0.20, topics per design.md; validate weights sum to 1.0 ± 0.01
  - [ ] 1.2 Add `"oracle-genai-pro"` entry to `SUPPORTED_EXAMS` in `src/config.py` (`syllabus_id: "oracle_genai_professional"`, `code: "1Z0-1127-24"`, `display_name: "OCI 2024 Generative AI Professional"`, `difficulty_baseline: "Medium"`)
  - [ ] 1.3 Update `seed_demo_data()` in `src/cache.py` to seed oracle-genai-pro data: 1 session, 5 questions, 3 correct, weak area `{"OCI Generative AI Service": 1}`
  - [ ] 1.4 Verify `python src/main.py --exam oracle-genai-pro` resolves correctly (no code changes needed beyond 1.1–1.3)
  - [ ] 1.5 Write `tests/test_phase3_oracle.py`:
    - `test_oracle_syllabus_four_domains` — loads JSON, asserts 4 domains
    - `test_oracle_domain_weights_sum` — weights sum within 0.01 of 1.0
    - `test_oracle_no_empty_topic_lists` — all domains have ≥ 1 topic
    - `test_oracle_validate_exam_id` — `validate_exam_id("oracle-genai-pro")` returns `"oracle-genai-pro"`
    - `test_oracle_difficulty_baseline_is_medium` — `SUPPORTED_EXAMS["oracle-genai-pro"]["difficulty_baseline"] == "Medium"`
    - `test_oracle_integration_init` — `OrchestratorIntegration(mock_mem, exam_id="oracle-genai-pro")` sets correct `exam_config`
    - `test_seed_demo_data_three_exams` — after `seed_demo_data()`, all three exam keys exist in `_data["exams"]`

- [ ] 2. Create `ExplainAgent`
  - [ ] 2.1 Create `src/agents/explain_agent.py` — class `ExplainAgent(Agent)`, uses `config.model_pro`
  - [ ] 2.2 Implement `invoke(task, context=None)` — accepts `{'type': 'explain_concept', 'concept', 'exam_name', 'exam_code', 'context'}`, returns `{'explanation': str, 'exam_code': str}`
  - [ ] 2.3 Implement `_build_prompt(concept, exam_name, exam_code, context)` — 4-part structure (what/why/example/trap), exam-specific, ≤200 words instruction
  - [ ] 2.4 Add `from src.agents.explain_agent import ExplainAgent` to `src/agents/__init__.py`
  - [ ] 2.5 Write `tests/test_phase3_agents.py` (ExplainAgent section):
    - `test_explain_agent_task_routing` — invoke with `type='explain_concept'`, assert response has `explanation` key
    - `test_explain_prompt_contains_exam_name` — mock Bedrock, capture prompt, assert exam_name present
    - `test_explain_prompt_contains_exam_code` — assert exam_code present in prompt
    - `test_explain_prompt_four_parts` — assert prompt contains "example" and "trap" (or "misconception")
    - `test_explain_response_has_exam_code` — assert returned dict has `exam_code` matching input

- [ ] 3. Create `HintAgent`
  - [ ] 3.1 Create `src/agents/hint_agent.py` — class `HintAgent(Agent)`, uses `config.model_lite`
  - [ ] 3.2 Implement `invoke(task, context=None)` — accepts `{'type': 'get_hint', 'question', 'topic', 'exam_code'}`, returns `{'hint': str}`
  - [ ] 3.3 Prompt MUST instruct "do not reveal the answer" and limit to 3 sentences
  - [ ] 3.4 Add `from src.agents.hint_agent import HintAgent` to `src/agents/__init__.py`
  - [ ] 3.5 Write HintAgent tests in `tests/test_phase3_agents.py`:
    - `test_hint_agent_task_routing` — invoke, assert response has `hint` key
    - `test_hint_prompt_contains_question` — mock Bedrock, assert question text in prompt
    - `test_hint_prompt_instructs_no_reveal` — assert "WITHOUT revealing" (or equivalent) in prompt
    - `test_hint_prompt_contains_topic` — assert topic present in prompt

- [ ] 4. Wire ExplainAgent and HintAgent into `OrchestratorIntegration`
  - [ ] 4.1 In `OrchestratorIntegration.__init__`, instantiate `self.explain_agent = ExplainAgent(bedrock_client)` and `self.hint_agent = HintAgent(bedrock_client)`
  - [ ] 4.2 In `_register_tools()`, register `'explain_concept'` → `self._explain_concept_tool` and `'get_hint'` → `self._get_hint_tool`
  - [ ] 4.3 Implement `_explain_concept_tool(self, concept: str, context: str = '') -> dict` — delegates to `self.explain_agent.invoke(...)`; passes `exam_name` and `exam_code` from `self.exam_config`
  - [ ] 4.4 Implement `_get_hint_tool(self, question: str, topic: str) -> dict` — delegates to `self.hint_agent.invoke(...)`; passes `exam_code` from `self.exam_config`
  - [ ] 4.5 Add `explain_concept` and `get_hint` tool definitions to `OrchestratorAgent._build_tool_config()` tool_definitions dict (see design.md for schema)
  - [ ] 4.6 Add `'explain_concept': 'ExplainAgent'` and `'get_hint': 'HintAgent'` to `agent_names` dict in `OrchestratorAgent._handle_tool_use()`
  - [ ] 4.7 Extend `tests/test_phase3_integration.py`:
    - `test_explain_concept_tool_registered` — assert `'explain_concept'` in `integration.orchestrator.tools`
    - `test_get_hint_tool_registered` — assert `'get_hint'` in `integration.orchestrator.tools`
    - `test_explain_concept_tool_calls_agent` — mock `explain_agent.invoke`, call `integration._explain_concept_tool("RAG")`, assert agent was called with correct exam context
    - `test_get_hint_tool_calls_agent` — mock `hint_agent.invoke`, call `integration._get_hint_tool("Q?", "Bedrock")`, assert agent called

- [ ] 5. Add streak-based adaptive difficulty to `TutoringEngine`
  - [ ] 5.1 Add `"streaks": {}` to `_default_exam_memory()` in `src/cache.py`
  - [ ] 5.2 Update `TutoringEngine.get_difficulty_level(topic)` — read `memory_manager.memory.get("streaks", {}).get(topic, {})`, escalate on `correct >= 3`, drop on `wrong >= 2` (see design.md for full logic)
  - [ ] 5.3 Update `TutoringEngine.record_quiz_result(topic, correct, total)` — after existing logic, update `memory_manager.memory["streaks"][topic]`: increment `correct` and reset `wrong` on all-correct; increment `wrong` and reset `correct` on any incorrect
  - [ ] 5.4 Add `print(f"[Difficulty {arrow} {effective}]")` in `OrchestratorIntegration._generate_quiz_tool` when effective difficulty differs from the `difficulty` parameter passed in
  - [ ] 5.5 Write `tests/test_phase3_streak.py`:
    - `test_streak_escalates_after_three_correct` — record 3 correct on same topic, assert `get_difficulty_level` returns one level above baseline
    - `test_streak_drops_after_two_wrong` — record 2 wrong on same topic, assert one level below baseline
    - `test_streak_stays_at_hard_ceiling` — AIP-C01 (Hard baseline) + 3 correct → stays Hard
    - `test_streak_stays_at_easy_floor` — exam with Easy baseline + 2 wrong → stays Easy (use mock exam_config with `difficulty_baseline: "Easy"`)
    - `test_streak_correct_resets_wrong` — 2 wrong then 1 correct → wrong streak resets to 0
    - `test_streak_wrong_resets_correct` — 3 correct then 1 wrong → correct streak resets to 0
    - `test_streak_resets_on_topic_change` — streaks are per-topic; topic B streak unaffected by topic A answers

- [ ] 6. Build `src/report.py` and rich session report
  - [ ] 6.1 Create `src/report.py` with `render_session_report(summary: dict, console: Console) -> None`
  - [ ] 6.2 Implement domain breakdown `rich.Table` — columns: Domain | Questions | Correct | Accuracy%; green if ≥70%, red otherwise
  - [ ] 6.3 Implement summary `rich.Panel` — exam code, total questions, overall accuracy, top weak area; green border if ≥70%, yellow otherwise
  - [ ] 6.4 Implement <3 questions fallback — skip table, print dim motivational message
  - [ ] 6.5 Update `OrchestratorIntegration._grade_answer_tool()` — after writing to `weak_areas`, also append `{'topic': topic, 'domain': self.tutoring_engine.get_topic_domain(topic), 'correct': result.get('correct', False)}` to `memory_manager.memory.setdefault('quiz_history', [])`
  - [ ] 6.6 Update `src/main.py` end-session block — import `render_session_report` from `src.report`; build summary dict with `exam_code`, `weak_areas`, `answers` (slice of `quiz_history`); call `render_session_report(summary, console)`; remove old plain-text print statements
  - [ ] 6.7 Write `tests/test_phase3_report.py`:
    - `test_report_renders_domain_table` — call `render_session_report` with 3+ mock answers across 2 domains, assert no exception raised (render to StringIO Console)
    - `test_report_too_few_questions` — 2 answers, assert motivational fallback path (use Console(file=StringIO) to capture)
    - `test_report_green_border_high_accuracy` — 5/5 correct, assert panel uses green border
    - `test_report_yellow_border_low_accuracy` — 2/5 correct, assert panel uses yellow border
    - `test_domain_unknown_handled` — answer record without `domain` field treated as "Unknown" (no crash)

- [ ] 7. Update `demo.py` and final validation
  - [ ] 7.1 Update `demo.py` `demo_exam()` function — after the session starts and first user input is processed, add a second simulated input `"explain RAG"` (or equivalent concept for the exam) to demonstrate `ExplainAgent`
  - [ ] 7.2 Add Oracle GenAI Pro demo call: `demo_exam(exam_id='oracle-genai-pro', topic='OCI Generative AI Service', user_level='Intermediate')`
  - [ ] 7.3 Run full test suite: `python -m pytest tests/ -q --ignore=tests/test_connectivity.py --ignore=tests/test_user_scenarios.py`; ALL tests MUST pass; count MUST be ≥ 110
  - [ ] 7.4 Verify `python -m pytest tests/test_phase3_agents.py tests/test_phase3_report.py tests/test_phase3_streak.py tests/test_phase3_oracle.py -v` — all new tests pass
  - [ ] 7.5 Manual smoke tests (require live AWS credentials):
    - `python src/main.py --exam oracle-genai-pro` — verify Medium baseline difficulty, Oracle code `1Z0-1127-24` in welcome banner
    - `python src/main.py --exam aif-c01 --demo` — start session, type `explain Amazon Bedrock`, verify `[ExplainAgent working...]` appears
    - `python src/main.py --exam aif-c01 --demo` — start session, type `?` or `hint`, verify `[HintAgent working...]` appears
    - End any session, verify `rich` domain table renders correctly

---

## Critical: What NOT to change

- `conftest.py` `mock_memory_manager` fixture — the `memory` dict does NOT need `"streaks"` added; `setdefault` handles missing key safely in all streak reads
- `OrchestratorAgent._build_tool_config()` — only ADD new entries to `tool_definitions` dict; do not modify existing entries
- `MemoryManager.memory` property — no change; `"streaks"` is added to `_default_exam_memory()` only
- `Agent` base class — no changes; new agents follow existing pattern exactly
- `test_phase3_integration.py` existing tests — extend by adding new test methods; do not modify existing ones

## Verification Command

```bash
python -m pytest tests/ -q --ignore=tests/test_connectivity.py --ignore=tests/test_user_scenarios.py
```

Expected: ≥ 110 passed, 0 failed.
