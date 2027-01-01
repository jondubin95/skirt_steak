"""Detect pending suggestions and open comments. Fail closed on uncertainty.

Stdout and errors name counts and ids only. They never include minutes text
or comment bodies.
"""

from __future__ import annotations

from typing import Any

from .schema import WriteGuardError

SUGGESTION_ID_KEYS = (
    "suggestedInsertionIds",
    "suggestedDeletionIds",
    "suggestedTextStyleChanges",
    "suggestedParagraphStyleChanges",
    "suggestedBulletChanges",
    "suggestedListChanges",
    "suggestedNamedStyleChanges",
    "suggestedTableCellStyleChanges",
    "suggestedTableRowStyleChanges",
    "suggestedDocumentStyleChanges",
)


def _collect_suggestion_ids(node: Any, found: set[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key in SUGGESTION_ID_KEYS:
                if isinstance(value, list):
                    found.update(str(item) for item in value if item)
                elif isinstance(value, dict):
                    found.update(str(item) for item in value if item)
                elif value:
                    found.add(str(value))
            else:
                _collect_suggestion_ids(value, found)
        return
    if isinstance(node, list):
        for item in node:
            _collect_suggestion_ids(item, found)


def pending_suggestion_ids(document_or_tab: dict[str, Any]) -> tuple[str, ...]:
    """Return suggestion ids found on a Docs read. Empty means none were present."""
    found: set[str] = set()
    _collect_suggestion_ids(document_or_tab, found)
    return tuple(sorted(found))


def tab_pending_suggestion_ids(tab: dict[str, Any]) -> tuple[str, ...]:
    return pending_suggestion_ids(tab.get("documentTab") or tab)


def open_comment_ids(comments: list[dict[str, Any]]) -> tuple[str, ...]:
    found: list[str] = []
    for comment in comments:
        if comment.get("resolved") is True:
            continue
        comment_id = comment.get("id")
        if not comment_id:
            raise WriteGuardError(
                "open comments could not be verified: a comment had no id"
            )
        found.append(str(comment_id))
    return tuple(found)


def refuse_if_review_open(
    *,
    tab: dict[str, Any],
    open_comments: list[dict[str, Any]] | None,
    action: str,
) -> None:
    """Refuse a rewrite or transfer when review state is open or unknown."""
    if open_comments is None:
        raise WriteGuardError(
            f"refusing to {action}: open comments could not be verified"
        )
    suggestion_ids = tab_pending_suggestion_ids(tab)
    comment_ids = open_comment_ids(open_comments)
    reasons: list[str] = []
    if suggestion_ids:
        reasons.append(f"{len(suggestion_ids)} pending suggestion(s)")
    if comment_ids:
        reasons.append(f"{len(comment_ids)} open comment(s)")
    if reasons:
        raise WriteGuardError(
            f"refusing to {action}: target tab has " + " and ".join(reasons)
        )


def inspect_suggestion_batch_response(
    response: dict[str, Any],
    *,
    expected_count: int,
    accept_count: int,
    reject_count: int,
) -> None:
    """Fail unless the live batch reply reports every accept and reject.

    documents.batchUpdate returns empty replies for acceptSuggestion and
    rejectSuggestion. Success is suggestionResponses plus commentUpdateState
    ALL_SAVED. A missing id or a 404 aborts the whole batch.
    """
    replies = response.get("replies")
    if not isinstance(replies, list) or len(replies) != expected_count:
        raise WriteGuardError(
            "suggestion batch did not return one reply per request; "
            "partial failure is not complete"
        )
    comment_update_state = response.get("commentUpdateState")
    if comment_update_state != "ALL_SAVED":
        raise WriteGuardError(
            f"commentUpdateState {comment_update_state!r} is not ALL_SAVED; "
            "partial failure is not complete"
        )
    suggestion_responses = response.get("suggestionResponses")
    if not isinstance(suggestion_responses, list) or len(suggestion_responses) != expected_count:
        raise WriteGuardError(
            "suggestionResponses count did not match the request; "
            "partial failure is not complete"
        )
    accepted = 0
    rejected = 0
    for item in suggestion_responses:
        accepted += len((item or {}).get("acceptedSuggestionIds") or [])
        rejected += len((item or {}).get("rejectedSuggestionIds") or [])
    if accepted != accept_count or rejected != reject_count:
        raise WriteGuardError(
            "suggestionResponses did not confirm every accepted and rejected id; "
            "partial failure is not complete"
        )
