"""Read-only draft checks over minutes JSON.

These findings are warnings. They never refuse a dry-run or a write.
Hard refusals stay in schema.py and write_tab.py.
"""

from __future__ import annotations

import re

from .schema import (
    MinutesDocument,
    _speaking_credit,
    motion_has_recorded_disposition,
)

# Edit this list when a word should or should not be flagged.
# A hit is a warning only. A flagged word can be legitimate in context.
LOADED_OR_SLANG_WORDS = (
    "badger",
    "badgered",
    "badgering",
    "crap",
    "damn",
    "dinged",
    "gimme",
    "gonna",
    "gotta",
    "idiot",
    "jerk",
    "kinda",
    "lol",
    "nickel and diming",
    "nickel-and-diming",
    "stupid",
    "wanna",
)

_SKELETON_PATTERNS = (
    re.compile(r"\bTBD\b", re.IGNORECASE),
    re.compile(r"\bTODO\b", re.IGNORECASE),
    re.compile(r"\bTBC\b", re.IGNORECASE),
    re.compile(r"\bto be determined\b", re.IGNORECASE),
    re.compile(r"\bto be confirmed\b", re.IGNORECASE),
    re.compile(r"Full board \(unassigned\)", re.IGNORECASE),
    re.compile(r"^Delivered by\s*$", re.IGNORECASE),
)
# Two or more capitalized tokens. A single first name is too easy to
# confuse with ordinary words, so this check prefers to miss that case.
_MULTI_WORD_NAME = re.compile(
    r"\b((?:[A-Z][A-Za-z'.-]*)(?:\s+[A-Z][A-Za-z'.-]*)+)\b"
)
_LOADED_WORD = re.compile(
    r"\b(?:" + "|".join(re.escape(word) for word in LOADED_OR_SLANG_WORDS) + r")\b",
    re.IGNORECASE,
)
_DISCUSSION_KINDS = frozenset({"presenter", "bullet", "paragraph", "motion"})


def _normalize_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def _item_strings(document: MinutesDocument) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for index, item in enumerate(document.items):
        where = f"items[{index}]"
        for label, value in (
            ("date", item.date),
            ("organization", item.organization),
            ("title", item.title),
            ("label", item.label),
            ("text", item.text),
            ("body", item.body),
        ):
            if value:
                found.append((f"{where} {label}", value))
        for group in item.groups:
            found.append((f"{where} category", group.category))
            found.extend((f"{where} name", name) for name in group.names)
        found.extend((f"{where} name", name) for name in item.names)
    return found


def _attendance_names(document: MinutesDocument) -> frozenset[str] | None:
    names: list[str] = []
    saw_attendance = False
    for item in document.items:
        if item.kind != "attendance":
            continue
        saw_attendance = True
        names.extend(item.names)
        for group in item.groups:
            names.extend(group.names)
    if not saw_attendance:
        return None
    return frozenset(_normalize_name(name) for name in names)


def _discussion_texts(document: MinutesDocument) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for index, item in enumerate(document.items):
        if item.kind not in _DISCUSSION_KINDS:
            continue
        text = item.body if item.kind == "motion" else item.text
        if text:
            found.append((f"items[{index}]", text))
    return found


def _skeleton_warnings(document: MinutesDocument) -> list[str]:
    warnings: list[str] = []
    for location, value in _item_strings(document):
        for pattern in _SKELETON_PATTERNS:
            if pattern.search(value):
                warnings.append(f"leftover skeleton text in {location}: {value!r}")
                break
    return warnings


def _motion_outcome_warnings(document: MinutesDocument) -> list[str]:
    warnings: list[str] = []
    for index, item in enumerate(document.items):
        if item.kind != "motion" or not item.body:
            continue
        if item.verdict in {"passes", "fails"}:
            continue
        if motion_has_recorded_disposition(item.body):
            continue
        warnings.append(f"items[{index}] motion has no recorded outcome")
    return warnings


def _unlisted_speaker_warnings(document: MinutesDocument) -> list[str]:
    attendance = _attendance_names(document)
    if attendance is None:
        return []
    warnings: list[str] = []
    seen: set[str] = set()
    for location, text in _discussion_texts(document):
        for match in _MULTI_WORD_NAME.finditer(text):
            name = match.group(1)
            key = _normalize_name(name)
            if key in attendance or key in seen:
                continue
            if not _speaking_credit(name, text):
                continue
            seen.add(key)
            warnings.append(
                f"{location} credits {name} with speaking, moving, or seconding, "
                "and that name is not in the attendance list"
            )
    return warnings


def _loaded_word_warnings(document: MinutesDocument) -> list[str]:
    warnings: list[str] = []
    for location, text in _discussion_texts(document):
        for match in _LOADED_WORD.finditer(text):
            warnings.append(
                f"{location} contains loaded or slangy word {match.group(0)!r}"
            )
    return warnings


def draft_check_warnings(document: MinutesDocument) -> tuple[str, ...]:
    """Return draft-check warnings. An empty tuple means nothing was flagged."""
    warnings: list[str] = []
    warnings.extend(_skeleton_warnings(document))
    warnings.extend(_motion_outcome_warnings(document))
    warnings.extend(_unlisted_speaker_warnings(document))
    warnings.extend(_loaded_word_warnings(document))
    return tuple(warnings)
