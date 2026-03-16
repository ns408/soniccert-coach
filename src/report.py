"""
Session report renderer using rich.
Produces a domain breakdown table and summary panel at session end.
"""

from collections import defaultdict
from rich.console import Console
from rich.table import Table
from rich.panel import Panel


def render_session_report(summary: dict, console: Console) -> None:
    """
    Render a formatted session report.

    Args:
        summary: {
            'exam_code': str,
            'weak_areas': dict,
            'answers': list of {'topic', 'domain', 'correct'} dicts
        }
        console: rich Console instance
    """
    answers = summary.get('answers', [])
    exam_code = summary.get('exam_code', 'Unknown')

    # Aggregate per-domain stats
    domain_stats = defaultdict(lambda: {'questions': 0, 'correct': 0})
    for answer in answers:
        domain = answer.get('domain')
        if not domain:
            continue  # skip session-summary entries; only count per-question records
        domain_stats[domain]['questions'] += 1
        if answer.get('correct'):
            domain_stats[domain]['correct'] += 1

    total_q = sum(d['questions'] for d in domain_stats.values())
    total_c = sum(d['correct'] for d in domain_stats.values())
    accuracy = (total_c / total_q * 100) if total_q > 0 else 0

    weak_areas = summary.get('weak_areas', {})
    top_weak = max(weak_areas, key=weak_areas.get) if weak_areas else None
    weak_line = f"Focus area: {top_weak}" if top_weak else "No weak areas yet — keep going!"

    border = "green" if accuracy >= 70 else "yellow"
    console.print(Panel(
        f"[bold]{exam_code}[/bold]  |  "
        f"Questions: {total_q}  |  "
        f"Accuracy: {accuracy:.0f}%\n"
        f"{weak_line}",
        title="Session Summary",
        border_style=border,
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
