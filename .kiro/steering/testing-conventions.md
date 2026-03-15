---
inclusion: always
---

# Testing Conventions

## Core Rule

All tests MUST mock Bedrock. No test should make a live AWS call. The test suite must pass without AWS credentials.

## Mock Pattern for Bedrock

Use `unittest.mock.Mock()` for the Bedrock client. The Converse API response shape is:

```python
{
    'output': {
        'message': {
            'content': [
                {'text': 'response text here'}
            ]
        }
    },
    'ResponseMetadata': {'HTTPStatusCode': 200}
}
```

For tool use responses:

```python
{
    'output': {
        'message': {
            'content': [
                {
                    'toolUse': {
                        'toolUseId': 'test-tool-id',
                        'name': 'tool_name',
                        'input': {'param': 'value'}
                    }
                }
            ]
        }
    },
    'ResponseMetadata': {'HTTPStatusCode': 200}
}
```

These fixtures are in `tests/conftest.py` as `bedrock_response_text` and `bedrock_response_tool_use`. Use them.

## MemoryManager Mock Pattern

After Phase 2, `MemoryManager.memory` is a `@property`. In tests, use a **plain dict** assigned directly — do NOT use `PropertyMock`.

**Why**: `PropertyMock` breaks in-place mutation. `mock.memory['sessions'] += 1` silently fails because each access returns a fresh dict copy, so the increment is discarded. This would cause 85+ tests to pass but give wrong results.

```python
@pytest.fixture
def mock_memory_manager():
    mock = Mock()
    mock.exam_id = "aif-c01"
    mock.memory = {          # Plain dict — NOT PropertyMock
        'sessions': 1,       # Do NOT use: type(mock).memory = PropertyMock(...)
        'total_questions': 10,   # PropertyMock breaks in-place mutation:
        'correct_answers': 8,    # mock.memory['sessions'] += 1 silently fails
        'weak_areas': {'Bedrock': 2, 'Lambda': 1},
        'topics_covered': ['Bedrock', 'Lambda'],
        'quiz_history': []
    }
    mock.save = Mock()
    mock.get_stats = Mock(return_value={
        'exam_id': 'aif-c01',
        'exam_code': 'AIF-C01',
        'exam_display_name': 'AWS Certified AI Practitioner',
        'sessions': 1,
        'total_questions': 10,
        'correct_answers': 8,
        'accuracy': 80.0,
        'topics_covered': 2,
        'weak_areas': 2,
    })
    return mock
```

**Do NOT add `"streaks"` to this fixture** — production code uses `setdefault("streaks", {})` which handles the missing key safely.

## TutoringEngine in Tests

`TutoringEngine` now takes `exam_config` dict, not `exam_id` string. Always construct with:

```python
from src.config import SUPPORTED_EXAMS
engine = TutoringEngine(mock_memory_manager, exam_config=SUPPORTED_EXAMS["aif-c01"])
```

Never pass a raw string as the second argument after Phase 2.

## File Organisation

| File | Contains |
|------|----------|
| `tests/conftest.py` | Shared fixtures only — no test logic |
| `tests/test_agents.py` | Unit tests for individual agent classes |
| `tests/test_phase2_exam_support.py` | All Phase 2 tests (exam selection, memory isolation, prompt content, PBT) |
| `tests/test_integration.py` | Integration tests for multi-agent workflows |
| `tests/test_connectivity.py` | Live connectivity checks (marked `@pytest.mark.connectivity`, skipped by default) |

## Pytest Markers

```
unit         — fast, no I/O, no Bedrock
integration  — multi-component, still mocked
connectivity — requires live AWS (skip in CI)
e2e          — full session, requires live AWS
```

Run only unit tests: `pytest -m unit`  
Run everything except live: `pytest -m "not connectivity and not e2e"`

## Property-Based Tests

Use `hypothesis`. Keep `@given` strategies simple — `st.text()`, `st.integers()`, `st.lists()`. Set `max_examples=100` for CI speed. Use `@settings(max_examples=100)` decorator.

```python
from hypothesis import given, settings, strategies as st

@given(st.lists(st.tuples(st.text(min_size=1), st.integers(0, 5), st.integers(1, 10))))
@settings(max_examples=100)
def test_weak_area_monotonicity(quiz_results):
    ...
```

## What NOT to Do

- Do not use `pytest.monkeypatch` to patch `boto3.client` globally — patch at the class level instead
- Do not write tests that depend on file system state in `~/.soniccerts/` — use `tmp_path` fixture for memory file tests
- Do not assert on exact LLM response text — assert on structure (keys present, type correct)
- Do not skip the `conftest.py` mock update when changing `MemoryManager`'s public API
