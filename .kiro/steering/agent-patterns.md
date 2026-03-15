---
inclusion: always
---

# Multi-Agent Architecture Patterns

## Agent Roles (do not change without explicit instruction)

| Agent | Class | Owns | Uses Bedrock? |
|-------|-------|------|---------------|
| OrchestratorAgent | `src/agents/orchestrator_agent.py` | Conversation loop, tool dispatch, system prompt | Yes (Nova Pro) |
| TutorAgent | `src/agents/tutor_agent.py` | Quiz generation, concept explanation | Yes (Nova Lite) |
| GraderAgent | `src/agents/grader_agent.py` | Answer grading, feedback | Yes (Nova Lite) |
| MemoryAgent | `src/agents/memory_agent.py` | Progress tracking, weak area retrieval | No (pure Python) |

## Wiring Layer

`OrchestratorIntegration` (`src/orchestrator_integration.py`) is the **only** place that:
- Instantiates all agents
- Registers tools with `OrchestratorAgent`
- Holds session state (`current_session`, `session_active`)
- Passes `exam_config` down to `TutoringEngine`

Do NOT wire agents together anywhere else. Do NOT add agent-to-agent direct calls.

## Tool Registration Pattern

Tools are registered in `OrchestratorIntegration._register_tools()` using `orchestrator.register_tool(name, callable)`. Each tool is a method on `OrchestratorIntegration` prefixed with `_` and suffixed with `_tool`. Example: `_generate_quiz_tool`, `_grade_answer_tool`.

When adding a new tool:
1. Add the method to `OrchestratorIntegration` (prefixed `_`, suffixed `_tool`)
2. Register it in `_register_tools()`
3. Add the tool schema to `OrchestratorAgent._build_tool_config()`

## Memory Access Pattern

- `MemoryManager` is the persistence layer — holds the JSON file on disk
- `MemoryAgent` is the agent wrapper — exposes task-based interface (`invoke({'type': 'get_weak_areas'})`)
- `TutoringEngine` accesses `memory_manager.memory` directly (the active exam slice) for read-heavy operations
- `OrchestratorIntegration` accesses `memory_manager.memory` directly only for session counter increment

Do NOT add new direct `memory_manager.memory[...]` writes outside these two places.

## Exam Context Flow

Exam selection happens in `main.py` → flows into `MemoryManager(exam_id=...)` and `OrchestratorIntegration(exam_id=...)` → `OrchestratorIntegration` resolves `exam_config` from `SUPPORTED_EXAMS` → passes to `TutoringEngine(exam_config=...)`.

The exam context must be set at construction time. Do NOT add runtime exam switching mid-session.

## Bedrock Client Sharing

All agents that need Bedrock accept an optional `bedrock_client` in their constructor. `OrchestratorIntegration` creates one shared client and passes it to all agents. Do NOT create multiple Bedrock clients.

## What NOT to Do

- Do not add a new agent class without updating `OrchestratorIntegration`
- Do not call `TutorAgent` or `GraderAgent` directly from `main.py`
- Do not add LLM calls to `MemoryAgent` — it is intentionally LLM-free
- Do not use `self.memory` as a variable name for a `MemoryManager` instance — use `self.memory_manager`
