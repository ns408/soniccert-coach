# Phase 3 Design: Agentic UX & Exam Expansion

## Architecture Changes

Phase 3 adds two new agents, one new module, one new syllabus, and one data field. No existing agents are replaced. The orchestrator tool registry grows from 4 to 6 tools.

```
OrchestratorAgent (Nova Lite)
├── generate_quiz    → TutorAgent (Nova Pro)      [existing]
├── grade_answer     → GraderAgent (Nova Pro)     [existing]
├── get_weak_areas   → MemoryAgent (Python)       [existing]
├── get_progress     → MemoryAgent (Python)       [existing]
├── explain_concept  → ExplainAgent (Nova Pro)    [NEW]
└── get_hint         → HintAgent (Nova Lite)      [NEW]
```

Files changed or added:

| File | Change |
|------|--------|
| `syllabi/oracle_genai_professional.json` | NEW — Oracle GenAI Professional syllabus |
| `src/config.py` | Add `oracle-genai-pro` to `SUPPORTED_EXAMS` |
| `src/cache.py` | Add streak fields to `_default_exam_memory`; update `seed_demo_data` |
| `src/tutoring.py` | Update `get_difficulty_level()` for streak state; update `record_quiz_result()` to return domain |
| `src/agents/explain_agent.py` | NEW |
| `src/agents/hint_agent.py` | NEW |
| `src/agents/__init__.py` | Export new agents |
| `src/orchestrator_integration.py` | Register 2 new tools; wire ExplainAgent + HintAgent |
| `src/report.py` | NEW — `render_session_report()` |
| `src/main.py` | Call `render_session_report()` at session end |
| `demo.py` | Add ExplainAgent demonstration block |
| `tests/test_phase3_agents.py` | NEW — ExplainAgent, HintAgent unit tests |
| `tests/test_phase3_integration.py` | Extend — new tool registration checks |
| `tests/test_phase3_report.py` | NEW — session report rendering tests |
| `tests/test_phase3_streak.py` | NEW — adaptive difficulty streak tests |
| `tests/test_phase3_oracle.py` | NEW — Oracle GenAI syllabus + integration tests |

---

## 1. Oracle GenAI Professional Syllabus

### File: `syllabi/oracle_genai_professional.json`

Follow the exact same JSON schema as `aws_ai_practitioner.json`. Use the official `1Z0-1127-24` exam guide domain percentages:

```json
{
  "exam_code": "1Z0-1127-24",
  "exam_name": "Oracle Cloud Infrastructure 2024 Generative AI Professional",
  "domains": [
    {
      "name": "AI Concepts and LLM Fundamentals",
      "weight": 0.20,
      "topics": [
        "Generative AI concepts and capabilities",
        "Large Language Models (LLMs) and transformer architecture",
        "Prompt engineering fundamentals",
        "Model training and fine-tuning basics",
        "Embeddings and vector representations",
        "Tokenization and context windows",
        "Model evaluation metrics (perplexity, BLEU, ROUGE)"
      ]
    },
    {
      "name": "OCI Generative AI Service",
      "weight": 0.35,
      "topics": [
        "OCI Generative AI service overview and architecture",
        "Pretrained foundational models on OCI",
        "Custom model fine-tuning on OCI",
        "Dedicated AI clusters and hosting",
        "OCI Generative AI API and SDK usage",
        "Batch inference and on-demand inference",
        "Model versioning and lifecycle management",
        "Cost management for OCI GenAI"
      ]
    },
    {
      "name": "LLM Application Development",
      "weight": 0.25,
      "topics": [
        "Retrieval Augmented Generation (RAG) architecture",
        "Semantic search and vector databases",
        "OCI OpenSearch and vector indexing",
        "LangChain integration with OCI",
        "Advanced prompt engineering techniques",
        "Agent-based application design",
        "Chunking strategies for document processing",
        "Reranking and hybrid search"
      ]
    },
    {
      "name": "Responsible AI and Governance",
      "weight": 0.20,
      "topics": [
        "AI ethics principles and bias mitigation",
        "Model evaluation and monitoring in production",
        "Hallucination detection and mitigation",
        "Security and privacy for GenAI applications",
        "OCI compliance and governance frameworks",
        "Explainability and transparency requirements",
        "Content moderation and safety guardrails",
        "Cost optimization for GenAI workloads"
      ]
    }
  ]
}
```

### `src/config.py` addition

```python
"oracle-genai-pro": {
    "syllabus_id": "oracle_genai_professional",
    "display_name": "OCI 2024 Generative AI Professional",
    "code": "1Z0-1127-24",
    "difficulty_baseline": "Medium",
},
```

No other code changes required — `validate_exam_id`, `select_exam()`, `MemoryManager`, and `TutoringEngine` already handle any entry in `SUPPORTED_EXAMS` generically.

**Strategic rationale**: Oracle is the only non-AWS exam — it proves the system is cloud-agnostic, which is a stronger extensibility signal to judges than adding a third AWS certification.

---

## 2. ExplainAgent

### File: `src/agents/explain_agent.py`

```python
class ExplainAgent(Agent):
    def __init__(self, bedrock_client=None):
        super().__init__(config.model_pro, bedrock_client)
        self.logger = get_logger("ExplainAgent")

    def invoke(self, task: dict, context=None) -> dict:
        concept   = task.get('concept', '')
        exam_name = task.get('exam_name', 'AWS certification')
        exam_code = task.get('exam_code', '')
        ctx       = task.get('context', '')

        prompt = self._build_prompt(concept, exam_name, exam_code, ctx)
        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.5, "maxTokens": 800}
        )
        text = response['output']['message']['content'][0]['text']
        return {'explanation': text, 'exam_code': exam_code}

    def _build_prompt(self, concept, exam_name, exam_code, context):
        ctx_line = f"\nContext: {context}" if context else ""
        return (
            f"You are a certification coach for {exam_name} ({exam_code}).{ctx_line}\n\n"
            f"Explain '{concept}' clearly and concisely:\n"
            f"1. What it is (1-2 sentences)\n"
            f"2. Why it matters for {exam_code} (1-2 sentences)\n"
            f"3. A concrete AWS example or scenario\n"
            f"4. Common exam trap or misconception to watch for\n\n"
            f"Keep it under 200 words. No markdown headers."
        )
```

### OrchestratorIntegration wiring

```python
# In __init__:
self.explain_agent = ExplainAgent(bedrock_client)

# In _register_tools():
self.orchestrator.register_tool('explain_concept', self._explain_concept_tool)

# Tool implementation:
def _explain_concept_tool(self, concept: str, context: str = '') -> dict:
    return self.explain_agent.invoke({
        'type': 'explain_concept',
        'concept': concept,
        'exam_name': self.exam_config['display_name'],
        'exam_code': self.exam_config['code'],
        'context': context,
    })
```

### Orchestrator tool definition (in `_build_tool_config`)

```python
'explain_concept': {
    'description': 'Explain a concept in depth for the current exam',
    'inputSchema': {
        'json': {
            'type': 'object',
            'properties': {
                'concept': {'type': 'string', 'description': 'Concept or term to explain'},
                'context': {'type': 'string', 'description': 'Optional: related question or quiz context'}
            },
            'required': ['concept']
        }
    }
}
```

### Agent name mapping

Add to `_handle_tool_use` `agent_names` dict:
```python
'explain_concept': 'ExplainAgent',
'get_hint': 'HintAgent',
```

---

## 3. HintAgent

### File: `src/agents/hint_agent.py`

```python
class HintAgent(Agent):
    def __init__(self, bedrock_client=None):
        super().__init__(config.model_lite, bedrock_client)
        self.logger = get_logger("HintAgent")

    def invoke(self, task: dict, context=None) -> dict:
        question  = task.get('question', '')
        topic     = task.get('topic', '')
        exam_code = task.get('exam_code', '')

        prompt = (
            f"A student studying for {exam_code} is stuck on this question:\n\n"
            f"{question}\n\n"
            f"Topic: {topic}\n\n"
            f"Give a helpful hint that points them toward the answer WITHOUT revealing it. "
            f"Suggest a relevant AWS concept, a property to consider, or an elimination strategy. "
            f"Maximum 3 sentences."
        )
        response = self.bedrock.converse(
            modelId=self.model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.4, "maxTokens": 200}
        )
        text = response['output']['message']['content'][0]['text']
        return {'hint': text}
```

### OrchestratorIntegration wiring

```python
# In __init__:
self.hint_agent = HintAgent(bedrock_client)

# In _register_tools():
self.orchestrator.register_tool('get_hint', self._get_hint_tool)

# Tool implementation:
def _get_hint_tool(self, question: str, topic: str) -> dict:
    return self.hint_agent.invoke({
        'type': 'get_hint',
        'question': question,
        'topic': topic,
        'exam_code': self.exam_config['code'],
    })
```

---

## 4. Rich Session Report

### File: `src/report.py`

```python
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from collections import defaultdict


def render_session_report(summary: dict, console: Console) -> None:
    """Render end-of-session report using rich."""
    answers = summary.get('answers', [])
    exam_code = summary.get('exam_code', 'Unknown')

    # Collect domain stats from quiz_history
    domain_stats = defaultdict(lambda: {'questions': 0, 'correct': 0})
    for answer in answers:
        domain = answer.get('domain', 'Unknown')
        domain_stats[domain]['questions'] += 1
        if answer.get('correct'):
            domain_stats[domain]['correct'] += 1

    total_q = sum(d['questions'] for d in domain_stats.values())
    total_c = sum(d['correct'] for d in domain_stats.values())
    accuracy = (total_c / total_q * 100) if total_q > 0 else 0

    # Summary panel
    weak_areas = summary.get('weak_areas', {})
    top_weak = max(weak_areas, key=weak_areas.get) if weak_areas else None
    weak_line = f"Focus area: {top_weak}" if top_weak else "No weak areas yet — keep going!"

    console.print(Panel(
        f"[bold]{exam_code}[/bold]  |  "
        f"Questions: {total_q}  |  "
        f"Accuracy: {accuracy:.0f}%\n"
        f"{weak_line}",
        title="Session Summary",
        border_style="green" if accuracy >= 70 else "yellow"
    ))

    if total_q < 3:
        console.print(
            "[dim]Answer at least 3 questions to see your domain breakdown.[/dim]"
        )
        return

    # Domain breakdown table
    table = Table(title="Domain Breakdown", show_lines=True)
    table.add_column("Domain", style="cyan", no_wrap=False)
    table.add_column("Questions", justify="right")
    table.add_column("Correct", justify="right")
    table.add_column("Accuracy", justify="right")

    for domain, stats in sorted(domain_stats.items()):
        q = stats['questions']
        c = stats['correct']
        pct = c / q * 100 if q > 0 else 0
        colour = "green" if pct >= 70 else "red"
        table.add_row(
            domain, str(q), str(c),
            f"[{colour}]{pct:.0f}%[/{colour}]"
        )

    console.print(table)
```

### Changes to `OrchestratorIntegration`

The `_grade_answer_tool` currently writes to `quiz_history` indirectly via weak_areas. It needs to also record:

```python
# After grading, append to quiz_history
domain = self.tutoring_engine.get_topic_domain(topic)
self.memory_manager.memory.setdefault('quiz_history', []).append({
    'topic': topic,
    'domain': domain,
    'correct': result.get('correct', False),
})
```

The session `answers` list (in `current_session`) should also track `correct` and `domain` so `render_session_report` can use it:

```python
self.current_session['answers'].append({
    'input': user_input,
    'response': result,
    'correct': result.get('tool_result', {}).get('correct', False) if result.get('type') == 'tool_response' else None,
    'domain': None,  # populated by grade_answer_tool path
})
```

Simplest approach: pass domain-tagged answer data in `end_session()` summary using memory's `quiz_history` for the current session (slice from start of session by index).

### Changes to `src/main.py`

Replace the plain-text session end block:

```python
# Before (plain text):
print(f"Questions answered: {summary.get('answers_count', 0)}")

# After (rich report):
from src.report import render_session_report
summary['exam_code'] = integration.exam_config['code']
summary['weak_areas'] = integration.memory_manager.memory.get('weak_areas', {})
summary['answers'] = integration.memory_manager.memory.get('quiz_history', [])[-summary.get('answers_count', 0):]
render_session_report(summary, console)
```

---

## 5. Streak-Based Adaptive Difficulty

### Memory schema addition (in `_default_exam_memory`)

```python
def _default_exam_memory(self) -> dict:
    return {
        "sessions": 0,
        "total_questions": 0,
        "correct_answers": 0,
        "weak_areas": {},
        "topics_covered": [],
        "quiz_history": [],
        "streaks": {}   # NEW: {"topic": {"correct": 0, "wrong": 0}}
    }
```

### `TutoringEngine.get_difficulty_level()` update

```python
def get_difficulty_level(self, topic: str) -> str:
    baseline = self._exam_config.get("difficulty_baseline", "Medium")
    order = ["Easy", "Medium", "Hard"]
    base_idx = order.index(baseline)

    streaks = self.memory_manager.memory.get("streaks", {}).get(topic, {})
    correct_streak = streaks.get("correct", 0)
    wrong_streak   = streaks.get("wrong", 0)

    if correct_streak >= 3:
        idx = min(base_idx + 1, 2)
    elif wrong_streak >= 2:
        idx = max(base_idx - 1, 0)
    else:
        # Fall back to weak-area logic
        error_count = self.memory_manager.memory.get("weak_areas", {}).get(topic, 0)
        if error_count == 0:
            idx = base_idx
        elif error_count <= 2:
            idx = max(base_idx - 1, 0)
        else:
            idx = max(base_idx - 1, 0)

    return order[idx]
```

### `TutoringEngine.record_quiz_result()` update

After recording correct/incorrect, update streaks:

```python
def record_quiz_result(self, topic: str, correct: int, total: int) -> None:
    # ... existing logic ...

    streaks = self.memory_manager.memory.setdefault("streaks", {})
    topic_streak = streaks.setdefault(topic, {"correct": 0, "wrong": 0})

    incorrect = total - correct
    if incorrect == 0:
        topic_streak["correct"] += correct
        topic_streak["wrong"] = 0          # reset wrong streak on any correct
    else:
        topic_streak["wrong"] += incorrect
        topic_streak["correct"] = 0        # reset correct streak on any wrong
```

### Difficulty indicator in `_generate_quiz_tool`

```python
def _generate_quiz_tool(self, topic, difficulty='Medium', num_questions=5):
    # Compute effective difficulty via TutoringEngine
    effective = self.tutoring_engine.get_difficulty_level(topic)
    if effective != difficulty:
        arrow = "↑" if ["Easy","Medium","Hard"].index(effective) > ["Easy","Medium","Hard"].index(difficulty) else "↓"
        print(f"[Difficulty {arrow} {effective}]")
        difficulty = effective
    # ... rest unchanged
```

---

## Key Constraints

### Do not break existing tests

- `_default_exam_memory()` now includes `"streaks": {}`. Existing tests that check `mm.memory["sessions"]` etc. are unaffected.
- `record_quiz_result()` signature is unchanged — only internal logic is extended.
- `conftest.py` mock `memory` dict does not need `"streaks"` added — `streaks.setdefault` handles missing key safely.

### Agent base class

All new agents follow the same `Agent` base class pattern as `TutorAgent` / `GraderAgent`:
- Call `super().__init__(model_id, bedrock_client)`
- `self.bedrock` is the Bedrock client (set by base class)
- Call `self.bedrock.converse(...)` directly (no circuit breaker needed for leaf agents — only the orchestrator uses it)

### Imports in `src/agents/__init__.py`

Add:
```python
from src.agents.explain_agent import ExplainAgent
from src.agents.hint_agent import HintAgent
```

---

## Data Flow for Explain/Hint

```
User: "explain RAG"
  → OrchestratorIntegration.process_user_input("explain RAG")
    → OrchestratorAgent._invoke_with_tools(system_prompt, "explain RAG")
      → Bedrock: model decides to call explain_concept(concept="RAG")
        → _handle_tool_use: print "[ExplainAgent working...]"
          → _explain_concept_tool(concept="RAG")
            → ExplainAgent.invoke({concept: "RAG", exam_name: ..., exam_code: ...})
              → Bedrock Nova Pro: generates explanation
            → returns {explanation: "...", exam_code: "AIF-C01"}
        → print "[ExplainAgent complete]"
      → Bedrock: formats explanation as assistant response
    → returns {type: "tool_response", tool_name: "explain_concept", response: "..."}
  → main.py: print "Assistant (used explain_concept): ..."
```

---

## Test File Summary

| File | What it tests |
|------|---------------|
| `tests/test_phase3_agents.py` | ExplainAgent prompt format, HintAgent response, both agents' task routing |
| `tests/test_phase3_report.py` | `render_session_report()` with mock data: domain table rows, <3 questions fallback, panel border colour |
| `tests/test_phase3_streak.py` | `get_difficulty_level()` with streak state; escalation/drop thresholds; streak reset on topic change |
| `tests/test_phase3_oracle.py` | Oracle GenAI syllabus: 4 domains, weights sum, `validate_exam_id("oracle-genai-pro")`, OrchestratorIntegration with oracle-genai-pro |
| `tests/test_phase3_integration.py` (extend) | `explain_concept` and `get_hint` in `orchestrator.tools`; ExplainAgent + HintAgent in integration |
