# Phase 2 Requirements: AIP-C01 Exam Support

## Overview

Extend SonicCert Coach to support the **AWS Certified Generative AI Developer - Professional (AIP-C01)** exam alongside the existing AIF-C01 exam. The system already has the AIP-C01 syllabus (`syllabi/aws_genai_professional.json`) and the multi-agent architecture in place. Phase 2 is about wiring everything together correctly, fixing the gaps, and making the coaching experience genuinely useful for a harder, more technical exam.

---

## Current State (Phase 1 Baseline)

- Multi-agent system: OrchestratorAgent, TutorAgent, GraderAgent, MemoryAgent
- Single exam hardcoded: AIF-C01 (`aws_ai_practitioner`)
- Memory: flat per-user dict (`self.memory`), no per-exam separation
- TutoringEngine: domain-weighted topic selection, adaptive difficulty, weak-area focus
- 56 tests passing, all mocked (no live Bedrock calls in test suite)
- `main.py` hardcodes "AWS AI Practitioner" in welcome text and prompts
- `demo.py` hardcodes AIF-C01 / topic "Bedrock"

---

## Requirements

### R1 — Exam Selection at Session Start

**R1.1** The system MUST allow the user to select which exam to study for at session start.  
**R1.2** Supported exams: `AIF-C01` (AWS AI Practitioner) and `AIP-C01` (AWS Generative AI Developer - Professional).  
**R1.3** The selected exam MUST determine which syllabus is loaded into `TutoringEngine`.  
**R1.4** The selected exam MUST be stored in session state so all agents use the correct context.  
**R1.5** A `--exam` CLI flag MUST allow bypassing the interactive prompt (e.g., `python src/main.py --exam aip-c01`).  
**R1.6** If the exam value (from `--exam` flag or `EXAM` env var) is not in `SUPPORTED_EXAMS`, the system MUST print a clear error listing valid choices and exit with code 1. Silent fallback is not acceptable.

### R2 — Per-Exam Memory Isolation

**R2.1** Progress, weak areas, quiz history, and topics covered MUST be tracked separately per exam.  
**R2.2** The memory file schema MUST be extended to namespace data under exam keys (e.g., `"aif-c01": {...}, "aip-c01": {...}`).  
**R2.3** Existing flat memory files MUST be migrated to the new schema on first load (backwards compatibility). Migration MUST be logged at INFO level.  
**R2.4** `MemoryManager` MUST expose a `memory` property returning the active exam's data slice, and a `set_exam(exam_id)` method to switch context.  
**R2.5** `seed_demo_data()` MUST seed realistic data for both exams.  
**R2.6** `get_stats()` MUST include `exam_code` and `exam_display_name` in its return dict so callers can label output without needing to know the active exam separately.

### R3 — AIP-C01 Prompt Quality

**R3.1** Quiz generation prompts MUST reference the correct exam name and code (AIP-C01, not AIF-C01).  
**R3.2** The difficulty model for AIP-C01 MUST default to "Hard" baseline (professional-level exam).  
**R3.3** Explanation prompts MUST reference AIP-C01 domain context (e.g., "for the AWS Certified Generative AI Developer - Professional exam").  
**R3.4** Grading prompts MUST include the active exam name so feedback is exam-specific.  
**R3.5** The system prompt sent to the OrchestratorAgent MUST include the active exam name and level.  
**R3.6** Quiz generation prompts MUST include the topic's parent domain name (looked up from the syllabus) to ground the LLM and prevent hallucinated exam content. This is especially important for AIP-C01 where topics are highly specific (e.g., LoRA, pgvector, MCP servers).

### R4 — AIP-C01 Domain Coverage

**R4.1** Domain weights from the official exam guide MUST be respected:
  - Domain 1 (FM Integration, Data Management, and Compliance): 31%
  - Domain 2 (Implementation and Integration): 26%
  - Domain 3 (AI Safety, Security, and Governance): 20%
  - Domain 4 (Operational Efficiency and Optimization): 12%
  - Domain 5 (Testing, Validation, and Troubleshooting): 11%

**R4.2** The `TutoringEngine` already reads weights from the syllabus JSON — no code change needed here, but the JSON MUST be validated against the official guide.  
**R4.3** The `aws_genai_professional.json` syllabus MUST be verified complete and accurate against the official AIP-C01 exam guide (all 5 domains, all tasks, representative topics).

### R5 — UI / UX

**R5.1** The welcome banner MUST display the selected exam name and code, not hardcoded "AWS AI Practitioner".  
**R5.2** The `progress` command output MUST show which exam the stats are for (using `exam_code` from `get_stats()`).  
**R5.3** The `weak` command output MUST show which exam the weak areas are for.  
**R5.4** Session start confirmation MUST show exam code (e.g., `Exam: AIP-C01`).  
**R5.5** The `--demo` flag MUST seed demo data for the selected exam (or both if no exam specified).  
**R5.6** The exam selection menu and welcome banner SHOULD use `rich` (already a dependency) for formatted output — Panel for the banner, a numbered list for exam selection. This makes the demo visually distinct and polished.

### R6 — Test Coverage

**R6.1** All new code paths MUST have unit tests with mocked Bedrock (consistent with Phase 1 pattern).  
**R6.2** Exam selection logic MUST be tested: valid exams, invalid exam codes, CLI flag, default fallback, invalid env var.  
**R6.3** Memory isolation MUST be tested: writes to one exam MUST NOT affect the other.  
**R6.4** Memory migration MUST be tested: old flat schema → new namespaced schema, and idempotency.  
**R6.5** Prompt content MUST be tested: quiz/grade/explain prompts MUST contain the correct exam name AND domain name.  
**R6.6** Domain weight selection MUST be tested for AIP-C01 (weighted random within tolerance).  
**R6.7** Total test count target: ≥80 tests passing (56 existing + ~24 new).  
**R6.8** `get_stats()` MUST be tested to confirm it returns `exam_code` and `exam_display_name`.

### R7 — No Regressions

**R7.1** All 56 existing tests MUST continue to pass.  
**R7.2** AIF-C01 behaviour MUST be unchanged — existing users' memory files MUST migrate cleanly.  
**R7.3** `demo.py` MUST continue to work. It MUST be updated to pass `exam_id='aif-c01'` explicitly and demonstrate the exam selection flow.  
**R7.4** The `EXAM` env var MUST be validated at startup, not silently ignored.

---

## Out of Scope (Phase 2)

- Voice/speech interface: Nova Sonic is permanently blocked by AWS experimental SDK bug (`invoke_model_with_bidirectional_stream()` hangs indefinitely); voice is post-hackathon only, via Transcribe+Polly if pursued — see `soniccert-coach-internal/archive/LESSONS_LEARNED.md`
- Web UI or API server
- Additional exams beyond AIF-C01 and AIP-C01 (Oracle GenAI Professional added in Phase 3)
- Fine-tuning or custom model training
- Leaderboards or multi-user support
