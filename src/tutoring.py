"""
Tutoring engine for SonicCert Coach
Handles question generation, grading, and adaptive difficulty
"""

import json
import random
from pathlib import Path
from datetime import datetime

# Exam domain weights (AIF-C01) — used to bias topic selection toward high-value domains
DOMAIN_WEIGHTS = {
    "Applications of Foundation Models": 0.28,
    "Fundamentals of Generative AI": 0.24,
    "Fundamentals of AI and ML": 0.20,
    "Guidelines for Responsible AI": 0.14,
    "Security, Compliance, and Governance for AI Solutions": 0.14,
}


class TutoringEngine:
    """Generates questions, grades answers, and adapts difficulty"""
    
    def __init__(self, memory_manager):
        self.memory = memory_manager
        self.syllabus = self.load_syllabus()
    
    def load_syllabus(self):
        """Load AWS AI Practitioner syllabus"""
        syllabus_path = Path(__file__).parent.parent / "syllabi" / "aws_ai_practitioner.json"
        with open(syllabus_path, 'r') as f:
            return json.load(f)
    
    def get_topics_list(self):
        """Get flat list of all topics"""
        topics = []
        for domain in self.syllabus["domains"]:
            topics.extend(domain["topics"])
        return topics
    
    def get_weak_topics(self):
        """Get user's weak areas sorted by error count"""
        weak_areas = self.memory.memory.get("weak_areas", {})
        return sorted(weak_areas.items(), key=lambda x: x[1], reverse=True)
    
    def get_domain_topics(self):
        """Return dict mapping domain name -> list of topics"""
        return {d["name"]: d["topics"] for d in self.syllabus["domains"]}

    def select_weighted_domain(self):
        """Pick a domain weighted by exam percentage"""
        domains = self.syllabus["domains"]
        names = [d["name"] for d in domains]
        weights = [DOMAIN_WEIGHTS.get(d["name"], 0.1) for d in domains]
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
        """Generate prompt for quiz questions"""
        difficulty = self.get_difficulty_level(topic)
        
        return f"""Generate {num_questions} multiple-choice questions about: {topic}

Difficulty level: {difficulty}
Exam: AWS Certified AI Practitioner (AIF-C01)

Requirements:
- Each question should have 4 options (A, B, C, D)
- Only one correct answer per question
- Include realistic distractors
- Focus on practical scenarios
- Match exam difficulty level

Format each question as:
Q[number]: [question text]
A) [option]
B) [option]
C) [option]
D) [option]

After all questions, provide:
ANSWERS: [comma-separated correct letters, e.g., "A, C, B, D, A"]
"""
    
    def get_difficulty_level(self, topic):
        """Determine difficulty based on user's history with topic"""
        weak_areas = self.memory.memory.get("weak_areas", {})
        error_count = weak_areas.get(topic, 0)
        
        if error_count == 0:
            return "Medium"
        elif error_count <= 2:
            return "Easy"
        else:
            return "Medium to Hard"
    
    def grade_answer_prompt(self, question, user_answer, correct_answer, topic):
        """Generate prompt for grading user's answer"""
        return f"""Grade this answer for an AWS AI Practitioner exam question.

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
        mem = self.memory.memory
        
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
        
        self.memory.save()
    
    def get_explanation_prompt(self, concept):
        """Generate prompt for explaining a concept"""
        return f"""Explain this AWS AI certification concept clearly and concisely: {concept}

Requirements:
- Use simple language
- Include a practical example
- Relate to AWS services when relevant
- Keep under 30 seconds of speech
- Be conversational and engaging

Focus on helping someone prepare for the AWS Certified AI Practitioner exam.
"""
    
    def get_progress_summary(self):
        """Generate detailed progress summary"""
        mem = self.memory.memory
        total = mem["total_questions"]
        correct = mem["correct_answers"]
        accuracy = (correct / total * 100) if total > 0 else 0
        
        weak_topics = self.get_weak_topics()[:3]  # Top 3 weak areas
        
        summary = f"""Your Progress Summary:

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
