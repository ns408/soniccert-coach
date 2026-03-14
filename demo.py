#!/usr/bin/env python
"""
Demo script for SonicCert Coach
Shows the multi-agent system in action without requiring interactive input
"""

from src.cache import MemoryManager
from src.orchestrator_integration import OrchestratorIntegration


def main():
    print("\n" + "="*70)
    print("SonicCert Coach - Multi-Agent Tutoring System Demo")
    print("="*70 + "\n")
    
    # Initialize system
    print("Initializing system...")
    memory_manager = MemoryManager()
    integration = OrchestratorIntegration(memory_manager)
    print("✓ System initialized\n")
    
    # Start session
    print("Starting tutoring session...")
    print("  - Level: Intermediate")
    print("  - Topic: Bedrock\n")
    
    result = integration.start_session(user_level='Intermediate', topic='Bedrock')
    
    if 'error' in result:
        print(f"Error: {result['error']}")
        return
    
    print("✓ Session started\n")
    print("Orchestrator Response:")
    print(f"  {result.get('orchestrator_response', {}).get('response', 'No response')}\n")
    
    # Simulate user interaction
    print("="*70)
    print("Simulating user interaction...")
    print("="*70 + "\n")
    
    user_input = "I'm ready for a quiz on Bedrock"
    print(f"User: {user_input}\n")
    
    response = integration.process_user_input(user_input)
    print(f"Assistant: {response.get('response', 'No response')}\n")
    
    # Get progress
    print("="*70)
    print("Checking progress...")
    print("="*70 + "\n")
    
    progress = integration.get_progress_summary()
    print(progress)
    
    # End session
    print("\n" + "="*70)
    print("Ending session...")
    print("="*70 + "\n")
    
    summary = integration.end_session()
    print(f"Session Summary:")
    print(f"  Topic: {summary.get('topic')}")
    print(f"  Answers: {summary.get('answers_count')}")
    print(f"  Status: {summary.get('status')}\n")
    
    print("="*70)
    print("Demo Complete!")
    print("="*70 + "\n")


if __name__ == '__main__':
    main()
