# Phase 3 Tasks: Agentic UX & Input Safety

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

- [x] 1. Add Bedrock Guardrails support
  - [x] 1.1 Add `guardrail_id` and `guardrail_version` fields to `Config` dataclass in `src/config.py`:
    ```python
    guardrail_id: str = field(default_factory=lambda: os.getenv("GUARDRAIL_ID", ""))
    guardrail_version: str = field(default_factory=lambda: os.getenv("GUARDRAIL_VERSION", "DRAFT"))
    ```
  - [x] 1.2 Add `GUARDRAIL_ID` and `GUARDRAIL_VERSION` entries to `.env.example` with comments explaining purpose and how to create a Guardrail in the AWS Console
  - [x] 1.3 Add `_build_converse_kwargs()` helper to `OrchestratorAgent` that conditionally includes `guardrailConfig` when `config.guardrail_id` is non-empty; update all `bedrock.converse()` calls to use it
  - [x] 1.4 Write `tests/test_phase3_guardrails.py`:
    - `test_guardrail_config_passed_when_set` — patch `config.guardrail_id` to a non-empty value, assert `guardrailConfig` present in Bedrock call kwargs
    - `test_no_guardrail_config_when_unset` — `config.guardrail_id` empty (default), assert `guardrailConfig` NOT in Bedrock call kwargs
    - `test_guardrail_config_shape` — when set, assert keys `guardrailIdentifier` and `guardrailVersion` are present with correct values

- [x] 2. Create `ExplainAgent`
  - [x] 2.1 Create `src/agents/explain_agent.py` — class `ExplainAgent(Agent)`, uses `config.model_pro`
  - [x] 2.2 Implement `invoke(task, context=None)` — accepts `{'type': 'explain_concept', 'concept', 'exam_name', 'exam_code', 'context'}`, returns `{'explanation': str, 'exam_code': str}`
  - [x] 2.3 Implement `_build_prompt(concept, exam_name, exam_code, context)` — 4-part structure (what/why/example/trap), exam-specific, ≤200 words instruction
  - [x] 2.4 Add `from src.agents.explain_agent import ExplainAgent` to `src/agents/__init__.py`
  - [x] 2.5 Write `tests/test_phase3_agents.py` (ExplainAgent section):
    - `test_explain_agent_task_routing` — invoke with `type='explain_concept'`, assert response has `explanation` key
    - `test_explain_prompt_contains_exam_name` — mock Bedrock, capture prompt, assert exam_name present
    - `test_explain_prompt_contains_exam_code` — assert exam_code present in prompt
    - `test_explain_prompt_four_parts` — assert prompt contains "example" and "trap" (or "misconception")
    - `test_explain_response_has_exam_code` — assert returned dict has `exam_code` matching input

- [x] 3. Create `HintAgent`
  - [x] 3.1 Create `src/agents/hint_agent.py` — class `HintAgent(Agent)`, uses `config.model_lite`
  - [x] 3.2 Implement `invoke(task, context=None)` — accepts `{'type': 'get_hint', 'question', 'topic', 'exam_code'}`, returns `{'hint': str}`
  - [x] 3.3 Prompt MUST instruct "do not reveal the answer" and limit to 3 sentences
  - [x] 3.4 Add `from src.agents.hint_agent import HintAgent` to `src/agents/__init__.py`
  - [x] 3.5 Write HintAgent tests in `tests/test_phase3_agents.py`:
    - `test_hint_agent_task_routing` — invoke, assert response has `hint` key
    - `test_hint_prompt_contains_question` — mock Bedrock, assert question text in prompt
    - `test_hint_prompt_instructs_no_reveal` — assert "WITHOUT revealing" (or equivalent) in prompt
    - `test_hint_prompt_contains_topic` — assert topic present in prompt

- [x] 4. Wire ExplainAgent and HintAgent into `OrchestratorIntegration`
  - [x] 4.1 In `OrchestratorIntegration.__init__`, instantiate `self.explain_agent = ExplainAgent(bedrock_client)` and `self.hint_agent = HintAgent(bedrock_client)`
  - [x] 4.2 In `_register_tools()`, register `'explain_concept'` → `self._explain_concept_tool` and `'get_hint'` → `self._get_hint_tool`
  - [x] 4.3 Implement `_explain_concept_tool(self, concept: str, context: str = '') -> dict` — delegates to `self.explain_agent.invoke(...)`; passes `exam_name` and `exam_code` from `self.exam_config`
  - [x] 4.4 Implement `_get_hint_tool(self, question: str, topic: str) -> dict` — delegates to `self.hint_agent.invoke(...)`; passes `exam_code` from `self.exam_config`
  - [x] 4.5 Add `explain_concept` and `get_hint` tool definitions to `OrchestratorAgent._build_tool_config()` tool_definitions dict (see design.md for schema)
  - [x] 4.6 Add `'explain_concept': 'ExplainAgent'` and `'get_hint': 'HintAgent'` to `agent_names` dict in `OrchestratorAgent._handle_tool_use()`
  - [x] 4.7 Extend `tests/test_phase3_integration.py`:
    - `test_explain_concept_tool_registered` — assert `'explain_concept'` in `integration.orchestrator.tools`
    - `test_get_hint_tool_registered` — assert `'get_hint'` in `integration.orchestrator.tools`
    - `test_explain_concept_tool_calls_agent` — mock `explain_agent.invoke`, call `integration._explain_concept_tool("RAG")`, assert agent was called with correct exam context
    - `test_get_hint_tool_calls_agent` — mock `hint_agent.invoke`, call `integration._get_hint_tool("Q?", "Bedrock")`, assert agent called

- [x] 5. Add streak-based adaptive difficulty to `TutoringEngine`
  - [x] 5.1 Add `"streaks": {}` to `_default_exam_memory()` in `src/cache.py`
  - [x] 5.2 Update `TutoringEngine.get_difficulty_level(topic)` — read `memory_manager.memory.get("streaks", {}).get(topic, {})`, escalate on `correct >= 3`, drop on `wrong >= 2` (see design.md for full logic)
  - [x] 5.3 Update `TutoringEngine.record_quiz_result(topic, correct, total)` — after existing logic, update `memory_manager.memory[\"streaks\"][topic]`: increment `correct` and reset `wrong` on all-correct; increment `wrong` and reset `correct` on any incorrect
  - [x] 5.4 Add `print(f"[Difficulty {arrow} {effective}]")` in `OrchestratorIntegration._generate_quiz_tool` when effective difficulty differs from the `difficulty` parameter passed in
  - [x] 5.5 Write `tests/test_phase3_streak.py`:
    - `test_streak_escalates_after_three_correct` — record 3 correct on same topic, assert `get_difficulty_level` returns one level above baseline
    - `test_streak_drops_after_two_wrong` — record 2 wrong on same topic, assert one level below baseline
    - `test_streak_stays_at_hard_ceiling` — AIP-C01 (Hard baseline) + 3 correct → stays Hard
    - `test_streak_stays_at_easy_floor` — exam with Easy baseline + 2 wrong → stays Easy (use mock exam_config with `difficulty_baseline: "Easy"`)
    - `test_streak_correct_resets_wrong` — 2 wrong then 1 correct → wrong streak resets to 0
    - `test_streak_wrong_resets_correct` — 3 correct then 1 wrong → correct streak resets to 0
    - `test_streak_resets_on_topic_change` — streaks are per-topic; topic B streak unaffected by topic A answers

- [x] 6. Build `src/report.py` and rich session report
  - [x] 6.1 Create `src/report.py` with `render_session_report(summary: dict, console: Console) -> None`
  - [x] 6.2 Implement domain breakdown `rich.Table` — columns: Domain | Questions | Correct | Accuracy%; green if ≥70%, red otherwise
  - [x] 6.3 Implement summary `rich.Panel` — exam code, total questions, overall accuracy, top weak area; green border if ≥70%, yellow otherwise
  - [x] 6.4 Implement <3 questions fallback — skip table, print dim motivational message
  - [x] 6.5 Update `OrchestratorIntegration._grade_answer_tool()` — after writing to `weak_areas`, also append `{'topic': topic, 'domain': self.tutoring_engine.get_topic_domain(topic), 'correct': result.get('correct', False)}` to `memory_manager.memory.setdefault('quiz_history', [])`
  - [x] 6.6 Update `src/main.py` end-session block — import `render_session_report` from `src.report`; build summary dict with `exam_code`, `weak_areas`, `answers` (slice of `quiz_history`); call `render_session_report(summary, console)`; remove old plain-text print statements
  - [x] 6.7 Write `tests/test_phase3_report.py`:
    - `test_report_renders_domain_table` — call `render_session_report` with 3+ mock answers across 2 domains, assert no exception raised (render to StringIO Console)
    - `test_report_too_few_questions` — 2 answers, assert motivational fallback path (use Console(file=StringIO) to capture)
    - `test_report_green_border_high_accuracy` — 5/5 correct, assert panel uses green border
    - `test_report_yellow_border_low_accuracy` — 2/5 correct, assert panel uses yellow border
    - `test_domain_unknown_handled` — answer record without `domain` field treated as "Unknown" (no crash)

- [x] 7. Update `demo.py`, README, and final validation
  - [x] 7.1 Update `demo.py` `demo_exam()` function — after the session starts and first user input is processed, add a second simulated input `"explain RAG"` (or equivalent concept for the exam) to demonstrate `ExplainAgent`
  - [x] 7.2 Add Guardrails setup section to `README.md`: how to create a Bedrock Guardrail, what it protects against (prompt injection, topic deviation, harmful content), which env var to set (`GUARDRAIL_ID`)
  - [x] 7.3 Add vision/roadmap section to `README.md`: importing exam guides for any AWS cert; cross-certification topic connections; provider-agnostic topic relationships; Bedrock Guardrails for input safety
  - [x] 7.4 Run full test suite: `python -m pytest tests/ -q --ignore=tests/test_connectivity.py --ignore=tests/test_user_scenarios.py`; ALL tests MUST pass; count MUST be ≥ 103
  - [x] 7.5 Verify `python -m pytest tests/test_phase3_agents.py tests/test_phase3_report.py tests/test_phase3_streak.py tests/test_phase3_guardrails.py -v` — all new tests pass
  - [x] 7.6 Manual smoke tests (require live AWS credentials):
    - `python src/main.py --exam aif-c01 --demo` — start session, type `explain Amazon Bedrock`, verify `[ExplainAgent working...]` appears
    - `python src/main.py --exam aif-c01 --demo` — start session, type `?` or `hint`, verify `[HintAgent working...]` appears
    - End any session, verify `rich` domain table renders correctly
    - Unset `GUARDRAIL_ID`, run `python demo.py` — verify no error, no guardrail params in logs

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

Expected: ≥ 103 passed, 0 failed.
