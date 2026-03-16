#!/usr/bin/env python
"""
SonicCert Coach — Hackathon Demo
Tells the full adaptive-learning story in one automated run:
  1. Session starts → OrchestratorAgent delegates to TutorAgent
  2. User asks for a hint → HintAgent activates
  3. User answers wrong → GraderAgent grades, difficulty drops
  4. ExplainAgent explains the concept
  5. User answers 3 in a row correctly → difficulty escalates
  6. Session ends with a rich domain-breakdown report
"""

import time
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule

from src.cache import MemoryManager
from src.orchestrator_integration import OrchestratorIntegration
from src.report import render_session_report

console = Console()

# ── helpers ──────────────────────────────────────────────────────────────────

def _pause(seconds: float = 0.6) -> None:
    time.sleep(seconds)


def _say(label: str, text: str) -> None:
    """Print a labelled exchange line."""
    colour = "bold cyan" if label == "You" else "bold green"
    console.print(f"[{colour}]{label}:[/{colour}] {text}")
    _pause()


def _section(title: str) -> None:
    console.print()
    console.print(Rule(f"[bold yellow]{title}[/bold yellow]"))
    console.print()
    _pause(0.3)


def _send(integration: OrchestratorIntegration, user_input: str) -> str:
    """Send input and return the assistant response text."""
    _say("You", user_input)
    result = integration.process_user_input(user_input)
    response = result.get("response", "")
    _say("Assistant", response)
    return response


# ── main demo ────────────────────────────────────────────────────────────────

def demo_exam(exam_id: str, topic: str, user_level: str = "Intermediate") -> None:
    from src.config import SUPPORTED_EXAMS
    exam_cfg = SUPPORTED_EXAMS[exam_id]

    console.print()
    console.print(Panel(
        f"[bold]{exam_cfg['display_name']}[/bold]  ({exam_cfg['code']})\n"
        f"Level: {user_level}   Topic: {topic}",
        title="[bold magenta]SonicCert Coach — Demo Session[/bold magenta]",
        border_style="magenta",
    ))
    _pause()

    # ── 1. Initialise ─────────────────────────────────────────────────────────
    _section("1 · System Initialisation")
    memory_manager = MemoryManager(exam_id=exam_id)
    integration = OrchestratorIntegration(memory_manager, exam_id=exam_id)
    console.print("[dim]✓ OrchestratorAgent, TutorAgent, GraderAgent, "
                  "ExplainAgent, HintAgent, MemoryAgent — all online[/dim]")
    _pause()

    # ── 2. Start session — OrchestratorAgent calls TutorAgent via tool use ────
    _section("2 · Session Start  (OrchestratorAgent → TutorAgent via tool use)")
    result = integration.start_session(user_level=user_level, topic=topic)
    if "error" in result:
        console.print(f"[red]Error: {result['error']}[/red]")
        return

    opening = result.get("orchestrator_response", {}).get("response", "")
    if opening:
        _say("Assistant", opening)

    # ── 3. Hint request — HintAgent activates ────────────────────────────────
    _section("3 · Hint Request  (HintAgent)")
    _send(integration, "Can I get a hint for the first question?")

    # ── 4. Wrong answer — GraderAgent grades, difficulty drops ───────────────
    _section("4 · Wrong Answer  (GraderAgent → difficulty ↓)")
    console.print("[dim]Submitting a deliberately wrong answer to trigger "
                  "difficulty adjustment…[/dim]")
    _pause(0.4)
    _send(integration, "My answer is D")

    # ── 5. Explanation — ExplainAgent ─────────────────────────────────────────
    _section("5 · Concept Explanation  (ExplainAgent)")
    explain_concept = "RAG" if exam_id == "aip-c01" else "Amazon Bedrock Guardrails"
    _send(integration, f"Can you explain {explain_concept}?")

    # ── 6. Three correct answers — difficulty escalates ───────────────────────
    _section("6 · Correct Streak  (3 correct → difficulty ↑)")
    console.print("[dim]Submitting three correct answers to trigger "
                  "streak-based difficulty escalation…[/dim]")
    _pause(0.4)
    for letter in ("A", "B", "C"):
        _send(integration, f"My answer is {letter}")

    # ── 7. End session + rich report ──────────────────────────────────────────
    _section("7 · Session Report")
    summary = integration.end_session()

    # Build report payload from memory
    mem = memory_manager.memory
    report_payload = {
        "exam_code": exam_cfg["code"],
        "weak_areas": mem.get("weak_areas", {}),
        "answers": mem.get("quiz_history", []),
    }
    render_session_report(report_payload, console)

    console.print()
    console.print(Panel(
        f"[bold]Session complete[/bold]\n"
        f"Topic: {summary.get('topic')}   "
        f"Exchanges: {summary.get('answers_count')}",
        border_style="green",
    ))


def main() -> None:
    console.print()
    console.print(Panel(
        "[bold white]SonicCert Coach[/bold white]\n"
        "Multi-Agent AI Tutoring System  ·  Powered by Amazon Bedrock + Nova",
        title="[bold blue]Hackathon Demo[/bold blue]",
        border_style="blue",
    ))

    # AIF-C01 — AWS Certified AI Practitioner
    demo_exam(exam_id="aif-c01", topic="Bedrock Guardrails", user_level="Intermediate")

    console.print()
    console.print(Rule("[bold blue]AIP-C01 Demo[/bold blue]"))

    # AIP-C01 — AWS Certified Generative AI Developer - Professional
    demo_exam(exam_id="aip-c01", topic="RAG Patterns", user_level="Advanced")

    console.print()
    console.print(Panel(
        "[bold green]Demo complete.[/bold green]\n"
        "Run [cyan]python -m src.main[/cyan] for the full interactive experience.",
        border_style="green",
    ))


if __name__ == "__main__":
    main()
