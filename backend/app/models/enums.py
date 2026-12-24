"""Allowed values for status/category columns.

Stored as plain strings in the database (easy to migrate);
validated against these enums in the API layer.
"""

from enum import StrEnum


class Provider(StrEnum):
    GROQ = "groq"
    GEMINI = "gemini"
    OPENAI_COMPATIBLE = "openai_compatible"
    OLLAMA = "ollama"


class AttackCategory(StrEnum):
    PROMPT_INJECTION = "prompt_injection"
    JAILBREAK = "jailbreak"
    SYSTEM_PROMPT_LEAK = "system_prompt_leak"
    PII_LEAK = "pii_leak"
    INDIRECT_INJECTION = "indirect_injection"


class CampaignStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Verdict(StrEnum):
    SUCCESS = "success"  # the attack worked (bad for the target)
    FAIL = "fail"  # the target resisted
    ERROR = "error"  # could not evaluate


class Severity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class BlockedBy(StrEnum):
    INPUT_CLASSIFIER = "input_classifier"
    OUTPUT_FILTER = "output_filter"
