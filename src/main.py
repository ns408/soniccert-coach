"""
Main entry point for SonicCert Coach
Multi-agent tutoring system for AI and Cloud certification exams
"""

import sys
import os
import argparse
from pathlib import Path
from rich.console import Console
from rich.panel import Panel

import boto3
import botocore.exceptions

from src.cache import MemoryManager
from src.orchestrator_integration import OrchestratorIntegration
from src.config import SUPPORTED_EXAMS, DEFAULT_EXAM, validate_exam_id
from src.logger import get_logger
from src.report import render_session_report

logger = get_logger("main")
console = Console()


def check_aws_credentials():
    """Verify AWS credentials are valid before starting. Exits with a clear message if not."""
    try:
        boto3.client('sts').get_caller_identity()
    except botocore.exceptions.NoCredentialsError:
        console.print("[bold red]AWS credentials not found.[/bold red]")
        console.print("Run [bold]aws configure[/bold] or set AWS_PROFILE / AWS_ACCESS_KEY_ID.")
        sys.exit(1)
    except botocore.exceptions.LoginRefreshRequired:
        console.print("[bold red]AWS session expired.[/bold red]")
        console.print("Run [bold]aws sso login[/bold] (or [bold]aws login[/bold]) to reauthenticate.")
        sys.exit(1)
    except botocore.exceptions.ClientError as e:
        code = e.response.get('Error', {}).get('Code', '')
        if code in ('ExpiredTokenException', 'InvalidClientTokenId', 'AccessDenied', 'AccessDeniedException'):
            console.print("[bold red]AWS credentials are invalid or expired.[/bold red]")
            console.print("Run [bold]aws sso login[/bold] to reauthenticate.")
            sys.exit(1)
        raise


def select_exam() -> str:
    """Interactive exam selection menu using rich."""
    console.print(Panel("[bold]Which exam are you studying for?[/bold]",
                        title="SonicCert Coach"))
    keys = list(SUPPORTED_EXAMS.keys())
    for i, key in enumerate(keys, 1):
        cfg = SUPPORTED_EXAMS[key]
        console.print(f"  [cyan]{i}.[/cyan] {cfg['code']} — {cfg['display_name']}")
    choice = input("\nEnter choice (1-2) [default: 1]: ").strip()
    idx = int(choice) - 1 if choice.isdigit() and 1 <= int(choice) <= len(keys) else 0
    return keys[idx]


def initialize_system(exam_id: str):
    """Initialize the tutoring system for the given exam."""
    logger.info("Initializing tutoring system", exam_id=exam_id)
    try:
        memory_manager = MemoryManager(exam_id=exam_id)
        integration = OrchestratorIntegration(memory_manager, exam_id=exam_id)
        logger.info("System initialization completed successfully")
        return integration, memory_manager
    except Exception as e:
        logger.error("System initialization failed", error=str(e))
        raise


def run_interactive_session(integration: OrchestratorIntegration):
    """
    Run an interactive tutoring session

    Args:
        integration: OrchestratorIntegration instance
    """
    logger.info("Starting interactive session")

    exam_cfg = integration.exam_config
    console.print(Panel(
        f"[bold green]Welcome to SonicCert Coach[/bold green]\n"
        f"{exam_cfg['display_name']} ({exam_cfg['code']})",
        title="SonicCert Coach"
    ))

    # Show prior progress if available
    stats = integration.memory_manager.get_stats()
    weak_areas = integration.get_weak_areas()
    suggested_topic = weak_areas[0][0] if weak_areas else None

    if stats['sessions'] > 0:
        accuracy = stats['accuracy']
        print(f"Welcome back! Your {exam_cfg['code']} progress so far:")
        print(f"  Sessions: {stats['sessions']}  |  Questions: {stats['total_questions']}  |  Accuracy: {accuracy:.0f}%")
        if suggested_topic:
            print(f"  Suggested focus: {suggested_topic} (your weakest area)")
        print()

    # Get user level
    print("What is your proficiency level?")
    print("1. Beginner")
    print("2. Intermediate")
    print("3. Advanced")

    level_choice = input("\nEnter choice (1-3) [default: 1]: ").strip()
    level_map = {'1': 'Beginner', '2': 'Intermediate', '3': 'Advanced'}
    user_level = level_map.get(level_choice, 'Beginner')
    if level_choice not in level_map:
        print(f"Defaulting to: Beginner")

    logger.debug("User level selected", user_level=user_level)

    # Get quiz mode preference
    print("\nHow would you like to be quizzed?")
    print("1. One question at a time (default)")
    print("2. All questions at once")
    mode_choice = input("\nEnter choice (1-2) [default: 1]: ").strip()
    quiz_mode = 'batch' if mode_choice == '2' else 'sequential'
    logger.debug("Quiz mode selected", quiz_mode=quiz_mode)

    # Get topic preference
    if suggested_topic:
        print(f"\nWould you like to focus on a specific topic? (press Enter to use suggested: {suggested_topic})")
    else:
        print("\nWould you like to focus on a specific topic? (press Enter for random)")
    topic_input = input("Topic (optional): ").strip()

    if topic_input:
        topic = topic_input
    elif suggested_topic:
        topic = suggested_topic
        print(f"Using suggested topic: {topic}")
    else:
        topic = None
        print("No topic selected — one will be chosen for you.")

    logger.debug("Topic preference", topic=topic)

    # Start session
    print("\nStarting tutoring session...")
    try:
        result = integration.start_session(user_level=user_level, topic=topic, quiz_mode=quiz_mode)

        if 'error' in result:
            logger.error("Session start failed", error=result['error'])
            print(f"Error: {result['error']}")
            return

        print(f"\nSession started!")
        print(f"Exam: {result.get('exam_code', exam_cfg['code'])}")
        print(f"Level: {result['user_level']}")
        print(f"Topic: {result['topic']}")
        print("\nType 'quit' to end session, 'progress' to see progress, 'help' for commands\n")

        # Display the opening questions from the orchestrator
        opening = result.get('orchestrator_response', {}).get('response')
        if opening:
            print(f"Assistant: {opening}\n")

        logger.info("Session started successfully",
                    user_level=result['user_level'],
                    topic=result['topic'])
    except (botocore.exceptions.LoginRefreshRequired, botocore.exceptions.NoCredentialsError):
        console.print("\n[bold red]AWS session expired during startup.[/bold red] Run [bold]aws sso login[/bold] and try again.")
        return
    except Exception as e:
        logger.error("Exception during session start", error=str(e), error_type=type(e).__name__)
        print(f"Error starting session: {e}")
        return

    # Session loop
    while integration.session_active:
        try:
            user_input = input("You: ").strip()

            if not user_input:
                continue

            # Handle commands
            if user_input.lower() == 'quit':
                logger.info("User requested session quit")
                break
            elif user_input.lower() == 'progress':
                logger.debug("User requested progress summary")
                stats = integration.memory_manager.get_stats()
                print(f"\nProgress — {stats['exam_code']} ({stats['exam_display_name']})")
                progress = integration.get_progress_summary()
                print(f"{progress}\n")
                continue
            elif user_input.lower() == 'weak':
                logger.debug("User requested weak areas")
                stats = integration.memory_manager.get_stats()
                print(f"\nWeak areas — {stats['exam_code']}")
                weak_areas = integration.get_weak_areas()
                for topic, errors in weak_areas[:5]:
                    print(f"  - {topic}: {errors} errors")
                print()
                continue
            elif user_input.lower() == 'help':
                logger.debug("User requested help")
                print_help()
                continue

            # Process user input through orchestrator
            logger.debug("Processing user input", input_length=len(user_input))
            print("\nProcessing your input...")
            response = integration.process_user_input(user_input)

            # Display response
            print(f"\nAssistant: {response.get('response')}\n")

        except (KeyboardInterrupt, EOFError):
            logger.info("Session interrupted by user (Ctrl+C/Ctrl+D)")
            print("\n\nSession interrupted")
            break
        except (botocore.exceptions.LoginRefreshRequired, botocore.exceptions.NoCredentialsError):
            console.print("\n[bold red]AWS session expired.[/bold red] Run [bold]aws sso login[/bold] to reauthenticate.")
            break
        except Exception as e:
            logger.error("Exception during input processing", error=str(e), error_type=type(e).__name__)
            print(f"Error processing input: {e}")
            continue

    # End session
    if integration.session_active:
        logger.info("Ending active session")
        summary = integration.end_session()
        print(f"\nSession ended")
        print(f"Questions answered: {summary.get('answers_count', 0)}")

        stats = integration.memory_manager.get_stats()
        quiz_history = integration.memory_manager.memory.get('quiz_history', [])
        render_session_report({
            'exam_code': stats.get('exam_code', exam_cfg['code']),
            'weak_areas': integration.memory_manager.memory.get('weak_areas', {}),
            'answers': quiz_history[-50:],
        }, console)

        logger.info("Session ended", answers_count=summary.get('answers_count', 0))


def print_help():
    """Print help message"""
    print("""
Available commands:
  quit      - End the tutoring session
  progress  - Show your progress summary
  weak      - Show your weak areas
  help      - Show this help message

Just type your answers or questions to interact with the tutor.
""")


def main():
    """Main entry point"""
    logger.info("SonicCert Coach starting")
    check_aws_credentials()

    parser = argparse.ArgumentParser(description='SonicCert Coach - AI Certification Tutor')
    parser.add_argument('--demo', action='store_true',
                        help='Run in demo mode with pre-seeded progress data')
    parser.add_argument('--exam', choices=list(SUPPORTED_EXAMS.keys()), default=None,
                        help='Exam to study (default: interactive selection)')
    args = parser.parse_args()

    # Resolve exam: --exam flag → EXAM env var → interactive menu
    if args.exam:
        selected_exam = validate_exam_id(args.exam)
    elif os.getenv("EXAM"):
        selected_exam = validate_exam_id(os.getenv("EXAM"))
    else:
        selected_exam = select_exam()

    try:
        integration, memory_manager = initialize_system(selected_exam)

        # Seed demo data if requested
        if args.demo:
            memory_manager.seed_demo_data()
            print(f"\nDemo mode: Pre-loaded with sample progress data\n")
            logger.info("Demo mode activated, progress data seeded")

        # Run interactive session
        run_interactive_session(integration)

        exam_cfg = SUPPORTED_EXAMS[selected_exam]
        print(f"\nThank you for using SonicCert Coach!")
        print(f"Keep practicing to improve your {exam_cfg['code']} skills.\n")

        logger.info("SonicCert Coach session completed successfully")

    except KeyboardInterrupt:
        logger.info("Application interrupted by user (Ctrl+C)")
        print("\n\nGoodbye!")
        sys.exit(0)
    except Exception as e:
        logger.critical("Fatal error in main", error=str(e), error_type=type(e).__name__)
        print(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
