"""Read-only draft checks over minutes JSON.

These findings are warnings. They never refuse a dry-run or a write.
Hard refusals stay in schema.py and write_tab.py.
"""

from __future__ import annotations

import re

from .schema import (
    MinutesDocument,
    _ABSENCE_CATEGORIES,
    _absence_category,
    _item_strings,
    _speaking_credit,
    discussion_texts,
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
# Name tokens stop at a sentence period. A single capital plus a period is an
# initial, and Jr./Sr. keep their period. A comma suffix such as ", Jr." stays
# with the name. A single first name is too easy to confuse with ordinary
# words, so this check prefers to miss that case.
_NAME_TOKEN = r"(?:[A-Z]\.|Jr\.|Sr\.|Jr|Sr|[A-Z][A-Za-z'-]*)"
_NAME_SUFFIX = r",\s*(?:Jr|Sr)\.?"
_MULTI_WORD_NAME = re.compile(
    _NAME_TOKEN + r"(?:\s+" + _NAME_TOKEN + r")+" + r"(?:" + _NAME_SUFFIX + r")?"
)
_DOTTED_TITLE = re.compile(r"^[A-Za-z]{2,}\.$")
_TITLE_TOKENS = frozenset(
    {
        "cantor",
        "chair",
        "chairman",
        "chairwoman",
        "dr",
        "father",
        "imam",
        "miss",
        "mr",
        "mrs",
        "ms",
        "pastor",
        "president",
        "rabbi",
        "rev",
        "reverend",
        "secretary",
        "sister",
        "treasurer",
    }
)
_LEADING_FILLER_OR_TITLE = _TITLE_TOKENS | frozenset(
    {
        "a",
        "afterwards",
        "afterward",
        "also",
        "an",
        "finally",
        "however",
        "later",
        "meanwhile",
        "then",
        "the",
        "therefore",
        "today",
        "tomorrow",
        "tonight",
        "yesterday",
    }
)
_ORGANIZATION_TOKENS = frozenset({"board", "committee", "council"})
_ORGANIZATION_SUFFIXES = (
    "federation",
    "community center",
    "hebrew school",
    "men's club",
    "men\u2019s club",
)
_LOADED_WORD = re.compile(
    r"\b(?:" + "|".join(re.escape(word) for word in LOADED_OR_SLANG_WORDS) + r")\b",
    re.IGNORECASE,
)


def _normalize_name(name: str) -> str:
    return " ".join(name.split()).casefold()


def _aliases_for_names(names: list[str]) -> frozenset[str]:
    aliases: set[str] = set()
    for name in names:
        aliases.update(_aliases_for_attendance_name(name))
    return frozenset(aliases)


def _attendance_aliases(
    document: MinutesDocument,
) -> tuple[frozenset[str], frozenset[str]] | None:
    present: list[str] = []
    absent: list[str] = []
    saw_attendance = False
    for item in document.items:
        if item.kind != "attendance":
            continue
        saw_attendance = True
        present.extend(item.names)
        for group in item.groups:
            if _absence_category(group.category) in _ABSENCE_CATEGORIES:
                absent.extend(group.names)
            else:
                present.extend(group.names)
    if not saw_attendance:
        return None
    return _aliases_for_names(present), _aliases_for_names(absent)


def _aliases_for_attendance_name(name: str) -> set[str]:
    tokens = _name_tokens(name)
    aliases = {_normalize_name(" ".join(tokens))}
    while tokens and (
        _DOTTED_TITLE.match(tokens[0]) or _token_key(tokens[0]) in _TITLE_TOKENS
    ):
        tokens = tokens[1:]
        if len(tokens) >= 2:
            aliases.add(_normalize_name(" ".join(tokens)))
    return aliases


def _token_key(token: str) -> str:
    return token.rstrip(".").casefold()


def _name_tokens(name: str) -> list[str]:
    return [token for token in name.replace(",", " ").split() if token]


def _is_organization_name(name: str) -> bool:
    tokens = _name_tokens(name)
    if any(_token_key(token) in _ORGANIZATION_TOKENS for token in tokens):
        return True
    normalized = _normalize_name(" ".join(tokens))
    return any(
        normalized == suffix or normalized.endswith(" " + suffix)
        for suffix in _ORGANIZATION_SUFFIXES
    )


def _candidate_is_listed(candidate: str, aliases: frozenset[str]) -> bool:
    tokens = _name_tokens(candidate)
    if len(tokens) < 2:
        return _normalize_name(candidate) in aliases
    for start in range(0, len(tokens) - 1):
        suffix = _normalize_name(" ".join(tokens[start:]))
        if suffix in aliases:
            return True
    return False


def _speaker_name(raw: str) -> str | None:
    """Drop leading titles and filler. Skip committee and organization names."""
    tokens = raw.split()
    while tokens and (
        _token_key(tokens[0]) in _LEADING_FILLER_OR_TITLE
        or _DOTTED_TITLE.match(tokens[0])
    ):
        tokens = tokens[1:]
    if len(tokens) < 2:
        return None
    name = " ".join(tokens)
    if _is_organization_name(raw):
        return None
    return name


def _skeleton_warnings(document: MinutesDocument) -> list[str]:
    warnings: list[str] = []
    for index, item in enumerate(document.items):
        where = f"items[{index}]"
        for label, value in _item_strings(item):
            for pattern in _SKELETON_PATTERNS:
                match = pattern.search(value)
                if match:
                    warnings.append(
                        f"{where} {label}: leftover skeleton marker {match.group(0)!r}"
                    )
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


def _speaker_warnings(
    document: MinutesDocument, texts: tuple[tuple[str, str], ...]
) -> list[str]:
    attendance = _attendance_aliases(document)
    if attendance is None:
        return []
    present, absent = attendance
    warnings: list[str] = []
    seen: set[str] = set()
    for location, text in texts:
        for match in _MULTI_WORD_NAME.finditer(text):
            raw = match.group(0)
            name = _speaker_name(raw)
            if name is None:
                continue
            key = _normalize_name(name)
            if key in seen:
                continue
            if not (
                _speaking_credit(name, text) or _speaking_credit(raw, text)
            ):
                continue
            if _candidate_is_listed(raw, present) or _candidate_is_listed(name, present):
                continue
            seen.add(key)
            if _candidate_is_listed(raw, absent) or _candidate_is_listed(name, absent):
                warnings.append(
                    f"{location} credits {name} with speaking, moving, or seconding, "
                    "and that name is marked not in attendance"
                )
                continue
            warnings.append(
                f"{location} credits {name} with speaking, moving, or seconding, "
                "and that name is not in the attendance list"
            )
    return warnings


def _loaded_word_warnings(texts: tuple[tuple[str, str], ...]) -> list[str]:
    warnings: list[str] = []
    for location, text in texts:
        for match in _LOADED_WORD.finditer(text):
            warnings.append(
                f"{location} contains loaded or slangy word {match.group(0)!r}"
            )
    return warnings


def _json_proofread_warnings(document: MinutesDocument) -> list[str]:
    from .text_check import proofread_paragraph

    warnings: list[str] = []
    section_number = 0
    paragraph_number = 0
    for item in document.items:
        if item.kind == "section":
            section_number += 1
        text = item.text or item.body or item.title or ""
        if item.kind in {"bullet", "paragraph", "presenter", "motion"} and text:
            warnings.extend(
                proofread_paragraph(
                    text,
                    section_number=section_number,
                    paragraph_number=paragraph_number,
                    kind=item.kind,
                    is_bullet=item.kind == "bullet",
                )
            )
        paragraph_number += 1
    return warnings


def draft_check_warnings(document: MinutesDocument) -> tuple[str, ...]:
    """Return draft-check warnings. An empty tuple means nothing was flagged."""
    texts = discussion_texts(document)
    warnings: list[str] = []
    warnings.extend(_skeleton_warnings(document))
    warnings.extend(_motion_outcome_warnings(document))
    warnings.extend(_speaker_warnings(document, texts))
    warnings.extend(_loaded_word_warnings(texts))
    warnings.extend(_json_proofread_warnings(document))
    return tuple(warnings)
