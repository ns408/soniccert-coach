"""
Tutoring engine for SonicCert Coach
Handles question generation, grading, and adaptive difficulty
"""

import json
import random
from pathlib import Path
from datetime import datetime

from src.config import SUPPORTED_EXAMS


class TutoringEngine:
    """Generates questions, grades answers, and adapts difficulty"""

    def __init__(self, memory_manager, exam_config: dict = None):
        self.memory_manager = memory_manager
        self._exam_config = exam_config or SUPPORTED_EXAMS["aif-c01"]
        syllabus_id = self._exam_config["syllabus_id"]
        self.syllabus = self.load_syllabus(syllabus_id)
        self.domain_weights = self._build_domain_weights()

    # ------------------------------------------------------------------
    # Syllabus loading
    # ------------------------------------------------------------------

    def load_syllabus(self, exam_id='aws_ai_practitioner'):
        """Load syllabus JSON by exam ID."""
        syllabus_path = Path(__file__).parent.parent / "syllabi" / f"{exam_id}.json"
        if not syllabus_path.exists():
            raise FileNotFoundError(f"Syllabus not found: {syllabus_path}")
        with open(syllabus_path, 'r') as f:
            return json.load(f)

    def _build_domain_weights(self):
        """
        Build domain-weight dict from the 'weight' field in the loaded syllabus.
        Weights are stored as strings like '31%' — parse to floats that sum to ~1.0.
        """
        weights = {}
        for domain in self.syllabus["domains"]:
            pct_str = domain.get("weight", "20%")
            weights[domain["name"]] = float(pct_str.strip("%")) / 100.0
        return weights

    def get_topics_list(self):
        """Get flat list of all topics"""
        topics = []
        for domain in self.syllabus["domains"]:
            topics.extend(domain["topics"])
        return topics

    def get_weak_topics(self):
        """Get user's weak areas sorted by error count"""
        weak_areas = self.memory_manager.memory.get("weak_areas", {})
        return sorted(weak_areas.items(), key=lambda x: x[1], reverse=True)

    def get_domain_topics(self):
        """Return dict mapping domain name -> list of topics"""
        return {d["name"]: d["topics"] for d in self.syllabus["domains"]}

    def get_topic_domain(self, topic: str) -> str:
        """Return the domain name for a given topic, or '' if not found."""
        for domain in self.syllabus["domains"]:
            if topic in domain["topics"]:
                return domain["name"]
        return ""

    def select_weighted_domain(self):
        """Pick a domain weighted by exam percentage."""
        domains = self.syllabus["domains"]
        names = [d["name"] for d in domains]
        weights = [self.domain_weights.get(d["name"], 0.1) for d in domains]
        return random.choices(names, weights=weights, k=1)[0]

    def select_quiz_topic(self, requested_topic=None):
        """
        Select topic for quiz using adaptive strategy:
        - Requested topic: match against syllabus
        - Otherwise: pick domain weighted by exam %, then within that domain
          apply 70% weak-area focus / 30% random exploration
        """
        if requested_topic:
            all_topics = self.get_topics_list()
            matches = [t for t in all_topics if requested_topic.lower() in t.lower()]
            return matches[0] if matches else requested_topic

        # Pick domain weighted by exam importance
        domain_name = self.select_weighted_domain()
        domain_topics = self.get_domain_topics().get(domain_name, self.get_topics_list())

        # 70% weak area (within domain if possible), 30% random exploration
        weak_topics = self.get_weak_topics()
        domain_weak = [t for t, _ in weak_topics if t in domain_topics]

        if domain_weak and random.random() < 0.7:
            return domain_weak[0]

        # Fall back to any weak area if none in this domain
        if weak_topics and random.random() < 0.7:
            return weak_topics[0][0]

        return random.choice(domain_topics)

    def generate_quiz_prompt(self, topic, num_questions=5):
        """Generate exam-aware, domain-grounded prompt for quiz questions."""
        difficulty = self.get_difficulty_level(topic)
        exam_name = self._exam_config["display_name"]
        exam_code = self._exam_config["code"]
        domain = self.get_topic_domain(topic)
        domain_line = f"Domain: {domain}\n" if domain else ""

        return f"""Generate {num_questions} multiple-choice questions about: {topic}

Exam: {exam_name} ({exam_code})
{domain_line}Difficulty level: {difficulty}

Requirements:
- Each question should have 4 options (A, B, C, D)
- Only one correct answer per question
- Include realistic distractors based on actual {exam_code} exam scenarios
- Focus on practical AWS implementation scenarios
- Match the specified difficulty level

Format each question as:
Q[number]: [question text]
A) [option]
B) [option]
C) [option]
D) [option]

After all questions, provide:
ANSWERS: [comma-separated correct letters, e.g., "A, C, B, D, A"]
"""

    def get_difficulty_level(self, topic, user_level: str = None):
        """Determine difficulty based on user level, streak state, and user history."""
        # User level sets the baseline — streaks adjust from there
        level_map = {"Beginner": "Easy", "Intermediate": "Medium", "Advanced": "Hard"}
        if user_level and user_level in level_map:
            baseline = level_map[user_level]
        else:
            baseline = self._exam_config.get("difficulty_baseline", "Medium")
        order = ["Easy", "Medium", "Hard"]
        base_idx = order.index(baseline)

        streaks = self.memory_manager.memory.get("streaks", {}).get(topic, {})
        correct_streak = streaks.get("correct", 0)
        wrong_streak = streaks.get("wrong", 0)

        if correct_streak >= 3:
            idx = min(base_idx + 1, 2)
        elif wrong_streak >= 2:
            idx = max(base_idx - 1, 0)
        else:
            error_count = self.memory_manager.memory.get("weak_areas", {}).get(topic, 0)
            if error_count == 0:
                idx = base_idx
            else:
                idx = max(base_idx - 1, 0)

        return order[idx]

    def grade_answer_prompt(self, question, user_answer, correct_answer, topic):
        """Generate exam-aware prompt for grading user's answer."""
        exam_name = self._exam_config["display_name"]
        exam_code = self._exam_config["code"]
        return f"""Grade this answer for a {exam_name} ({exam_code}) exam question.

Topic: {topic}
Question: {question}
Correct Answer: {correct_answer}
User's Answer: {user_answer}

Provide:
1. Score (Correct/Incorrect)
2. Brief explanation of why the answer is right/wrong
3. Key concept to remember
4. Reference to exam domain if applicable

Be encouraging and educational. If incorrect, explain the correct concept clearly.
Keep response under 30 seconds of speech.
"""

    def record_quiz_result(self, topic, correct, total):
        """Update memory with quiz results"""
        mem = self.memory_manager.memory

        # Update totals
        mem["total_questions"] += total
        mem["correct_answers"] += correct

        # Update weak areas
        if topic not in mem["weak_areas"]:
            mem["weak_areas"][topic] = 0

        incorrect = total - correct
        if incorrect > 0:
            mem["weak_areas"][topic] += incorrect

        # Add to history
        mem["quiz_history"].append({
            "date": datetime.now().isoformat(),
            "topic": topic,
            "correct": correct,
            "total": total,
            "accuracy": (correct / total * 100) if total > 0 else 0
        })

        # Keep only last 50 quizzes
        mem["quiz_history"] = mem["quiz_history"][-50:]

        # Track topics covered
        if topic not in mem["topics_covered"]:
            mem["topics_covered"].append(topic)

        # Update streak counters
        streaks = mem.setdefault("streaks", {})
        topic_streak = streaks.setdefault(topic, {"correct": 0, "wrong": 0})
        incorrect = total - correct
        if incorrect == 0:
            topic_streak["correct"] += correct
            topic_streak["wrong"] = 0
        else:
            topic_streak["wrong"] += incorrect
            topic_streak["correct"] = 0

        self.memory_manager.save()

    def get_explanation_prompt(self, concept):
        """Generate exam-aware prompt for explaining a concept."""
        exam_name = self._exam_config["display_name"]
        exam_code = self._exam_config["code"]
        return f"""Explain this concept clearly and concisely for the {exam_name} ({exam_code}) exam: {concept}

Requirements:
- Use simple language
- Include a practical example
- Relate to AWS services when relevant
- Keep under 30 seconds of speech
- Be conversational and engaging

Focus on helping someone prepare for the {exam_code} certification exam.
"""

    def get_progress_summary(self):
        """Generate detailed progress summary"""
        mem = self.memory_manager.memory
        total = mem["total_questions"]
        correct = mem["correct_answers"]
        accuracy = (correct / total * 100) if total > 0 else 0

        exam_name = self._exam_config["display_name"]
        exam_code = self._exam_config["code"]
        weak_topics = self.get_weak_topics()[:3]  # Top 3 weak areas

        summary = f"""Your Progress Summary — {exam_code} ({exam_name}):

Sessions completed: {mem['sessions']}
Total questions: {total}
Correct answers: {correct}
Overall accuracy: {accuracy:.1f}%
Topics covered: {len(mem['topics_covered'])}
"""

        if weak_topics:
            summary += "\nAreas to focus on:\n"
            for topic, errors in weak_topics:
                summary += f"- {topic} ({errors} errors)\n"
        else:
            summary += "\nNo weak areas identified yet. Keep practicing!"

        return summary
