#!/usr/bin/env python
"""
Demo script for SonicCert Coach
Shows the multi-agent system in action without requiring interactive input
"""

from src.cache import MemoryManager
from src.orchestrator_integration import OrchestratorIntegration


def demo_exam(exam_id: str, topic: str, user_level: str = 'Intermediate'):
    """Run a demo session for a given exam."""
    from src.config import SUPPORTED_EXAMS
    exam_cfg = SUPPORTED_EXAMS[exam_id]

    print(f"\n{'='*70}")
    print(f"Exam: {exam_cfg['display_name']} ({exam_cfg['code']})")
    print(f"{'='*70}\n")

    memory_manager = MemoryManager(exam_id=exam_id)
    integration = OrchestratorIntegration(memory_manager, exam_id=exam_id)
    print("✓ System initialized\n")

    print(f"Starting tutoring session...")
    print(f"  - Level: {user_level}")
    print(f"  - Topic: {topic}\n")

    result = integration.start_session(user_level=user_level, topic=topic)

    if 'error' in result:
        print(f"Error: {result['error']}")
        return

    print("✓ Session started\n")
    print("Orchestrator Response:")
    print(f"  {result.get('orchestrator_response', {}).get('response', 'No response')}\n")

    # Simulate user interaction
    print(f"{'='*70}")
    print("Simulating user interaction...")
    print(f"{'='*70}\n")

    user_input = f"I'm ready for a quiz on {topic}"
    print(f"User: {user_input}\n")

    response = integration.process_user_input(user_input)
    print(f"Assistant: {response.get('response', 'No response')}\n")

    # Demonstrate ExplainAgent
    explain_concept = "RAG" if "RAG" in topic or exam_id == "aip-c01" else "Amazon Bedrock"
    explain_input = f"explain {explain_concept}"
    print(f"{'='*70}")
    print(f"Demonstrating ExplainAgent...")
    print(f"{'='*70}\n")
    print(f"User: {explain_input}\n")

    explain_response = integration.process_user_input(explain_input)
    print(f"Assistant: {explain_response.get('response', 'No response')}\n")

    # Get progress
    print(f"{'='*70}")
    print("Checking progress...")
    print(f"{'='*70}\n")

    progress = integration.get_progress_summary()
    print(progress)

    # End session
    print(f"\n{'='*70}")
    print("Ending session...")
    print(f"{'='*70}\n")

    summary = integration.end_session()
    print(f"Session Summary:")
    print(f"  Exam:    {exam_cfg['code']}")
    print(f"  Topic:   {summary.get('topic')}")
    print(f"  Answers: {summary.get('answers_count')}")
    print(f"  Status:  {summary.get('status')}\n")


def main():
    print("\n" + "="*70)
    print("SonicCert Coach - Multi-Agent Tutoring System Demo")
    print("="*70)

    # AIF-C01: AWS Certified AI Practitioner
    demo_exam(exam_id='aif-c01', topic='Bedrock', user_level='Intermediate')

    # AIP-C01: AWS Certified Generative AI Developer - Professional
    demo_exam(exam_id='aip-c01', topic='RAG Patterns', user_level='Advanced')

    print("="*70)
    print("Demo Complete!")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
