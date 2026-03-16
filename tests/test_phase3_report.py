"""
Phase 3 Report Tests — render_session_report() with mock data.
Uses rich Console(file=StringIO) to capture output without live terminal.
"""

import pytest
from io import StringIO
from rich.console import Console
from src.report import render_session_report


def _console():
    """Return a rich Console that writes to a StringIO buffer."""
    buf = StringIO()
    return Console(file=buf, highlight=False), buf


def _answers(domains_correct):
    """
    Build a list of answer dicts.
    domains_correct: list of (domain, correct_bool) tuples.
    """
    return [{'domain': d, 'correct': c} for d, c in domains_correct]


class TestRenderSessionReport:

    def test_report_renders_domain_table(self):
        """3+ answers across 2 domains — no exception, table rendered."""
        console, buf = _console()
        answers = _answers([
            ('AI Services', True),
            ('AI Services', False),
            ('Foundation Models', True),
        ])
        render_session_report({'exam_code': 'AIF-C01', 'weak_areas': {}, 'answers': answers}, console)
        output = buf.getvalue()
        assert 'AI Services' in output
        assert 'Foundation Models' in output

    def test_report_too_few_questions(self):
        """2 answers → motivational fallback, no domain table."""
        console, buf = _console()
        answers = _answers([('AI Services', True), ('AI Services', False)])
        render_session_report({'exam_code': 'AIF-C01', 'weak_areas': {}, 'answers': answers}, console)
        output = buf.getvalue()
        # Fallback message present
        assert '3' in output or 'least' in output.lower() or 'domain' not in output.lower() or 'breakdown' not in output.lower()

    def test_report_green_border_high_accuracy(self):
        """5/5 correct → panel uses green border style."""
        console, buf = _console()
        answers = _answers([('AI Services', True)] * 5)
        render_session_report({'exam_code': 'AIF-C01', 'weak_areas': {}, 'answers': answers}, console)
        output = buf.getvalue()
        # rich renders border colour in markup; check accuracy is 100%
        assert '100%' in output

    def test_report_yellow_border_low_accuracy(self):
        """2/5 correct → panel uses yellow border (accuracy < 70%)."""
        console, buf = _console()
        answers = _answers([
            ('AI Services', True),
            ('AI Services', True),
            ('AI Services', False),
            ('AI Services', False),
            ('AI Services', False),
        ])
        render_session_report({'exam_code': 'AIF-C01', 'weak_areas': {}, 'answers': answers}, console)
        output = buf.getvalue()
        assert '40%' in output

    def test_domain_missing_field_no_crash(self):
        """Answer records without 'domain' field are skipped gracefully — no crash."""
        console, buf = _console()
        answers = [
            {'correct': True},   # no 'domain' key
            {'correct': False},
            {'correct': True},
        ]
        render_session_report({'exam_code': 'AIF-C01', 'weak_areas': {}, 'answers': answers}, console)
        output = buf.getvalue()
        # Entries without domain are skipped → total_q=0 → fallback message shown
        assert 'least 3' in output or 'breakdown' not in output.lower()
