#!/usr/bin/env python
"""
SonicCert Coach — Hackathon Demo

Tells the full adaptive-learning story in one automated run:
  1. Session starts → OrchestratorAgent delegates to TutorAgent via tool use
  2. User asks for a hint → HintAgent activates
  3. User answers wrong → GraderAgent grades, difficulty drops
  4. ExplainAgent explains the concept
  5. User answers 3 in a row correctly → difficulty escalates
  6. Session ends with a rich domain-breakdown report

Usage:
  python demo.py           # live mode (requires AWS credentials)
  python demo.py --mock    # mock mode (no AWS needed, perfect for offline demos)
"""

import argparse
import time
from unittest.mock import patch, MagicMock
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule

from src.cache import MemoryManager
from src.config import SUPPORTED_EXAMS
from src.orchestrator_integration import OrchestratorIntegration
from src.report import render_session_report

console = Console()

# ── helpers ───────────────────────────────────────────────────────────────────

def _pause(seconds: float = 0.6) -> None:
    time.sleep(seconds)


def _say(label: str, text: str) -> None:
    colour = "bold cyan" if label == "You" else "bold green"
    console.print(f"[{colour}]{label}:[/{colour}] {text}")
    _pause()


def _section(title: str) -> None:
    console.print()
    console.print(Rule(f"[bold yellow]{title}[/bold yellow]"))
    console.print()
    _pause(0.3)


def _send(integration: OrchestratorIntegration, user_input: str) -> str:
    _say("You", user_input)
    result = integration.process_user_input(user_input)
    response = result.get("response", "")
    _say("Assistant", response)
    return response


# ── per-exam canned content ───────────────────────────────────────────────────

_QUIZ = {
    "aif-c01": """\
[TutorAgent] Here are 3 questions on Bedrock Guardrails at {level} level:

Q1: What does Amazon Bedrock Guardrails primarily protect against?
A) Harmful, inaccurate, or inappropriate FM inputs and outputs
B) Unauthorized IAM access to Bedrock APIs
C) Network-level DDoS attacks on Bedrock endpoints
D) Model weight exfiltration

Q2: Which API does Guardrails NOT support?
A) Converse API
B) InvokeModel API
C) Batch Inference API
D) ConverseStream API

Q3: What is PII redaction in Guardrails?
A) Encrypting PII at rest in S3
B) Blocking all requests that contain text
C) Automatically masking personal data in model responses
D) Logging PII to CloudTrail

Take your time — type your answer (A/B/C/D) or ask for a hint.\
""",
    "aip-c01": """\
[TutorAgent] Here are 3 questions on RAG Patterns at {level} level:

Q1: In a RAG pipeline, when does retrieval occur?
A) During model pre-training
B) At inference time, before generation
C) After generation, to validate the response
D) During fine-tuning

Q2: Which metric measures the rank of the first relevant document retrieved?
A) BLEU
B) ROUGE
C) MRR (Mean Reciprocal Rank)
D) Perplexity

Q3: What is the primary advantage of RAG over fine-tuning for keeping responses current?
A) RAG updates model weights in real time
B) RAG retrieves fresh documents at inference without retraining
C) RAG uses a larger context window
D) RAG requires no vector store

Take your time — type your answer (A/B/C/D) or ask for a hint.\
""",
}

_HINT = {
    "aif-c01": (
        "[HintAgent] Hint for Q1: think about what sits between your application "
        "and the foundation model at the API layer. It's not the model itself — "
        "it's a service that screens both the request going in and the response "
        "coming out."
    ),
    "aip-c01": (
        "[HintAgent] Hint for Q1: think about the two distinct phases — first "
        "something is retrieved, then something is generated. The key is *when* "
        "retrieval happens relative to model inference."
    ),
}

_WRONG_ANSWER = {
    "aif-c01": (
        "[GraderAgent] ✗ Incorrect. The correct answer is A. Bedrock Guardrails "
        "intercepts requests before they reach the model and applies content "
        "filters, topic restrictions, and PII redaction. "
        "[Difficulty ↓ Easy] — adjusting to build your confidence."
    ),
    "aip-c01": (
        "[GraderAgent] ✗ Incorrect. The correct answer is B. In RAG, the retriever "
        "fetches relevant chunks from a vector store and injects them into the "
        "prompt context before the FM generates a response. "
        "[Difficulty ↓ Easy] — adjusting to build your confidence."
    ),
}

_EXPLAIN = {
    "aif-c01": (
        "[ExplainAgent] Amazon Bedrock Guardrails: a managed safety layer that lets "
        "you define content filters, denied topics, word filters, and PII redaction "
        "policies. It sits between your application and the FM — both requests and "
        "responses are screened. Key exam point: Guardrails apply to the Converse "
        "API and InvokeModel API, but NOT to batch inference. Common trap: confusing "
        "Guardrails (input/output filtering) with IAM policies (access control)."
    ),
    "aip-c01": (
        "[ExplainAgent] RAG (Retrieval-Augmented Generation): grounds FM responses "
        "in your own data by retrieving relevant documents at inference time and "
        "injecting them into the prompt. Key exam point: RAG reduces hallucinations "
        "and keeps responses current without retraining. Common trap: confusing RAG "
        "(retrieval at inference) with fine-tuning (weight updates at training time). "
        "For AIP-C01, know the retrieval quality metrics: MRR, NDCG, and recall@k."
    ),
}


def _mock_responses(exam_id: str) -> list:
    """Ordered canned responses — one per process_user_input() call."""
    return [
        # 3. Hint
        {"type": "tool_response", "tool_name": "get_hint", "tool_used": True,
         "tool_status": "success", "response": _HINT[exam_id]},
        # 4. Wrong answer
        {"type": "tool_response", "tool_name": "grade_answer", "tool_used": True,
         "tool_status": "success", "response": _WRONG_ANSWER[exam_id]},
        # 5. Explanation
        {"type": "tool_response", "tool_name": "explain_concept", "tool_used": True,
         "tool_status": "success", "response": _EXPLAIN[exam_id]},
        # 6a. Correct ×1
        {"type": "tool_response", "tool_name": "grade_answer", "tool_used": True,
         "tool_status": "success",
         "response": "[GraderAgent] ✓ Correct! Streak: 1 in a row."},
        # 6b. Correct ×2
        {"type": "tool_response", "tool_name": "grade_answer", "tool_used": True,
         "tool_status": "success",
         "response": "[GraderAgent] ✓ Correct again! Streak: 2 in a row."},
        # 6c. Correct ×3 — difficulty escalates
        {"type": "tool_response", "tool_name": "grade_answer", "tool_used": True,
         "tool_status": "success",
         "response": (
             "[GraderAgent] ✓ Correct! Three in a row — excellent work. "
             "[Difficulty ↑ Hard] — the adaptive algorithm detected your streak "
             "and escalated difficulty."
         )},
    ]


def _mock_start(exam_id: str, topic: str, user_level: str) -> dict:
    quiz_text = _QUIZ[exam_id].format(level=user_level)
    return {
        "status": "session_started",
        "user_level": user_level,
        "topic": topic,
        "exam_code": SUPPORTED_EXAMS[exam_id]["code"],
        "orchestrator_response": {
            "type": "tool_response",
            "tool_name": "generate_quiz",
            "tool_used": True,
            "tool_status": "success",
            "response": quiz_text,
        },
    }


# ── demo runner ───────────────────────────────────────────────────────────────

def demo_exam(exam_id: str, topic: str, user_level: str = "Intermediate",
              mock: bool = False) -> None:
    from src.config import SUPPORTED_EXAMS
    exam_cfg = SUPPORTED_EXAMS[exam_id]

    console.print()
    console.print(Panel(
        f"[bold]{exam_cfg['display_name']}[/bold]  ({exam_cfg['code']})\n"
        f"Level: {user_level}   Topic: {topic}"
        + ("   [dim][mock mode][/dim]" if mock else ""),
        title="[bold magenta]SonicCert Coach — Demo Session[/bold magenta]",
        border_style="magenta",
    ))
    _pause()

    # 1. Initialise ────────────────────────────────────────────────────────────
    _section("1 · System Initialisation")
    memory_manager = MemoryManager(exam_id=exam_id)
    memory_manager.seed_demo_data()

    if mock:
        mock_bedrock = MagicMock()
        with patch("boto3.client", return_value=mock_bedrock):
            integration = OrchestratorIntegration(memory_manager, exam_id=exam_id)
    else:
        integration = OrchestratorIntegration(memory_manager, exam_id=exam_id)

    console.print(
        "[dim]✓ OrchestratorAgent (Nova Pro), TutorAgent (Nova Lite), "
        "GraderAgent (Nova Lite), ExplainAgent (Nova Lite), "
        "HintAgent (Nova Lite), MemoryAgent (Python) — all online[/dim]"
    )
    _pause()

    # 2. Start session ─────────────────────────────────────────────────────────
    _section("2 · Session Start  (OrchestratorAgent → TutorAgent via tool use)")

    if mock:
        integration.current_session = {
            "user_level": user_level, "topic": topic,
            "questions": [], "answers": [], "started_at": None,
        }
        integration.session_active = True
        integration.memory_manager.memory["sessions"] += 1
        integration.memory_manager.save()
        result = _mock_start(exam_id, topic, user_level)
    else:
        result = integration.start_session(user_level=user_level, topic=topic)

    if "error" in result:
        console.print(f"[red]Error: {result['error']}[/red]")
        return

    opening = result.get("orchestrator_response", {}).get("response", "")
    if opening:
        _say("Assistant", opening)

    # Swap in canned responses for turns 3–6
    if mock:
        resp_iter = iter(_mock_responses(exam_id))
        integration.process_user_input = (  # type: ignore[method-assign]
            lambda _: next(resp_iter, {"type": "text_response",
                                       "tool_used": False, "response": "…"})
        )

    # 3. Hint ──────────────────────────────────────────────────────────────────
    _section("3 · Hint Request  (HintAgent)")
    _send(integration, "Can I get a hint for the first question?")

    # 4. Wrong answer ──────────────────────────────────────────────────────────
    _section("4 · Wrong Answer  (GraderAgent → difficulty ↓)")
    console.print("[dim]Submitting a deliberately wrong answer…[/dim]")
    _pause(0.4)
    _send(integration, "My answer is D")

    # 5. Explanation ───────────────────────────────────────────────────────────
    _section("5 · Concept Explanation  (ExplainAgent)")
    concept = "RAG" if exam_id == "aip-c01" else "Amazon Bedrock Guardrails"
    _send(integration, f"Can you explain {concept}?")

    # 6. Correct streak ────────────────────────────────────────────────────────
    _section("6 · Correct Streak  (3 correct → difficulty ↑)")
    console.print("[dim]Submitting three correct answers…[/dim]")
    _pause(0.4)
    for letter in ("A", "B", "C"):
        _send(integration, f"My answer is {letter}")

    # 7. Session report ────────────────────────────────────────────────────────
    _section("7 · Session Report")

    if mock:
        domain = integration.tutoring_engine.get_topic_domain(topic) or topic
        memory_manager.memory.setdefault("quiz_history", []).extend([
            {"topic": topic, "domain": domain, "correct": False},
            {"topic": topic, "domain": domain, "correct": True},
            {"topic": topic, "domain": domain, "correct": True},
            {"topic": topic, "domain": domain, "correct": True},
        ])
        memory_manager.memory["total_questions"] = (
            memory_manager.memory.get("total_questions", 0) + 4
        )
        memory_manager.memory["correct_answers"] = (
            memory_manager.memory.get("correct_answers", 0) + 3
        )
        memory_manager.save()
        summary = {"topic": topic, "answers_count": 5}
        integration.session_active = False
    else:
        summary = integration.end_session()

    mem = memory_manager.memory
    render_session_report({
        "exam_code": exam_cfg["code"],
        "weak_areas": mem.get("weak_areas", {}),
        "answers": mem.get("quiz_history", []),
    }, console)

    console.print()
    console.print(Panel(
        f"[bold]Session complete[/bold]\n"
        f"Topic: {summary.get('topic')}   Exchanges: {summary.get('answers_count')}",
        border_style="green",
    ))


# ── entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="SonicCert Coach — Hackathon Demo")
    parser.add_argument(
        "--mock", action="store_true",
        help="Run with canned responses (no AWS credentials required)",
    )
    args = parser.parse_args()

    console.print()
    console.print(Panel(
        "[bold white]SonicCert Coach[/bold white]\n"
        "Multi-Agent AI Tutoring System  ·  Powered by Amazon Bedrock + Nova"
        + ("\n[dim]Running in mock mode — no AWS calls[/dim]" if args.mock else ""),
        title="[bold blue]Hackathon Demo[/bold blue]",
        border_style="blue",
    ))

    demo_exam("aif-c01", "Bedrock Guardrails", "Intermediate", mock=args.mock)

    console.print()
    console.print(Rule("[bold blue]AIP-C01 Demo[/bold blue]"))

    demo_exam("aip-c01", "RAG evaluation and retrieval quality testing", "Advanced", mock=args.mock)

    console.print()
    console.print(Panel(
        "[bold green]Demo complete.[/bold green]\n"
        "Run [cyan]python -m src.main[/cyan] for the full interactive experience.\n"
        "Run [cyan]python demo.py[/cyan] for the live demo (requires AWS credentials).",
        border_style="green",
    ))


if __name__ == "__main__":
    main()
