# SonicCert Coach

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![AWS Bedrock](https://img.shields.io/badge/AWS-Bedrock-orange.svg)](https://aws.amazon.com/bedrock/)
[![Amazon Nova](https://img.shields.io/badge/Amazon-Nova-purple.svg)](https://aws.amazon.com/bedrock/nova/)
[![Tests](https://img.shields.io/badge/tests-128%20passing-brightgreen.svg)](#testing)

**Multi-agent AI tutoring system for AWS certification prep, built on Amazon Bedrock with real Nova Pro + Nova Lite coordination.**

One orchestrator. Three specialist agents. Adaptive difficulty. Persistent progress tracking. 128 tests passing.

Built for the [Amazon Nova AI Hackathon](https://aws.amazon.com/events/) (Agentic AI Category)

## Background

Last year I spent 2–3 months doing back-to-back certification prep across AWS, Azure, GCP, and Oracle. Eight or nine exams. I still failed the AWS Solutions Architect Professional by 17 points. Not from lack of study, but from studying the wrong things. I'd go deep on something that interested me, burn two hours on a topic worth 2% of the exam, and move on feeling productive but not prepared. I needed something that keeps the focus tight and drills weak spots, not interesting ones.

**On the name:** SonicCert Coach was originally going to be a voice assistant. The plan was to use Amazon Nova Sonic for real-time bidirectional audio so you could just talk to it like a study partner. Hence *Sonic*.

**On the pivot:** The experimental AWS SDK (`aws_sdk_bedrock_runtime`) exposes a method called `invoke_model_with_bidirectional_stream`. After 8 hours of debugging across every SDK version, including official AWS samples, the call hangs indefinitely. boto3 doesn't support bidirectional streaming yet. It's a real bug in early-access code, not a configuration issue.

So the architecture changed: Nova Pro as the orchestrator for multi-turn reasoning and tool-use routing; Nova Lite for the three specialist agents where speed and cost matter more than reasoning depth; pure Python for grading and memory because those are deterministic problems. The name stayed.

---

## The Problem

Certification prep for AI and Cloud exams requires personalized quizzes, intelligent grading, progress tracking, and adaptive difficulty. Existing tools are either static question banks or single-agent chatbots that lack specialization.

## The Solution

SonicCert Coach is a **multi-agent system** where an orchestrator coordinates three specialist AI agents through the Bedrock Converse API tool use pattern to deliver intelligent, adaptive tutoring:

```
                  ┌─────────────────────────────────────────┐
                  │       OrchestratorAgent (Nova Pro)       │
                  │                                         │
                  │  Multi-turn reasoning + tool selection   │
                  │  Bedrock Converse API + Tool Use         │
                  │  Circuit breaker for API resilience      │
                  └───────┬──────────────┬──────────────┬───┘
                          │              │              │
             ┌────────────▼────┐  ┌──────▼──────┐  ┌───▼──────────────┐
             │  TutorAgent     │  │ ExplainAgent│  │   HintAgent      │
             │  (Nova Lite)    │  │ (Nova Lite) │  │   (Nova Lite)    │
             │                 │  │             │  │                  │
             │  Quiz           │  │  On-demand  │  │  Hints without   │
             │  generation     │  │ explanation │  │  revealing answer│
             └─────────────────┘  └─────────────┘  └──────────────────┘

                    Python tools  (no LLM, deterministic)

                  ┌──────────────────┐  ┌───────────────────────┐
                  │     Grader       │  │        Memory         │
                  │    (Python)      │  │       (Python)        │
                  │                  │  │                       │
                  │  Answer checking │  │  Progress tracking    │
                  │  (string match)  │  │  Weak-area analysis   │
                  └──────────────────┘  └───────────────────────┘

                  ┌─────────────────────────────────────────┐
                  │          AWS Bedrock Runtime             │
                  │    us-east-1 | Nova Pro + Nova Lite      │
                  └─────────────────────────────────────────┘
```

### Why Multi-Agent?

| Single-Agent Approach | SonicCert Coach |
|---|---|
| One model does everything | Specialized agents for each task |
| No separation of concerns | Orchestrator delegates to the right specialist |
| Static difficulty | 70% weak-area focus, 30% exploration |
| No memory across sessions | Persistent progress tracking |
| Simple prompt/response | Bedrock Converse API tool use pattern |

---

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Ensure AWS credentials are available (see AWS Setup below)

# Run the tutor
python -m src.main

# Demo mode (pre-seeded progress data for demonstrations)
python -m src.main --demo

# Automated demo: full adaptive-learning story, both exams
python demo.py           # live (requires AWS credentials)
python demo.py --mock    # offline, no credentials needed
```

### Demo Mode

Use `--demo` to pre-load realistic progress data so adaptive learning is visible immediately. Useful for demonstrations and presentations:

```
$ python -m src.main --demo

Demo mode: Pre-loaded with sample progress data

============================================================
Welcome to SonicCert Coach
AI & Cloud Certification Tutor
============================================================

Welcome back! Your progress so far:
  Sessions: 5  |  Questions: 25  |  Accuracy: 72%
  Suggested focus: Bedrock Guardrails (your weakest area)
```

---

## AWS Setup

The app uses the standard boto3 credential chain. Any of these work:

```bash
# Browser-based login (recommended)
aws login

# SSO profile
aws sso login --profile <your-profile>
AWS_PROFILE=<your-profile> python -m src.main

# Assume a role
source scripts/assume-role.sh <role-arn>

# Environment variables
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_SESSION_TOKEN=...
```

### Minimum Required Permissions

Only Bedrock access is needed (no S3, DynamoDB, Lambda, or other services).

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BedrockInvokeModels",
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel",
        "bedrock:InvokeModelWithResponseStream",
        "bedrock:Converse",
        "bedrock:ConverseStream"
      ],
      "Resource": [
        "arn:aws:bedrock:*::foundation-model/amazon.nova-lite-v1:0",
        "arn:aws:bedrock:*::foundation-model/amazon.nova-pro-v1:0"
      ]
    }
  ]
}
```

---

## Key Features

### Adaptive Learning Algorithm
Topics are selected using a two-stage algorithm:
1. **Domain weighting:** exam domains are picked proportionally to their real exam weight (e.g. Applications of Foundation Models at 28%)
2. **Weak-area bias:** within each domain, 70% of questions target your weakest topics, 30% explore new areas

### Agent Orchestration with Tool Use
The OrchestratorAgent uses the Bedrock Converse API tool use pattern to coordinate specialists:

| Tool | Handler | Purpose |
|------|---------|---------|
| `generate_quiz` | TutorAgent (Nova Lite) | Generate adaptive quiz questions |
| `grade_answer` | Grader (Python) | Deterministic answer checking |
| `get_weak_areas` | Memory (Python) | Identify topics needing focus |
| `get_progress` | Memory (Python) | Review cumulative statistics |
| `explain_concept` | ExplainAgent (Nova Lite) | On-demand concept explanation |
| `get_hint` | HintAgent (Nova Lite) | Hint without revealing the answer |

During a session, you can see which agent is working:
```
[TutorAgent working...]
[TutorAgent complete]
```

### Production Patterns
- **Circuit Breaker:** wraps Bedrock API calls for resilience (3 failures trips, 60s recovery)
- **Response Caching:** caches quiz generations and explanations to reduce API costs
- **Structured Logging:** JSON logs to `~/.soniccerts/logs/` for observability
- **Persistent Memory:** progress and weak areas saved across sessions to `~/.soniccerts/`

---

## Session Commands

| Command | Action |
|---------|--------|
| *(type your answer)* | Answer quiz questions |
| `progress` | View your statistics |
| `weak` | Show your weak areas |
| `help` | Show available commands |
| `quit` | End the session |

---

## Testing

```bash
# Mocked only (no AWS credentials needed)
pytest -m "not connectivity and not e2e" -q

# Full suite including live AWS connectivity checks
pytest tests/ -q --ignore=tests/test_user_scenarios.py

# E2E user scenario tests (requires AWS credentials)
pytest tests/test_user_scenarios.py -v -s
```

```
tests/test_agents.py                 23 passed
tests/test_integration.py             9 passed
tests/test_phase2_exam_support.py    38 passed
tests/test_phase3_agents.py           9 passed
tests/test_phase3_guardrails.py       3 passed
tests/test_phase3_integration.py     13 passed
tests/test_phase3_report.py           5 passed
tests/test_phase3_streak.py           7 passed
tests/test_connectivity.py           15 passed  (requires AWS)
─────────────────────────────────────────────────
Total                               128 passed
```

---

## Project Structure

```
src/
├── main.py                    # Entry point, interactive session loop
├── orchestrator_integration.py # Coordinates multi-agent system
├── tutoring.py                # Adaptive topic selection + difficulty
├── report.py                  # Session report rendering (rich)
├── cache.py                   # Response caching + memory persistence
├── circuit_breaker.py         # API resilience pattern
├── config.py                  # Exam registry, env config
├── logger.py                  # Structured JSON logging
└── agents/
    ├── base.py                # Abstract agent base class
    ├── orchestrator_agent.py  # Central coordinator (Nova Pro)
    ├── tutor_agent.py         # Quiz generation (Nova Lite)
    ├── grader_agent.py        # Answer evaluation (pure Python, no LLM)
    ├── memory_agent.py        # Progress tracking (Python, no LLM)
    ├── explain_agent.py       # Concept explanation (Nova Lite)
    └── hint_agent.py          # Hint generation (Nova Lite)

syllabi/
├── aws_ai_practitioner.json   # AIF-C01 exam structure
└── aws_ai_pro.json            # AIP-C01 exam structure

tests/                         # 128 tests, all passing
```

---

## Technical Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.12+ |
| AI Runtime | AWS Bedrock (Converse API) |
| Orchestrator Model | Amazon Nova Pro |
| Specialist Models | Amazon Nova Lite |
| Persistence | JSON (file-based) |
| Testing | pytest + Hypothesis (property-based) |

### Why Nova Pro for the Orchestrator, Nova Lite for Specialists?

The model assignment is deliberate, not arbitrary:

**OrchestratorAgent → Nova Pro**
The orchestrator handles multi-turn reasoning, tool selection, and conversation state across an entire session. It needs to decide *which* tool to call, *when*, and *with what arguments* (often across several back-and-forth turns). Nova Pro's stronger reasoning capability handles this reliably, especially when the model returns multiple tool calls in a single turn (a real Bedrock edge case we handle explicitly).

**TutorAgent, ExplainAgent, HintAgent → Nova Lite**
Each specialist receives a single, well-scoped task: generate quiz questions, explain a concept, or provide a hint. These are focused, single-shot calls where Nova Lite's speed and lower cost are the right trade-off. The orchestrator has already done the reasoning work; the specialist just executes.

**Grader → No LLM**
Answer correctness is a string comparison: did the user pick the same letter as the answer key? An LLM adds latency, cost, and non-determinism to a problem with an exact answer. Pure Python is the right tool.

**Memory → No LLM**
Progress tracking, weak-area counting, and session statistics are pure arithmetic. Same reasoning: determinism is required, no language understanding needed.

This pattern (a capable reasoning model orchestrating cheaper specialist models) is a core principle of cost-effective agentic AI design.

---

## Bedrock Guardrails (Optional Input Safety)

Guardrails add an optional safety layer to the OrchestratorAgent's Bedrock calls, protecting against prompt injection, topic deviation, and harmful content.

**Setup:**

1. Open the AWS Console → Amazon Bedrock → Guardrails → Create guardrail
2. Configure the policies you want (content filters, denied topics, word filters)
3. Copy the Guardrail ID from the console
4. Set the env var before running:

```bash
export GUARDRAIL_ID=your-guardrail-id
export GUARDRAIL_VERSION=DRAFT   # or a published version number
python -m src.main
```

When `GUARDRAIL_ID` is unset (the default), the system behaves exactly as before; no guardrail params are sent to Bedrock and no errors occur.

---

## Vision & Roadmap

SonicCert Coach is designed to grow beyond the hackathon scope:

- **Any AWS cert:** the `syllabi/` directory and `SUPPORTED_EXAMS` registry already support adding CLF-C02, SAP-C02, or any future cert by dropping in a JSON syllabus file
- **Cross-certification topic connections:** shared concepts (IAM, VPC, S3) across certs could be surfaced to reinforce learning across exams
- **Provider-agnostic topic relationships:** the topic graph model could extend to non-AWS certifications (GCP, Azure, Kubernetes)
- **Bedrock Guardrails for input safety:** already wired in; just set `GUARDRAIL_ID` to activate for production deployments
