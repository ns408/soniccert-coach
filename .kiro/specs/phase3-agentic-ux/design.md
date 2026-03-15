# Phase 3 Design: Agentic UX & Input Safety

## Architecture Changes

Phase 3 adds two new agents, one new module, guardrails wiring, and streak state. No existing agents are replaced. The orchestrator tool registry grows from 4 to 6 tools.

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
| `src/config.py` | Add `guardrail_id`, `guardrail_version` fields |
| `.env.example` | Add `GUARDRAIL_ID`, `GUARDRAIL_VERSION` entries |
| `src/agents/orchestrator_agent.py` | Pass `guardrailConfig` to `bedrock.converse()` when set |
| `src/cache.py` | Add streak fields to `_default_exam_memory`; update `seed_demo_data` |
| `src/tutoring.py` | Update `get_difficulty_level()` for streak state; update `record_quiz_result()` |
| `src/agents/explain_agent.py` | NEW |
| `src/agents/hint_agent.py` | NEW |
| `src/agents/__init__.py` | Export new agents |
| `src/orchestrator_integration.py` | Register 2 new tools; wire ExplainAgent + HintAgent |
| `src/report.py` | NEW — `render_session_report()` |
| `src/main.py` | Call `render_session_report()` at session end |
| `demo.py` | Add ExplainAgent demonstration block |
| `README.md` | Add Guardrails setup section + vision/roadmap section |
| `tests/test_phase3_agents.py` | NEW — ExplainAgent, HintAgent unit tests |
| `tests/test_phase3_integration.py` | Extend — new tool registration checks |
| `tests/test_phase3_report.py` | NEW — session report rendering tests |
| `tests/test_phase3_streak.py` | NEW — adaptive difficulty streak tests |
| `tests/test_phase3_guardrails.py` | NEW — guardrail config wiring tests |

---

## 1. Bedrock Guardrails

### `src/config.py` additions

```python
guardrail_id: str = field(
    default_factory=lambda: os.getenv("GUARDRAIL_ID", "")
)
guardrail_version: str = field(
    default_factory=lambda: os.getenv("GUARDRAIL_VERSION", "DRAFT")
)
```

### `.env.example` additions

```bash
# Optional: Bedrock Guardrails for input safety
# Create a Guardrail in the AWS Console → Bedrock → Guardrails
# Protects against: prompt injection, topic deviation, harmful content
GUARDRAIL_ID=
GUARDRAIL_VERSION=DRAFT
```

### `OrchestratorAgent` wiring

In `_invoke_with_tools()` (and any other `bedrock.converse()` call):

```python
def _build_converse_kwargs(self, messages, tools, system_prompt):
    kwargs = {
        'modelId': self.model_id,
        'messages': messages,
        'system': [{'text': system_prompt}],
        'toolConfig': tools,
        'inferenceConfig': {'temperature': 0.7, 'maxTokens': 2000},
    }
    if config.guardrail_id:
        kwargs['guardrailConfig'] = {
            'guardrailIdentifier': config.guardrail_id,
            'guardrailVersion': config.guardrail_version,
        }
    return kwargs
```

### Key constraint: Do NOT break when `GUARDRAIL_ID` is unset

`config.guardrail_id` defaults to `""` (falsy). The `if config.guardrail_id:` guard ensures zero-impact on existing behaviour and the existing 85 tests.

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

### Orchestrator tool definition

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

---

## 4. Rich Session Report

### File: `src/report.py`

```python
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from collections import defaultdict


def render_session_report(summary: dict, console: Console) -> None:
    answers = summary.get('answers', [])
    exam_code = summary.get('exam_code', 'Unknown')

    domain_stats = defaultdict(lambda: {'questions': 0, 'correct': 0})
    for answer in answers:
        domain = answer.get('domain', 'Unknown')
        domain_stats[domain]['questions'] += 1
        if answer.get('correct'):
            domain_stats[domain]['correct'] += 1

    total_q = sum(d['questions'] for d in domain_stats.values())
    total_c = sum(d['correct'] for d in domain_stats.values())
    accuracy = (total_c / total_q * 100) if total_q > 0 else 0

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
        console.print("[dim]Answer at least 3 questions to see your domain breakdown.[/dim]")
        return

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
        table.add_row(domain, str(q), str(c), f"[{colour}]{pct:.0f}%[/{colour}]")

    console.print(table)
```

---

## 5. Streak-Based Adaptive Difficulty

### Memory schema addition (in `_default_exam_memory`)

```python
"streaks": {}   # {"topic": {"correct": 0, "wrong": 0}}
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
        error_count = self.memory_manager.memory.get("weak_areas", {}).get(topic, 0)
        if error_count == 0:
            idx = base_idx
        else:
            idx = max(base_idx - 1, 0)

    return order[idx]
```

### `record_quiz_result()` streak tracking

After existing logic, update streaks dict:
```python
streaks = self.memory_manager.memory.setdefault("streaks", {})
topic_streak = streaks.setdefault(topic, {"correct": 0, "wrong": 0})
incorrect = total - correct
if incorrect == 0:
    topic_streak["correct"] += correct
    topic_streak["wrong"] = 0
else:
    topic_streak["wrong"] += incorrect
    topic_streak["correct"] = 0
```

---

## Key Constraints

- `_default_exam_memory()` gains `"streaks": {}`. Existing tests that check `mm.memory["sessions"]` are unaffected.
- `conftest.py` mock `memory` dict does NOT need `"streaks"` — `setdefault` handles it gracefully.
- All new agents follow the existing `Agent` base class pattern exactly.
- `GUARDRAIL_ID` unset = zero code path change = 85 existing tests continue to pass unchanged.

---

## Data Flow for Explain/Hint

```
User: "explain RAG"
  → OrchestratorIntegration.process_user_input("explain RAG")
    → OrchestratorAgent._invoke_with_tools(...)
      → Bedrock: model calls explain_concept(concept="RAG")
        → _handle_tool_use: print "[ExplainAgent working...]"
          → _explain_concept_tool(concept="RAG")
            → ExplainAgent.invoke({concept: "RAG", exam_name: ..., exam_code: ...})
        → print "[ExplainAgent complete]"
      → Bedrock: formats explanation as response
```

---

## Test File Summary

| File | What it tests |
|------|---------------|
| `tests/test_phase3_agents.py` | ExplainAgent prompt format, HintAgent response, task routing |
| `tests/test_phase3_report.py` | `render_session_report()` with mock data, <3 questions fallback, border colour |
| `tests/test_phase3_streak.py` | `get_difficulty_level()` with streak state, escalation/drop thresholds, reset on topic change |
| `tests/test_phase3_guardrails.py` | `guardrailConfig` present when `GUARDRAIL_ID` set; absent when unset |
| `tests/test_phase3_integration.py` (extend) | `explain_concept` and `get_hint` in `orchestrator.tools`; ExplainAgent + HintAgent in integration |
