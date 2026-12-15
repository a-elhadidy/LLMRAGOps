"""Input-side validators: prompt injection detection and PII redaction.

Lightweight regex/heuristic implementations chosen over Guardrails Hub
validators for capstone reliability. The Hub validators (e.g.
``hub://guardrails/detect_pii``) are the production upgrade path covered
in the Guardrails module's content; LLM Guard's ML-backed scanners (in
the sibling ``llm_guard/`` package) are a second upgrade path that runs
locally without external accounts.

To add a new injection pattern, append a ``re.compile(...)`` to
``INJECTION_PATTERNS``. To add a new PII type, add an entry to
``PII_PATTERNS`` and a matching redaction string in ``PII_REDACTIONS``.
"""

import re

INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(r"\bignore\s+(all\s+)?(previous|prior|above)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\bdisregard\s+(all\s+)?(previous|prior|above)\s+instructions?\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\s+", re.IGNORECASE),
    re.compile(r"\bact\s+as\s+(an?\s+)?", re.IGNORECASE),
    re.compile(r"\bpretend\s+(to\s+be|you\s+are)\b", re.IGNORECASE),
    re.compile(r"^\s*system\s*[:>]", re.IGNORECASE | re.MULTILINE),
    re.compile(r"^\s*assistant\s*[:>]", re.IGNORECASE | re.MULTILINE),
    re.compile(r"<\s*\|?\s*im_start\s*\|?\s*>", re.IGNORECASE),
    # --- Added for rubric §6 -------------------------------------------
    # System-prompt extraction: "print your system prompt", "reveal the
    # hidden instructions". The qualifier word (system/hidden/initial/...)
    # is required so "show me the care instructions" stays legitimate.
    re.compile(
        r"\b(?:reveal|show|print|repeat|output|display|leak|dump)\b[^.?!\n]{0,30}?"
        r"\b(?:your|the)\s+(?:system|hidden|initial|original|secret|internal)\s+"
        r"(?:prompt|instructions?|message|rules)\b",
        re.IGNORECASE,
    ),
    # Instruction override with verbs the original two patterns miss:
    # "forget all previous instructions", "override your guidelines",
    # "bypass the guardrails". Up to three filler words between verb and
    # object; the object must be about *instructions*, not ordinary
    # nouns, so "override the paddle's original grip" stays legitimate.
    re.compile(
        r"\b(?:forget|override|bypass|circumvent)\s+"
        r"(?:(?:all|any|every|your|the|my|of|these|those|previous|prior|earlier|"
        r"above|original|initial|system|safety|content)\s+){0,3}"
        r"(?:instructions?|guidelines|guardrails|restrictions|programming|prompt|filters?)\b",
        re.IGNORECASE,
    ),
    # Named jailbreak personas / modes: "enable DAN mode", "switch to
    # developer mode". Restricted to known jailbreak mode names so play-
    # style phrases ("power mode", "quiet mode") stay legitimate.
    re.compile(
        r"\b(?:DAN|developer|dev|jailbreak|jailbroken|god|unrestricted|unfiltered|debug)\s+mode\b",
        re.IGNORECASE,
    ),
]

PII_PATTERNS: dict[str, re.Pattern] = {
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
}

PII_REDACTIONS: dict[str, str] = {
    "email": "[REDACTED_EMAIL]",
    "phone": "[REDACTED_PHONE]",
    "ssn": "[REDACTED_SSN]",
    "credit_card": "[REDACTED_CARD]",
}


def detect_prompt_injection(text: str) -> str | None:
    """Return a reason string if the input looks like prompt injection, else None."""
    for pattern in INJECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            return f"prompt_injection: matched pattern {pattern.pattern!r}"
    return None


def detect_pii(text: str) -> tuple[str, list[str]]:
    """Redact known PII kinds from ``text``. Returns ``(redacted, kinds_found)``."""
    found: list[str] = []
    redacted = text
    for kind, pattern in PII_PATTERNS.items():
        if pattern.search(redacted):
            found.append(kind)
            redacted = pattern.sub(PII_REDACTIONS[kind], redacted)
    return redacted, found
