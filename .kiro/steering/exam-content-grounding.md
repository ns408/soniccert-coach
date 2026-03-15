---
inclusion: fileMatch
fileMatchPattern: "src/tutoring.py,tests/test_phase2*,src/orchestrator_integration.py"
---

# Exam Content Grounding Rules

## Core Rule

Never invent exam topics, domain names, or question content. All quiz generation, explanation, and grading prompts MUST be grounded in the loaded syllabus JSON. The LLM is the question generator — the syllabus is the source of truth for what topics and domains exist.

## Syllabus Files

| Exam | Syllabus file | Key |
|------|--------------|-----|
| AIF-C01 | `syllabi/aws_ai_practitioner.json` | `aws_ai_practitioner` |
| AIP-C01 | `syllabi/aws_genai_professional.json` | `aws_genai_professional` |

Both files have the same schema:
```json
{
  "exam": "...",
  "code": "...",
  "domains": [
    {
      "name": "Domain Name",
      "weight": "31%",
      "topics": ["topic 1", "topic 2", ...]
    }
  ]
}
```

## Prompt Grounding Requirements

Every call to `generate_quiz_prompt()` MUST include:
1. The exam `display_name` and `code` (from `exam_config`)
2. The topic's parent **domain name** (from `TutoringEngine.get_topic_domain(topic)`)

This gives the LLM enough context to generate accurate, exam-relevant questions without hallucinating content from the wrong exam or wrong domain.

Example of a correctly grounded prompt:
```
Exam: AWS Certified Generative AI Developer - Professional (AIP-C01)
Domain: Foundation Model Integration, Data Management, and Compliance
Topic: Retrieval mechanisms and chunking strategies
Difficulty: Hard
```

Example of an under-grounded prompt (do NOT do this):
```
Topic: chunking
Difficulty: Medium
```

## `get_topic_domain()` Contract

`TutoringEngine.get_topic_domain(topic: str) -> str` must:
- Search `self.syllabus["domains"]` for a domain whose `"topics"` list contains `topic`
- Return the domain `"name"` string if found
- Return `""` (empty string) if not found — never raise, never return `None`

If the topic is not in the syllabus (e.g. user typed a custom topic), the prompt should omit the domain line rather than include a wrong one.

## Topic Selection Contract

`TutoringEngine.select_quiz_topic()` must only return topics that exist in `self.syllabus`. It must never return a topic string that was invented at runtime. The only exception is when the user explicitly types a custom topic — in that case, pass it through but do not look it up in the syllabus.

## AIP-C01 Specific Notes

AIP-C01 topics are highly specific AWS service names and patterns. The LLM must be told the exact domain to avoid cross-contamination. Examples of topics that need domain grounding to generate correct questions:

- "Tool integrations and MCP servers" → Domain 2 (Implementation and Integration)
- "Amazon Bedrock Guardrails" → Domain 3 (AI Safety, Security, and Governance)  
- "Semantic caching and prompt caching" → Domain 4 (Operational Efficiency)
- "LLM-as-a-Judge evaluation techniques" → Domain 5 (Testing, Validation, and Troubleshooting)

Without domain context, the LLM may generate questions that are technically correct but test the wrong exam objective.

## What NOT to Do

- Do not hardcode topic strings in prompts — always pull from `self.syllabus`
- Do not pass `exam_id` strings into prompt templates — use `exam_config["display_name"]` and `exam_config["code"]`
- Do not skip `get_topic_domain()` for performance — it's a simple list scan, not an LLM call
- Do not add new prompt methods to `TutoringEngine` without including exam name and domain grounding
