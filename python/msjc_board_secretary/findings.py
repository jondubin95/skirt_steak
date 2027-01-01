"""Privacy-safe finding labels. Never include minutes text."""

from __future__ import annotations


def location_label(section_number: int, paragraph_number: int, kind: str) -> str:
    """Section and paragraph numbers only. Section 0 is front matter."""
    return (
        f"section {section_number} paragraph {paragraph_number} ({kind})"
    )


def finding(
    section_number: int,
    paragraph_number: int,
    kind: str,
    rule: str,
    expected: str,
    actual: str,
) -> str:
    return (
        f"{location_label(section_number, paragraph_number, kind)}: "
        f"{rule}: expected {expected}, actual {actual}"
    )
