# Phase 2 Design: AIP-C01 Exam Support

## Architecture Overview

Phase 2 is a targeted extension — no new agents, no new services. The changes are confined to:

1. `src/config.py` — exam registry + validation
2. `src/cache.py` (`MemoryManager`) — per-exam namespacing, migration, `get_stats()` update
3. `src/tutoring.py` (`TutoringEngine`) — exam-aware prompts, difficulty baseline, domain grounding
4. `src/orchestrator_integration.py` — exam context wiring, `start_session()` return value
5. `src/main.py` — exam selection UI, CLI flag, `rich` formatting
6. `demo.py` — explicit exam_id, dual-exam demo
7. `tests/` — new file `test_phase2_exam_support.py`, updated `conftest.py`

No new AWS services. One new Python dependency: `hypothesis>=6.0`.

---

## Naming Clarification (Critical)

The existing code has a naming collision that must be resolved cleanly:

| Symbol | Current meaning | After Phase 2 |
|--------|----------------|---------------|
| `MemoryManager.memory` | plain dict attribute (the whole file) | `@property` returning active exam slice |
| `MemoryManager._data` | does not exist | new backing store (the whole file dict) |
| `TutoringEngine.memory` | `MemoryManager` instance | rename to `TutoringEngine.memory_manager` |
| `MemoryAgent.memory` | `MemoryManager` instance | rename to `MemoryAgent.memory_manager` |

Renaming `self.memory` → `self.memory_manager` in `TutoringEngine` and `MemoryAgent` eliminates the two-level access confusion (`self.memory.memory[...]` becomes `self.memory_manager.memory[...]`).

---

## Component Changes

### 1. `src/config.py`

Add an exam registry as the single source of truth.

```python
SUPPORTED_EXAMS = {
    "aif-c01": {
        "syllabus_id": "aws_ai_practitioner",
        "display_name": "AWS Certified AI Practitioner",
        "code": "AIF-C01",
        "difficulty_baseline": "Medium",
    },
    "aip-c01": {
        "syllabus_id": "aws_genai_professional",
        "display_name": "AWS Certified Generative AI Developer - Professional",
        "code": "AIP-C01",
        "difficulty_baseline": "Hard",
    },
}
DEFAULT_EXAM = "aif-c01"


def validate_exam_id(exam_id: str) -> str:
    """Validate and normalise exam ID. Raises SystemExit on invalid input."""
    normalised = exam_id.strip().lower()
    if normalised not in SUPPORTED_EXAMS:
        valid = ", ".join(SUPPORTED_EXAMS.keys())
        print(f"Error: '{exam_id}' is not a supported exam. Valid choices: {valid}")
        raise SystemExit(1)
    return normalised
```

`Config` dataclass gets one new field:

```python
exam: str = field(
    default_factory=lambda: os.getenv("EXAM", DEFAULT_EXAM).lower()
)
```

`validate_exam_id` is called in `main.py` after resolving the exam from CLI flag or env var — not inside `Config.__init__` (keeps the dataclass pure).

### 2. `src/cache.py` — `MemoryManager`

#### Internal rename

`self.memory` (plain dict) → `self._data` (backing store). The public `memory` becomes a `@property`.

#### Schema change

Old (flat, v1):
```json
{
  "sessions": 5,
  "total_questions": 25,
  "weak_areas": {},
  "topics_covered": [],
  "quiz_history": []
}
```

New (namespaced, v2):
```json
{
  "schema_version": 2,
  "exams": {
    "aif-c01": {
      "sessions": 5,
      "total_questions": 25,
      "correct_answers": 18,
      "weak_areas": {},
      "topics_covered": [],
      "quiz_history": []
    },
    "aip-c01": {
      "sessions": 0,
      "total_questions": 0,
      "correct_answers": 0,
      "weak_areas": {},
      "topics_covered": [],
      "quiz_history": []
    }
  }
}
```

#### Migration

```python
def _migrate_v1_to_v2(self, old_data: dict) -> dict:
    """Migrate flat v1 schema to namespaced v2. Non-destructive."""
    return {
        "schema_version": 2,
        "exams": {
            "aif-c01": {
                "sessions": old_data.get("sessions", 0),
                "total_questions": old_data.get("total_questions", 0),
                "correct_answers": old_data.get("correct_answers", 0),
                "weak_areas": old_data.get("weak_areas", {}),
                "topics_covered": old_data.get("topics_covered", []),
                "quiz_history": old_data.get("quiz_history", []),
            }
        }
    }
```

`_load_memory()` checks for `schema_version` key. If absent → call `_migrate_v1_to_v2()`, save immediately, log at INFO.

#### New public API

```python
class MemoryManager:
    def __init__(self, memory_file=None, exam_id="aif-c01"):
        self.exam_id = exam_id
        self.memory_file = ...
        self._data = self._load_memory()   # backing store

    @property
    def memory(self) -> dict:
        """Active exam's memory slice. Creates default if exam not yet present."""
        return self._data["exams"].setdefault(self.exam_id, self._default_exam_memory())

    def set_exam(self, exam_id: str) -> None:
        """Switch active exam context."""
        self.exam_id = exam_id

    def save(self) -> None:
        with open(self.memory_file, 'w') as f:
            json.dump(self._data, f, indent=2)

    def get_stats(self) -> dict:
        """Returns stats for the active exam, including exam identity fields."""
        mem = self.memory
        total = mem.get("total_questions", 0)
        correct = mem.get("correct_answers", 0)
        exam_config = SUPPORTED_EXAMS.get(self.exam_id, {})
        return {
            "exam_id": self.exam_id,
            "exam_code": exam_config.get("code", self.exam_id.upper()),
            "exam_display_name": exam_config.get("display_name", ""),
            "sessions": mem.get("sessions", 0),
            "total_questions": total,
            "correct_answers": correct,
            "accuracy": (correct / total * 100) if total > 0 else 0,
            "topics_covered": len(mem.get("topics_covered", [])),
            "weak_areas": len(mem.get("weak_areas", {})),
        }
```

> All existing callers of `memory_manager.memory["key"]` continue to work unchanged — they now get the active exam slice instead of the whole file, which is the correct behaviour.

> `start_session()` in `OrchestratorIntegration` does `self.memory_manager.memory['sessions'] += 1` — this still works correctly through the property (mutates the active exam slice in-place).

### 3. `src/tutoring.py` — `TutoringEngine`

#### Constructor change

```python
def __init__(self, memory_manager, exam_config: dict = None):
    self.memory_manager = memory_manager          # renamed from self.memory
    self._exam_config = exam_config or SUPPORTED_EXAMS["aif-c01"]
    exam_id = self._exam_config["syllabus_id"]    # e.g. "aws_genai_professional"
    self.syllabus = self.load_syllabus(exam_id)
    self.domain_weights = self._build_domain_weights()
```

`OrchestratorIntegration` resolves `exam_config` from `SUPPORTED_EXAMS` and passes it in.

#### Domain lookup helper (new)

```python
def get_topic_domain(self, topic: str) -> str:
    """Return the domain name for a given topic, or empty string if not found."""
    for domain in self.syllabus["domains"]:
        if topic in domain["topics"]:
            return domain["name"]
    return ""
```

#### Difficulty baseline

```python
def get_difficulty_level(self, topic: str) -> str:
    baseline = self._exam_config.get("difficulty_baseline", "Medium")
    error_count = self.memory_manager.memory.get("weak_areas", {}).get(topic, 0)
    if error_count == 0:
        return baseline
    elif error_count <= 2:
        return "Easy" if baseline == "Medium" else "Medium"
    else:
        return "Medium to Hard" if baseline == "Medium" else "Hard"
```

#### Exam-aware + domain-grounded prompts

```python
def generate_quiz_prompt(self, topic: str, num_questions: int = 5) -> str:
    difficulty = self.get_difficulty_level(topic)
    exam_name = self._exam_config["display_name"]
    exam_code = self._exam_config["code"]
    domain = self.get_topic_domain(topic)
    domain_line = f"Domain: {domain}\n" if domain else ""

    return f"""Generate {num_questions} multiple-choice questions about: {topic}

Exam: {exam_name} ({exam_code})
{domain_line}Difficulty level: {difficulty}

Requirements:
- Each question should have 4 options (A, B, C, D)
- Only one correct answer per question
- Include realistic distractors based on actual {exam_code} exam scenarios
- Focus on practical AWS implementation scenarios
- Match the specified difficulty level

Format each question as:
Q[number]: [question text]
A) [option]
B) [option]
C) [option]
D) [option]

After all questions, provide:
ANSWERS: [comma-separated correct letters, e.g., "A, C, B, D, A"]
"""
```

Same pattern for `get_explanation_prompt` and `grade_answer_prompt` — embed `exam_name`, `exam_code`, and domain.

### 4. `src/orchestrator_integration.py`

#### Constructor change

```python
def __init__(self, memory_manager, exam_id="aif-c01", bedrock_client=None):
    from src.config import SUPPORTED_EXAMS, validate_exam_id
    exam_id = validate_exam_id(exam_id)
    self.exam_config = SUPPORTED_EXAMS[exam_id]

    self.tutor = TutorAgent(bedrock_client)
    self.grader = GraderAgent(bedrock_client)
    self.memory = MemoryAgent(memory_manager)
    self.orchestrator = OrchestratorAgent(bedrock_client)
    self.tutoring_engine = TutoringEngine(memory_manager, exam_config=self.exam_config)
    self.memory_manager = memory_manager
    self._register_tools()
    self.current_session = None
    self.session_active = False
```

#### System prompt (in `_orchestrate_session`)

```python
system_prompt = (
    f"You are an expert tutor for the {self.exam_config['display_name']} "
    f"({self.exam_config['code']}) certification exam. "
    f"Help the user prepare by generating questions, grading answers, "
    f"and explaining concepts relevant to this exam."
)
```

#### `start_session()` return value

Add `exam_code` to the returned dict:

```python
return {
    'status': 'session_started',
    'user_level': user_level,
    'topic': topic,
    'exam_code': self.exam_config['code'],
    'orchestrator_response': result
}
```

### 5. `src/main.py`

#### CLI flag

```python
parser.add_argument(
    '--exam',
    choices=list(SUPPORTED_EXAMS.keys()),
    default=None,
    help='Exam to study (default: interactive selection)'
)
```

#### Exam resolution order

1. `--exam` flag → use directly
2. `EXAM` env var → use if set
3. Neither → show interactive menu

All three paths call `validate_exam_id()` before proceeding.

#### Interactive exam selection (using `rich`)

```python
from rich.panel import Panel
from rich.console import Console
from rich import print as rprint

console = Console()

def select_exam() -> str:
    console.print(Panel("[bold]Which exam are you studying for?[/bold]"))
    for i, (key, cfg) in enumerate(SUPPORTED_EXAMS.items(), 1):
        console.print(f"  [cyan]{i}.[/cyan] {cfg['code']} — {cfg['display_name']}")
    choice = input("\nEnter choice (1-2) [default: 1]: ").strip()
    keys = list(SUPPORTED_EXAMS.keys())
    idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(keys) else 0
    return keys[idx]
```

#### Welcome banner (using `rich`)

```python
exam_cfg = SUPPORTED_EXAMS[selected_exam]
console.print(Panel(
    f"[bold green]Welcome to SonicCert Coach[/bold green]\n"
    f"{exam_cfg['display_name']} ({exam_cfg['code']})",
    title="SonicCert Coach"
))
```

#### `progress` and `weak` commands

```python
elif user_input.lower() == 'progress':
    stats = integration.memory_manager.get_stats()
    print(f"\nProgress — {stats['exam_code']} ({stats['exam_display_name']})")
    ...

elif user_input.lower() == 'weak':
    stats = integration.memory_manager.get_stats()
    print(f"\nWeak areas — {stats['exam_code']}")
    ...
```

### 6. `demo.py`

Update to pass `exam_id` explicitly and show both exams:

```python
memory_manager = MemoryManager(exam_id='aif-c01')
integration = OrchestratorIntegration(memory_manager, exam_id='aif-c01')
```

Add a second block demonstrating AIP-C01 with a topic from its syllabus (e.g., `"RAG and Knowledge Bases"`).

---

## Data Flow

```
main.py
  └─ resolve exam: --exam flag | EXAM env var | interactive menu
  └─ validate_exam_id(selected_exam)
  └─ MemoryManager(exam_id=selected_exam)
  └─ OrchestratorIntegration(memory_manager, exam_id=selected_exam)
       └─ exam_config = SUPPORTED_EXAMS[exam_id]
       └─ TutoringEngine(memory_manager, exam_config=exam_config)
            └─ loads syllabi/{exam_config["syllabus_id"]}.json
            └─ builds domain_weights from JSON
            └─ get_topic_domain() for prompt grounding
       └─ OrchestratorAgent(system_prompt includes exam name + code)
       └─ all prompts embed exam_name, exam_code, domain
```

---

## Memory Migration Strategy

1. On `_load_memory()`, check for `schema_version` key in loaded JSON
2. If absent → v1 flat schema → call `_migrate_v1_to_v2()`, save immediately
3. Log at INFO: `"Migrated memory from v1 to v2 schema"`
4. If `schema_version == 2` → load normally
5. Migration is idempotent: running it twice produces the same result

---

## Correctness Properties (for PBT)

**P1 — Memory isolation**: For any sequence of quiz results recorded under exam A, the memory state of exam B is unchanged.

**P2 — Migration idempotency**: Migrating a v1 file twice produces the same result as migrating once.

**P3 — Domain weight sum**: For any loaded syllabus, `sum(domain_weights.values())` is within 0.01 of 1.0.

**P4 — Exam prompt containment**: For any valid exam config, the generated quiz/explain/grade prompts MUST contain the exam's `display_name` and `code`.

**P5 — Weak area monotonicity**: Recording an incorrect answer for topic T MUST increase `weak_areas[T]` by exactly `(total - correct)`.

**P6 — Topic selection coverage**: Over N=1000 random topic selections with no weak areas, every domain MUST be selected at least once (no domain starvation).

**P7 — Domain grounding**: For any topic in the syllabus, `get_topic_domain(topic)` MUST return a non-empty string matching one of the syllabus domain names.

---

## Test Plan

New file: `tests/test_phase2_exam_support.py`

| Test | Type | Covers |
|------|------|--------|
| `test_exam_selection_valid` | unit | R1.1, R1.2 |
| `test_exam_selection_invalid_exits` | unit | R1.6 |
| `test_exam_env_var_invalid_exits` | unit | R1.6, R7.4 |
| `test_cli_exam_flag_aip` | unit | R1.5 |
| `test_cli_exam_flag_default_is_aif` | unit | R1.5 |
| `test_memory_isolation_aif_vs_aip` | unit | P1, R2.1 |
| `test_memory_migration_v1_to_v2` | unit | P2, R2.3 |
| `test_memory_migration_idempotent` | unit | P2 |
| `test_memory_set_exam_switches_context` | unit | R2.4 |
| `test_get_stats_includes_exam_fields` | unit | R2.6 |
| `test_seed_demo_data_both_exams` | unit | R2.5 |
| `test_domain_weights_sum_aif` | unit | P3 |
| `test_domain_weights_sum_aip` | unit | P3 |
| `test_quiz_prompt_contains_exam_name_aif` | unit | P4, R3.1 |
| `test_quiz_prompt_contains_exam_name_aip` | unit | P4, R3.1 |
| `test_quiz_prompt_contains_domain_name` | unit | P7, R3.6 |
| `test_explain_prompt_contains_exam_name` | unit | P4, R3.3 |
| `test_grade_prompt_contains_exam_name` | unit | P4, R3.4 |
| `test_difficulty_baseline_aip_is_hard` | unit | R3.2 |
| `test_difficulty_baseline_aif_is_medium` | unit | R3.2 |
| `test_session_start_returns_exam_code` | unit | R5.4 |
| `test_orchestrator_system_prompt_contains_exam` | unit | R3.5 |
| `test_weak_area_monotonicity` | property | P5 |
| `test_domain_coverage_no_starvation` | property | P6 |
| `test_memory_isolation_property` | property | P1 |
| `test_aip_syllabus_structure` | unit | R4.1, R4.3 |
| `test_config_exam_registry` | unit | R1.2 |

Property-based tests use `hypothesis>=6.0`.

---

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| `self.memory` rename to `self._data` breaks existing callers | The `@property` makes `memory_manager.memory` transparent — only internal `_load_memory` / `save` need updating |
| `TutoringEngine.memory` rename to `memory_manager` breaks existing tests | Update `conftest.py` mock and any test that patches `tutoring_engine.memory` |
| `start_session()` direct write `memory_manager.memory['sessions'] += 1` | Works through property (mutates active exam slice in-place) — add explicit test to confirm |
| AIP-C01 syllabus JSON may have gaps vs official guide | Task 1 validates against all 5 domain pages fetched from AWS docs |
| `hypothesis` not in requirements.txt | Task 7.1 adds `hypothesis>=6.0` |
| `demo.py` hardcodes AIF-C01 | Task 8.7 updates demo.py explicitly |
| `rich` already in requirements but unused | Task 6 uses it for banner + exam menu |
