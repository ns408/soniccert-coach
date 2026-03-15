"""
Application configuration for SonicCert Coach.
All values can be overridden via environment variables.
"""
import os
from dataclasses import dataclass, field


SUPPORTED_EXAMS = {
    "aif-c01": {
        "syllabus_id": "aws_ai_practitioner",
        "display_name": "AWS Certified AI Practitioner",
        "code": "AIF-C01",
        "difficulty_baseline": "Medium",
    },
    "aip-c01": {
        "syllabus_id": "aws_genai_professional",
        "display_name": "AWS Certified Generative AI Developer - Professional",
        "code": "AIP-C01",
        "difficulty_baseline": "Hard",
    },
}

DEFAULT_EXAM = "aif-c01"


def validate_exam_id(exam_id: str) -> str:
    """Validate and normalise exam ID. Raises SystemExit(1) on invalid input."""
    normalised = exam_id.strip().lower()
    if normalised not in SUPPORTED_EXAMS:
        valid = ", ".join(SUPPORTED_EXAMS.keys())
        print(f"Error: '{exam_id}' is not a supported exam. Valid choices: {valid}")
        raise SystemExit(1)
    return normalised


@dataclass
class Config:
    """Central config — reads from environment, falls back to sensible defaults."""

    aws_region: str = field(
        default_factory=lambda: os.getenv("AWS_REGION", "us-east-1")
    )
    model_lite: str = field(
        default_factory=lambda: os.getenv(
            "BEDROCK_MODEL_LITE", "us.amazon.nova-lite-v1:0"
        )
    )
    model_pro: str = field(
        default_factory=lambda: os.getenv(
            "BEDROCK_MODEL_PRO", "us.amazon.nova-pro-v1:0"
        )
    )
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )
    debug: bool = field(
        default_factory=lambda: os.getenv("DEBUG", "false").lower() == "true"
    )
    exam: str = field(
        default_factory=lambda: os.getenv("EXAM", DEFAULT_EXAM).lower()
    )
    guardrail_id: str = field(
        default_factory=lambda: os.getenv("GUARDRAIL_ID", "")
    )
    guardrail_version: str = field(
        default_factory=lambda: os.getenv("GUARDRAIL_VERSION", "DRAFT")
    )


# Module-level singleton — import this everywhere
config = Config()
