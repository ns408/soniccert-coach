# Phase 3 Requirements: Agentic UX & Exam Expansion

## Overview

Build on the Phase 2 dual-exam foundation to make SonicCert Coach a more compelling hackathon demo and a more useful study tool. Phase 3 introduces:

1. **Oracle GenAI Professional (`1Z0-1127-24`)** as a third exam — demonstrates cloud-agnosticism (not AWS-locked)
2. **ExplainAgent** — a dedicated agent for on-demand concept explanations, separating explanation from grading
3. **HintAgent** — mid-question hints that scaffold learning without giving away answers
4. **Rich session report** — end-of-session summary rendered as a formatted `rich` table with performance breakdown by domain
5. **Streak-based adaptive difficulty** — auto-escalate difficulty after 3 consecutive correct answers; auto-drop after 2 consecutive incorrect

The goal: every part of the multi-agent system should be visibly agentic in the demo. Judges should see distinct agents being dispatched, not a chatbot.

---

## Current State (Phase 2 Baseline)

- Three agents: OrchestratorAgent, TutorAgent, GraderAgent, MemoryAgent
- Two exams: AIF-C01 (Medium baseline) and AIP-C01 (Hard baseline)
- Per-exam memory namespacing (v2 schema)
- Adaptive topic selection (domain-weighted + weak-area focus)
- 85 unit tests passing (mocked), 12 user-scenario tests require live AWS
- Demo mode (`--demo` flag) with pre-seeded progress data
- `rich` Panel for welcome banner; plain `print()` for everything else

---

## Requirements

### R1 — Oracle GenAI Professional Exam Support

**R1.1** Add `"oracle-genai-pro"` to `SUPPORTED_EXAMS` in `src/config.py`.
**R1.2** Create `syllabi/oracle_genai_professional.json` covering all 4 OCI GenAI Professional domains from the official exam guide (`1Z0-1127-24`):
  - Domain 1: AI Concepts and LLM Fundamentals (20%)
  - Domain 2: OCI Generative AI Service (35%)
  - Domain 3: LLM Application Development (25%)
  - Domain 4: Responsible AI and Governance (20%)

**R1.3** `difficulty_baseline` for `oracle-genai-pro` MUST be `"Medium"` (professional-level but foundationally different from AWS AIP-C01).
**R1.4** All existing exam selection flows (`--exam`, `EXAM` env var, interactive menu) MUST work for `oracle-genai-pro` without code changes — it is purely a data addition.
**R1.5** The interactive exam menu MUST list all three exams. The Oracle exam label MUST clearly show it is non-AWS (e.g., `oracle-genai-pro — OCI 2024 GenAI Professional (1Z0-1127-24)`).
**R1.6** `seed_demo_data()` MUST seed realistic starter data for Oracle GenAI Pro (1 session, 5 questions, 60% accuracy, weak area: OCI Generative AI Service).

**Why Oracle and not another AWS exam**: The architecture must demonstrate cloud-agnosticism to judges. An Oracle exam proves the system is not AWS-locked, which is a stronger extensibility signal than adding a second AWS certification.

### R2 — ExplainAgent

**R2.1** Create `src/agents/explain_agent.py` implementing a dedicated explanation agent using Nova Pro (`config.model_pro`).
**R2.2** `ExplainAgent.invoke(task)` MUST accept `{'type': 'explain_concept', 'concept': str, 'exam_name': str, 'exam_code': str, 'context': str}` and return `{'explanation': str, 'exam_code': str}`.
**R2.3** The explanation prompt MUST be exam-specific — it MUST embed the exam name and code, reference the concept in the context of that exam, and provide a real-world AWS implementation example.
**R2.4** Register `explain_concept` as a new orchestrator tool in `OrchestratorIntegration._register_tools()`, calling `ExplainAgent.invoke(...)`.
**R2.5** The orchestrator tool definition MUST include `concept`, `exam_name`, `exam_code`, and optional `context` parameters.
**R2.6** In the session loop, if the user types `explain <concept>`, the orchestrator MUST be prompted in a way that causes it to invoke the `explain_concept` tool.
**R2.7** The `[ExplainAgent working...]` / `[ExplainAgent complete]` indicator MUST appear in the tool execution path (consistent with Phase 1 agent visibility pattern).

### R3 — HintAgent

**R3.1** Create `src/agents/hint_agent.py` using Nova Lite (`config.model_lite`).
**R3.2** `HintAgent.invoke(task)` MUST accept `{'type': 'get_hint', 'question': str, 'topic': str, 'exam_code': str}` and return `{'hint': str}`.
**R3.3** Hint prompts MUST scaffold toward the answer without revealing it — they should point to a related AWS concept, service property, or elimination strategy.
**R3.4** Register `get_hint` as an orchestrator tool.
**R3.5** The tool definition MUST require `question` and `topic`; `exam_code` is optional (defaults to current session exam).
**R3.6** If the user types `hint`, `give me a hint`, or `?`, the orchestrator MUST invoke the `get_hint` tool.
**R3.7** `[HintAgent working...]` / `[HintAgent complete]` indicators MUST appear.

### R4 — Rich Session Report

**R4.1** At session end, display a formatted session report using `rich` — replacing the current plain-text summary.
**R4.2** The report MUST include a `rich.Table` with columns: Domain | Questions | Correct | Accuracy%.
**R4.3** Domain breakdown data comes from `quiz_history` in memory — each quiz result record MUST include the domain name (look up via `TutoringEngine.get_topic_domain()`).
**R4.4** The report MUST include a summary `rich.Panel` with: exam code, session duration (if tracked), total questions, overall accuracy, and top weak area (if any).
**R4.5** If fewer than 3 questions were answered, show a motivational message instead of the table ("Great start! Answer at least 3 questions to see your domain breakdown.").
**R4.6** The session report MUST be rendered by a `render_session_report(summary: dict, console: Console)` function in `src/report.py` — keeps `main.py` clean.
**R4.7** `quiz_history` records MUST be updated to include a `domain` field. When `_grade_answer_tool` runs, it MUST call `TutoringEngine.get_topic_domain(topic)` and include the domain in the record written to memory.

### R5 — Streak-Based Adaptive Difficulty

**R5.1** Track `current_streak` (consecutive correct) and `wrong_streak` (consecutive incorrect) in the active exam's memory slice.
**R5.2** After 3 consecutive correct answers on the same topic, the next question for that topic MUST be one level harder (Easy→Medium, Medium→Hard; Hard stays Hard).
**R5.3** After 2 consecutive incorrect answers on the same topic, the next question MUST be one level easier (Hard→Medium, Medium→Easy; Easy stays Easy).
**R5.4** Streak counters MUST reset when the topic changes.
**R5.5** `get_difficulty_level(topic)` in `TutoringEngine` MUST incorporate streak state (read from `memory_manager.memory`).
**R5.6** When difficulty escalates or drops, print a brief indicator: `[Difficulty ↑ Hard]` or `[Difficulty ↓ Easy]`.
**R5.7** Streak state MUST persist across sessions (stored in memory, not in-process state).

### R6 — Test Coverage

**R6.1** `ExplainAgent` MUST have unit tests: task routing, exam name in prompt, explanation in response.
**R6.2** `HintAgent` MUST have unit tests: task routing, hint does not reveal the answer verbatim.
**R6.3** Oracle GenAI Professional syllabus MUST be tested: 4 domains present, weights sum to ~1.0, no empty topic lists.
**R6.4** Session report MUST be tested: `render_session_report()` with known data produces expected domain rows; graceful handling of <3 questions.
**R6.5** Streak logic MUST be tested: escalation after 3 correct, drop after 2 incorrect, reset on topic change, persistence across `get_difficulty_level()` calls.
**R6.6** `explain_concept` and `get_hint` tools MUST be registered in integration tests (extend `test_phase3_integration.py`).
**R6.7** Total test count target: ≥110 passing.
**R6.8** All 85 existing tests MUST continue to pass.

### R7 — No Regressions

**R7.1** AIF-C01 and AIP-C01 memory files from Phase 2 MUST continue to load and operate correctly.
**R7.2** `quiz_history` records without a `domain` field MUST be handled gracefully in the session report (treat as "Unknown" domain).
**R7.3** `demo.py` MUST be updated to demonstrate the ExplainAgent: call `explain_concept` for a concept from the quiz, show the `[ExplainAgent working...]` output.
**R7.4** `--demo` must seed Oracle GenAI Professional data alongside the existing two AWS exams.

---

## Out of Scope (Phase 3)

- Voice interface: Nova Sonic is permanently blocked (AWS experimental SDK hangs on `invoke_model_with_bidirectional_stream()` — see `soniccert-coach-internal/archive/LESSONS_LEARNED.md`); voice is post-hackathon via Transcribe+Polly if pursued
- Web UI, REST API, or multi-user support
- Fine-tuning or custom model training
- Real-time multiplayer / leaderboards
- Additional exams beyond Oracle GenAI Professional
