"""Live-tab mechanical proofread. Warnings only; never quotes minutes text."""

from __future__ import annotations

import re
from typing import Any

from .findings import location_label

_ABBREVIATION = re.compile(
    r"\b(?:Mr|Mrs|Ms|Dr|Jr|Sr|Prof|Rev|etc|e\.g|i\.e|a\.m|p\.m|vs)\.",
    re.IGNORECASE,
)
_INITIAL = re.compile(r"\b[A-Z]\.")
_DECIMAL = re.compile(r"\d+\.\d+")
_ELLIPSIS = re.compile(r"\.\.\.|…")
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMAIL = re.compile(r"\b\S+@\S+\.\S+\b")
_QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”")
_SKELETON = re.compile(
    r"\bTBD\b|\bTODO\b|Full board \(unassigned\)|^Delivered by\s*$",
    re.IGNORECASE,
)
_MISSING_SPACE = re.compile(r"[.!?,;:][A-Za-z]")
_REPEATED_PUNCT = re.compile(r"([,.;:!?])\1+")
_DOUBLE_SPACE = re.compile(r" {2,}")
_REPEATED_WORD = re.compile(r"\b([A-Za-z']+)\s+\1\b", re.IGNORECASE)
_FIRST_PERSON = re.compile(r"\b(?:we|our|ours)\b", re.IGNORECASE)
_REDACTED_MARKER = "Executive session concluded"


def _mask_exceptions(text: str) -> str:
    masked = text
    for pattern in (
        _URL,
        _EMAIL,
        _QUOTED,
        _ELLIPSIS,
        _DECIMAL,
        _ABBREVIATION,
        _INITIAL,
    ):
        masked = pattern.sub(lambda match: "§" * len(match.group(0)), masked)
    return masked


def proofread_paragraph(
    text: str,
    *,
    section_number: int,
    paragraph_number: int,
    kind: str,
    is_bullet: bool,
) -> list[str]:
    stripped = text.strip()
    if not stripped:
        if is_bullet:
            return [
                f"{location_label(section_number, paragraph_number, 'bullet')}: "
                "empty bullet: expected text, actual empty"
            ]
        return []
    if stripped == _REDACTED_MARKER or _SKELETON.search(stripped):
        return []
    findings: list[str] = []
    label = location_label(section_number, paragraph_number, kind)
    if text[:1] == " ":
        findings.append(f"{label}: leading space: expected none, actual present")
    if text.rstrip("\n").endswith(" "):
        findings.append(f"{label}: trailing space: expected none, actual present")
    masked = _mask_exceptions(text)
    if _DOUBLE_SPACE.search(masked):
        findings.append(f"{label}: double space: expected single spaces, actual doubled")
    if _MISSING_SPACE.search(masked):
        findings.append(
            f"{label}: missing space after punctuation: expected a space, actual none"
        )
    if _REPEATED_PUNCT.search(masked):
        findings.append(
            f"{label}: repeated punctuation: expected one mark, actual repeated"
        )
    if _REPEATED_WORD.search(masked):
        findings.append(
            f"{label}: repeated adjacent word: expected one copy, actual repeated"
        )
    if _FIRST_PERSON.search(masked):
        findings.append(
            f"{label}: first-person wording: expected third person, actual we/our"
        )
    return findings


def proofread_parsed_paragraphs(parsed: list[dict[str, Any]]) -> list[str]:
    findings: list[str] = []
    for index, item in enumerate(parsed):
        if item.get("empty") and item.get("bullet") is None:
            continue
        kind = "bullet" if item.get("bullet") is not None else "body"
        findings.extend(
            proofread_paragraph(
                item.get("text") or "",
                section_number=int(item.get("section") or 0),
                paragraph_number=index,
                kind=kind,
                is_bullet=item.get("bullet") is not None,
            )
        )
    return findings
