# Phase 3 Requirements: Agentic UX & Input Safety

## Overview

Build on the Phase 2 dual-exam foundation (AIF-C01 + AIP-C01) to make SonicCert Coach a more compelling hackathon demo and a more secure, useful study tool. Phase 3 introduces:

1. **Bedrock Guardrails** — optional input safety layer via AWS Bedrock Guardrails API; env-var driven, graceful degradation when unset
2. **ExplainAgent** — a dedicated agent for on-demand concept explanations, separating explanation from grading
3. **HintAgent** — mid-question hints that scaffold learning without giving away answers
4. **Rich session report** — end-of-session summary rendered as a formatted `rich` table with performance breakdown by domain
5. **Streak-based adaptive difficulty** — auto-escalate difficulty after 3 consecutive correct answers; auto-drop after 2 consecutive incorrect

The goal: every part of the multi-agent system should be visibly agentic in the demo. Judges should see distinct agents being dispatched, not a chatbot.

---

## Current State (Phase 2 Baseline)

- Four agents: OrchestratorAgent (Nova Lite), TutorAgent (Nova Pro), GraderAgent (Nova Pro), MemoryAgent (Python)
- Two exams: AIF-C01 (Medium baseline) and AIP-C01 (Hard baseline)
- Per-exam memory namespacing (v2 schema)
- Adaptive topic selection (domain-weighted + weak-area focus)
- 85 unit tests passing (mocked), user-scenario tests require live AWS
- Demo mode (`--demo` flag) with pre-seeded progress data for both exams
- `rich` Panel for welcome banner; plain `print()` for everything else

---

## Requirements

### R1 — Bedrock Guardrails (Input Safety)

**R1.1** Add `guardrail_id` and `guardrail_version` fields to the `Config` dataclass in `src/config.py`, reading from env vars `GUARDRAIL_ID` (default `""`) and `GUARDRAIL_VERSION` (default `"DRAFT"`).
**R1.2** Add `GUARDRAIL_ID` and `GUARDRAIL_VERSION` to `.env.example` with comments explaining what they do and how to create a Guardrail in the AWS console.
**R1.3** When `config.guardrail_id` is non-empty, all `bedrock.converse()` calls in `OrchestratorAgent` MUST include:
  ```python
  guardrailConfig={
      'guardrailIdentifier': config.guardrail_id,
      'guardrailVersion': config.guardrail_version,
  }
  ```
**R1.4** When `config.guardrail_id` is empty, the system MUST behave identically to Phase 2 — no guardrail params passed, no errors.
**R1.5** Document in `README.md`: how to create a Bedrock Guardrail, what it protects against (prompt injection, topic deviation, harmful content), and which env var to set.

### R2 — ExplainAgent

**R2.1** Create `src/agents/explain_agent.py` implementing a dedicated explanation agent using Nova Pro (`config.model_pro`).
**R2.2** `ExplainAgent.invoke(task)` MUST accept `{'type': 'explain_concept', 'concept': str, 'exam_name': str, 'exam_code': str, 'context': str}` and return `{'explanation': str, 'exam_code': str}`.
**R2.3** The explanation prompt MUST be exam-specific — it MUST embed the exam name and code, reference the concept in the context of that exam, and provide a real-world AWS implementation example.
**R2.4** Register `explain_concept` as a new orchestrator tool in `OrchestratorIntegration._register_tools()`, calling `ExplainAgent.invoke(...)`.
**R2.5** The orchestrator tool definition MUST include `concept`, `exam_name`, `exam_code`, and optional `context` parameters.
**R2.6** If the user types `explain <concept>`, the orchestrator MUST invoke the `explain_concept` tool.
**R2.7** The `[ExplainAgent working...]` / `[ExplainAgent complete]` indicator MUST appear (consistent with Phase 1 agent visibility pattern).

### R3 — HintAgent

**R3.1** Create `src/agents/hint_agent.py` using Nova Lite (`config.model_lite`).
**R3.2** `HintAgent.invoke(task)` MUST accept `{'type': 'get_hint', 'question': str, 'topic': str, 'exam_code': str}` and return `{'hint': str}`.
**R3.3** Hint prompts MUST scaffold toward the answer without revealing it — point to a related AWS concept, service property, or elimination strategy.
**R3.4** Register `get_hint` as an orchestrator tool.
**R3.5** The tool definition MUST require `question` and `topic`; `exam_code` is optional (defaults to current session exam).
**R3.6** If the user types `hint`, `give me a hint`, or `?`, the orchestrator MUST invoke the `get_hint` tool.
**R3.7** `[HintAgent working...]` / `[HintAgent complete]` indicators MUST appear.

### R4 — Rich Session Report

**R4.1** At session end, display a formatted session report using `rich` — replacing the current plain-text summary.
**R4.2** The report MUST include a `rich.Table` with columns: Domain | Questions | Correct | Accuracy%.
**R4.3** Domain breakdown data comes from `quiz_history` in memory — each quiz result record MUST include the domain name (look up via `TutoringEngine.get_topic_domain()`).
**R4.4** The report MUST include a summary `rich.Panel` with: exam code, total questions, overall accuracy, and top weak area (if any).
**R4.5** If fewer than 3 questions were answered, show a motivational message instead of the table.
**R4.6** The session report MUST be rendered by a `render_session_report(summary: dict, console: Console)` function in `src/report.py` — keeps `main.py` clean.
**R4.7** `quiz_history` records MUST be updated to include a `domain` field. When `_grade_answer_tool` runs, it MUST call `TutoringEngine.get_topic_domain(topic)` and include the domain in the record written to memory.

### R5 — Streak-Based Adaptive Difficulty

**R5.1** Track `current_streak` (consecutive correct) and `wrong_streak` (consecutive incorrect) per topic in the active exam's memory slice under `"streaks": {"topic": {"correct": 0, "wrong": 0}}`.
**R5.2** After 3 consecutive correct answers on the same topic, the next question MUST be one level harder (Easy→Medium, Medium→Hard; Hard stays Hard).
**R5.3** After 2 consecutive incorrect answers on the same topic, the next question MUST be one level easier (Hard→Medium, Medium→Easy; Easy stays Easy).
**R5.4** Streak counters MUST reset when the topic changes.
**R5.5** `get_difficulty_level(topic)` in `TutoringEngine` MUST incorporate streak state.
**R5.6** When difficulty escalates or drops, print: `[Difficulty ↑ Hard]` or `[Difficulty ↓ Easy]`.
**R5.7** Streak state MUST persist across sessions (stored in memory).

### R6 — Test Coverage

**R6.1** `ExplainAgent` MUST have unit tests: task routing, exam name in prompt, explanation in response.
**R6.2** `HintAgent` MUST have unit tests: task routing, hint does not reveal the answer verbatim.
**R6.3** Guardrails config MUST be tested: `guardrailConfig` present in Bedrock call when `GUARDRAIL_ID` set; absent when unset.
**R6.4** Session report MUST be tested: `render_session_report()` with known data produces expected domain rows; graceful handling of <3 questions.
**R6.5** Streak logic MUST be tested: escalation after 3 correct, drop after 2 incorrect, reset on topic change, persistence across `get_difficulty_level()` calls.
**R6.6** `explain_concept` and `get_hint` tools MUST be registered in integration tests (extend `test_phase3_integration.py`).
**R6.7** Total test count target: ≥103 passing.
**R6.8** All 85 existing tests MUST continue to pass.

### R7 — No Regressions

**R7.1** AIF-C01 and AIP-C01 memory files from Phase 2 MUST continue to load and operate correctly.
**R7.2** `quiz_history` records without a `domain` field MUST be handled gracefully in the session report (treat as "Unknown" domain).
**R7.3** `demo.py` MUST be updated to demonstrate the ExplainAgent: after the first quiz exchange, simulate `"explain <concept>"` input to show `[ExplainAgent working...]`.
**R7.4** When `GUARDRAIL_ID` is not set (default in demo), `--demo` MUST work without error.

---

## Out of Scope (Phase 3)

- Additional exams: AIF-C01 and AIP-C01 are the only supported exams for the hackathon. Oracle GenAI Professional (`1Z0-1127-24`) and additional AWS exams (CLF-C02, SAP-C02, etc.) are post-hackathon — the architecture already supports them via `syllabi/` + `SUPPORTED_EXAMS`
- Voice interface: Nova Sonic is permanently blocked (AWS experimental SDK hangs on `invoke_model_with_bidirectional_stream()` — see `soniccert-coach-internal/archive/LESSONS_LEARNED.md`); voice is post-hackathon via Transcribe+Polly if pursued
- Web UI, REST API, or multi-user support
- Fine-tuning or custom model training
- Cross-certification topic connections (post-hackathon vision feature)
