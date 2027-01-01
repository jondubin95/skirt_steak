#!/usr/bin/env python3
"""Guarded writer for one Google Docs tab.

Dry-run is the default and does not load credentials or call Google.
A real write requires --write, an expected document title, distinct input
and output tabs, and the revisionId from the preceding read on every batch.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, TextIO

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT / "python") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "python"))

from msjc_board_secretary.builder import (  # noqa: E402
    attach_write_control,
    blank_paragraph_requests,
    disc_requests,
    document_to_paragraphs,
    flatten_tabs,
    nesting_requests,
    paragraph_text,
    preflight_paragraphs,
    requests_for_replace,
    strip_spilled_bullets,
    tabs_matching_title,
)
from msjc_board_secretary.draft_check import draft_check_warnings  # noqa: E402
from msjc_board_secretary.draft_reader import (  # noqa: E402
    DraftReadError,
    normalized_plain_text,
    planned_plain_text,
    read_minutes_tab,
)
from msjc_board_secretary.format_check import (  # noqa: E402
    FormatCheckError,
    check_minutes_format,
)
from msjc_board_secretary.review_guard import (  # noqa: E402
    inspect_suggestion_batch_response,
    refuse_if_review_open,
    tab_pending_suggestion_ids,
)
from msjc_board_secretary.schema import (  # noqa: E402
    MinutesDocument,
    WriteGuardError,
    absent_speaker_conflicts,
    load_minutes_document,
    minutes_phrase_errors,
    minutes_shape_errors,
    validate_target_identity,
    validate_write_guards,
)

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.file",
]
DEFAULT_CREDS = REPO_ROOT / "Sensitive" / "credentials.json"
DEFAULT_TOKEN = REPO_ROOT / "Sensitive" / "google" / "gdocs_token.json"
REAUTH_MESSAGE = (
    "Google token refresh failed. Run "
    "python python/msjc_board_secretary/reauth.py from the repo "
    "root, complete the sign-in prompt where it is shown, then retry this command."
)
RECOVERY_MESSAGE = (
    "Pass 1 replaced the tab, and re-running the exact same CLI command with "
    "--write will cleanly wipe and rebuild the tab from the private JSON file."
)
PASS_NAMES = ("replace", "nesting", "discs", "blanks", "strip")
SOURCE_TAB_TITLE = "Notes"
BLOCKED_OUTPUT_TAB_TITLES = frozenset({"notes", "executive session"})


def input_is_private(path: Path, repo_root: Path = REPO_ROOT) -> bool:
    """True when the file is under Sensitive/ or outside the repo."""
    resolved = path.resolve()
    try:
        resolved.relative_to((repo_root / "Sensitive").resolve())
        return True
    except ValueError:
        pass
    try:
        resolved.relative_to(repo_root.resolve())
    except ValueError:
        return True
    return False


def find_tab(tabs: list[dict[str, Any]], title: str) -> dict[str, Any]:
    matches = tabs_matching_title(tabs, title)
    if len(matches) == 1:
        return matches[0]
    titles = [
        (tab.get("tabProperties") or {}).get("title") for tab in flatten_tabs(tabs)
    ]
    if not matches:
        raise WriteGuardError(f"Tab {title!r} not found. Available: {titles}")
    raise WriteGuardError(
        f"Tab {title!r} is ambiguous; {len(matches)} tabs share that title"
    )


def refuse_notes_output(output_tab: str) -> None:
    folded = output_tab.strip().casefold()
    if folded == SOURCE_TAB_TITLE.casefold():
        raise WriteGuardError("refusing to write the Notes tab")
    if folded in BLOCKED_OUTPUT_TAB_TITLES:
        raise WriteGuardError("refusing to write the Executive Session tab")


def tab_id_of(tab: dict[str, Any]) -> str:
    return str((tab.get("tabProperties") or {}).get("tabId") or "")


def tab_title_of(tab: dict[str, Any]) -> str:
    return str((tab.get("tabProperties") or {}).get("title") or "")


def full_tab_replace_is_confirmed(
    *,
    document_title: str,
    output_tab: str,
    confirmed_document_title: str,
    confirmed_output_tab: str,
) -> bool:
    """True only when the request named both the document and the output tab.

    Blank titles do not match. The CLI requires those flags first; a direct
    caller can still pass blanks, and blanks must not count as confirmation.
    """
    return (
        bool(document_title)
        and bool(output_tab)
        and confirmed_document_title == document_title
        and confirmed_output_tab == output_tab
    )


def require_full_tab_confirmation(
    *,
    document_title: str,
    output_tab: str,
    confirmed_document_title: str,
    confirmed_output_tab: str,
    input_stream: TextIO,
    output_stream: TextIO,
) -> None:
    """Stop before a full-tab replace unless both titles were named.

    A matching document title with no output tab is not confirmation. When
    the names were not both supplied, a terminal may type them. A non-interactive
    caller is refused instead of waiting.
    """
    if full_tab_replace_is_confirmed(
        document_title=document_title,
        output_tab=output_tab,
        confirmed_document_title=confirmed_document_title,
        confirmed_output_tab=confirmed_output_tab,
    ):
        return
    if not input_stream.isatty():
        raise WriteGuardError(
            "refusing to replace the tab until the request names both "
            "the exact document title and the output tab"
        )
    print(
        "This replaces the entire "
        f"{output_tab!r} tab of {document_title!r}. "
        "Type the document title, a tab, and the output tab title to continue.",
        file=output_stream,
    )
    line = input_stream.readline()
    if line.rstrip("\r\n") != f"{document_title}\t{output_tab}":
        raise WriteGuardError(
            "refusing to replace the tab without confirmation of both "
            "the document title and the output tab"
        )


def tab_end_index(tab: dict[str, Any]) -> int:
    content = (tab.get("documentTab") or {}).get("body", {}).get("content") or []
    if not content:
        return 2
    return int(content[-1]["endIndex"])


def load_credentials(creds_path: Path, token_path: Path) -> Any:
    """Load or refresh OAuth credentials. Does not invent a client from the environment."""
    from msjc_board_secretary.auth import load_credentials as load_oauth_credentials

    return load_oauth_credentials(
        creds_path,
        token_path,
        SCOPES,
        refresh_failure_message=REAUTH_MESSAGE,
    )


def build_docs_service(creds: Any) -> Any:
    from googleapiclient.discovery import build

    return build("docs", "v1", credentials=creds, cache_discovery=False)


def build_drive_service(creds: Any) -> Any:
    from googleapiclient.discovery import build

    return build("drive", "v3", credentials=creds, cache_discovery=False)


def docs_client(creds_path: Path, token_path: Path) -> GoogleDocsClient:
    creds = load_credentials(creds_path, token_path)
    return GoogleDocsClient(build_docs_service(creds), build_drive_service(creds))


class GoogleDocsClient:
    """Thin documents.get / documents.batchUpdate wrapper."""

    def __init__(self, service: Any, drive_service: Any | None = None) -> None:
        self._service = service
        self._drive = drive_service

    def get_document(
        self, document_id: str, suggestions_view_mode: str | None = None
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "documentId": document_id,
            "includeTabsContent": True,
        }
        if suggestions_view_mode:
            kwargs["suggestionsViewMode"] = suggestions_view_mode
        return self._service.documents().get(**kwargs).execute()

    def batch_update(self, document_id: str, body: dict[str, Any]) -> dict[str, Any]:
        return (
            self._service.documents()
            .batchUpdate(documentId=document_id, body=body)
            .execute()
        )

    def list_open_comments(self, document_id: str) -> list[dict[str, Any]]:
        if self._drive is None:
            raise WriteGuardError(
                "open comments could not be verified: Drive client is missing"
            )
        comments: list[dict[str, Any]] = []
        page_token = None
        try:
            while True:
                request = self._drive.comments().list(
                    fileId=document_id,
                    pageSize=100,
                    pageToken=page_token,
                    fields="nextPageToken,comments(id,resolved)",
                )
                payload = request.execute()
                comments.extend(payload.get("comments") or [])
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
        except WriteGuardError:
            raise
        except Exception as exc:
            raise WriteGuardError(
                "open comments could not be verified under the writer credentials"
            ) from exc
        return [comment for comment in comments if comment.get("resolved") is not True]


def requests_for_pass(
    name: str,
    tab_id: str,
    paragraphs: list[Any],
    tab: dict[str, Any],
) -> list[dict[str, Any]]:
    if name == "replace":
        return requests_for_replace(tab_id, tab_end_index(tab), paragraphs)
    if name == "nesting":
        return nesting_requests(tab_id, tab, paragraphs)
    if name == "discs":
        return disc_requests(tab_id, tab, paragraphs)
    if name == "blanks":
        return blank_paragraph_requests(tab_id, tab)
    if name == "strip":
        return strip_spilled_bullets(tab_id, tab)
    raise WriteGuardError(f"unknown pass {name}")


def dry_run_summary(
    document: MinutesDocument, warnings: tuple[str, ...] | None = None
) -> dict[str, Any]:
    paragraphs = document_to_paragraphs(document)
    preflight_paragraphs(paragraphs)
    reqs = requests_for_replace("dry-run", 2, paragraphs)
    if warnings is None:
        warnings = draft_check_warnings(document)
    return {
        "mode": "dry-run",
        "paragraphs": len(paragraphs),
        "pass1Requests": len(reqs),
        "draftCheckWarnings": list(warnings),
    }


def _reload_output_tab(
    client: Any,
    document_id: str,
    *,
    expected_title: str,
    output_tab: str,
    pinned_tab_id: str,
) -> tuple[dict[str, Any], str]:
    doc = client.get_document(document_id)
    tab = find_tab(doc.get("tabs") or [], output_tab)
    revision = str(doc.get("revisionId") or "")
    validate_target_identity(
        actual_title=str(doc.get("title") or ""),
        expected_title=expected_title,
        actual_output_tab=tab_title_of(tab),
        expected_output_tab=output_tab,
        revision_id=revision,
    )
    if tab_id_of(tab) != pinned_tab_id:
        raise WriteGuardError(
            f"output tab id {tab_id_of(tab)!r} does not match pinned {pinned_tab_id!r}"
        )
    return tab, revision


def open_comments_or_refuse(client: Any, document_id: str, action: str) -> list[dict[str, Any]]:
    lister = getattr(client, "list_open_comments", None)
    if lister is None:
        raise WriteGuardError(
            f"refusing to {action}: open comments could not be verified"
        )
    try:
        comments = lister(document_id)
    except WriteGuardError:
        raise
    except Exception as exc:
        raise WriteGuardError(
            f"refusing to {action}: open comments could not be verified"
        ) from exc
    if comments is None:
        raise WriteGuardError(
            f"refusing to {action}: open comments could not be verified"
        )
    return list(comments)


def perform_write(
    client: Any,
    document: MinutesDocument,
    *,
    document_id: str,
    expected_title: str,
    input_tab: str,
    output_tab: str,
) -> dict[str, Any]:
    refuse_notes_output(output_tab)
    reasons: list[str] = []
    conflicts = absent_speaker_conflicts(document)
    if conflicts:
        reasons.append(
            "marked not in attendance and credited with a speaking part: "
            + ", ".join(conflicts)
        )
    reasons.extend(minutes_shape_errors(document))
    if reasons:
        raise WriteGuardError("refusing the minutes: " + "; ".join(reasons))
    paragraphs = document_to_paragraphs(document)
    preflight_paragraphs(paragraphs)
    doc = client.get_document(document_id)
    tabs = doc.get("tabs") or []
    target = find_tab(tabs, output_tab)
    if input_tab:
        source = find_tab(tabs, input_tab)
        validate_write_guards(
            write=True,
            input_tab_id=tab_id_of(source),
            output_tab_id=tab_id_of(target),
            actual_title=str(doc.get("title") or ""),
            expected_title=expected_title,
            actual_output_tab=tab_title_of(target),
            expected_output_tab=output_tab,
            revision_id=str(doc.get("revisionId") or ""),
        )
    else:
        if not tab_id_of(target):
            raise WriteGuardError("output tab id is required")
        validate_target_identity(
            actual_title=str(doc.get("title") or ""),
            expected_title=expected_title,
            actual_output_tab=tab_title_of(target),
            expected_output_tab=output_tab,
            revision_id=str(doc.get("revisionId") or ""),
        )
    refuse_if_review_open(
        tab=target,
        open_comments=open_comments_or_refuse(
            client, document_id, "rewrite the tab"
        ),
        action="rewrite the tab",
    )
    revision = str(doc.get("revisionId") or "")
    pinned_tab_id = tab_id_of(target)
    counts: dict[str, int] = {}
    completed = 0
    current = target
    try:
        for name in PASS_NAMES:
            reqs = requests_for_pass(name, pinned_tab_id, paragraphs, current)
            counts[name] = len(reqs)
            if not reqs:
                continue
            if not revision:
                raise WriteGuardError("missing document revisionId for writeControl")
            client.batch_update(
                document_id,
                attach_write_control({"requests": reqs}, revision),
            )
            completed += 1
            current, revision = _reload_output_tab(
                client,
                document_id,
                expected_title=expected_title,
                output_tab=output_tab,
                pinned_tab_id=pinned_tab_id,
            )
    except Exception:
        if completed >= 1:
            print(RECOVERY_MESSAGE, file=sys.stderr)
        raise
    return {
        "mode": "write",
        "documentTitle": expected_title,
        "outputTab": output_tab,
        "tabId": pinned_tab_id,
        "requestCounts": counts,
        "url": f"https://docs.google.com/document/d/{document_id}/edit",
    }


def _body_plain_text(content: list[dict[str, Any]]) -> str:
    chunks: list[str] = []
    for element in content:
        if "paragraph" in element:
            chunks.append(paragraph_text(element.get("paragraph") or {}))
            continue
        table = element.get("table")
        if table:
            for row in table.get("tableRows") or []:
                for cell in row.get("tableCells") or []:
                    chunks.append(_body_plain_text(cell.get("content") or []))
            continue
        if "sectionBreak" in element:
            continue
        raise WriteGuardError(
            "output tab contains a structure the replacement counter cannot read"
        )
    return "".join(chunks)


def tab_plain_text(tab: dict[str, Any]) -> str:
    content = (tab.get("documentTab") or {}).get("body", {}).get("content") or []
    return _body_plain_text(content)


def replace_all_request(tab_id: str, find_text: str, replacement: str) -> dict[str, Any]:
    return {
        "replaceAllText": {
            "containsText": {"text": find_text, "matchCase": True},
            "replaceText": replacement,
            "tabsCriteria": {"tabIds": [tab_id]},
        }
    }


def load_replace_pair(path: Path) -> tuple[str, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid replace JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise SystemExit("replace JSON must be an object")
    find_text = raw.get("find")
    replacement = raw.get("replaceWith")
    if not isinstance(find_text, str) or not find_text:
        raise SystemExit("replace JSON find must be a non-empty string")
    if not isinstance(replacement, str):
        raise SystemExit("replace JSON replaceWith must be a string")
    if find_text == replacement:
        raise SystemExit("replace JSON find and replaceWith are the same")
    if any(mark in find_text or mark in replacement for mark in ("\n", "\r", "\u2028", "\u2029")):
        raise SystemExit("replace JSON must not contain a paragraph break")
    return find_text, replacement


def perform_replace(
    client: Any,
    *,
    document_id: str,
    expected_title: str,
    output_tab: str,
    find_text: str,
    replacement: str,
) -> dict[str, Any]:
    """Replace one exact phrase on the output tab. Leave every other tab alone."""
    if not find_text or find_text == replacement:
        raise WriteGuardError("replace needs two different strings")
    refuse_notes_output(output_tab)
    doc = client.get_document(document_id)
    target = find_tab(doc.get("tabs") or [], output_tab)
    revision = str(doc.get("revisionId") or "")
    validate_target_identity(
        actual_title=str(doc.get("title") or ""),
        expected_title=expected_title,
        actual_output_tab=tab_title_of(target),
        expected_output_tab=output_tab,
        revision_id=revision,
    )
    matches = tab_plain_text(target).count(find_text)
    if matches != 1:
        raise WriteGuardError(
            f"{output_tab} contains {matches} matches; refusing to replace"
        )
    response = client.batch_update(
        document_id,
        attach_write_control(
            {"requests": [replace_all_request(tab_id_of(target), find_text, replacement)]},
            revision,
        ),
    )
    replies = response.get("replies") or []
    changed = ((replies[0] if replies else {}).get("replaceAllText") or {}).get(
        "occurrencesChanged"
    )
    if changed != 1:
        raise WriteGuardError(
            f"replacement changed {changed!r} occurrences; expected 1"
        )
    return {
        "mode": "replace",
        "documentTitle": expected_title,
        "outputTab": output_tab,
        "tabId": tab_id_of(target),
        "matches": 1,
        "url": f"https://docs.google.com/document/d/{document_id}/edit",
    }


def _parse_suggestion_ids(raw: str) -> tuple[str, ...]:
    ids = tuple(part.strip() for part in raw.split(",") if part.strip())
    if not ids:
        raise WriteGuardError("suggestion ids must be a non-empty comma-separated list")
    if len(set(ids)) != len(ids):
        raise WriteGuardError("suggestion ids must be unique")
    return ids


def perform_transfer(
    client: Any,
    *,
    source_document_id: str,
    source_title: str,
    source_tab: str,
    document_id: str,
    expected_title: str,
    output_tab: str,
) -> dict[str, Any]:
    """Parse an approved Draft tab and rewrite the main Minutes tab."""
    refuse_notes_output(output_tab)
    if source_tab.strip().casefold() != "minutes":
        raise WriteGuardError("transfer source tab must be Minutes")
    source_doc = client.get_document(source_document_id)
    if str(source_doc.get("title") or "") != source_title:
        raise WriteGuardError(
            "source document title does not match the expected Draft title"
        )
    source = find_tab(source_doc.get("tabs") or [], source_tab)
    source_comments = open_comments_or_refuse(
        client, source_document_id, "transfer the Draft tab"
    )
    try:
        raw = read_minutes_tab(source, open_comments=source_comments)
    except DraftReadError as exc:
        raise WriteGuardError(str(exc)) from exc
    document = load_minutes_document(raw)
    planned = planned_plain_text(document_to_paragraphs(document))
    draft_text = normalized_plain_text(source)
    if planned != draft_text:
        raise WriteGuardError(
            "transfer stopped: parsed Draft text does not match the live Draft tab"
        )
    target_doc = client.get_document(document_id)
    target = find_tab(target_doc.get("tabs") or [], output_tab)
    target_comments = open_comments_or_refuse(
        client, document_id, "transfer the Draft tab"
    )
    try:
        previous_raw = read_minutes_tab(target, open_comments=target_comments)
    except DraftReadError as exc:
        raise WriteGuardError(
            "transfer stopped: current main tab cannot be saved as restorable JSON"
        ) from exc
    previous_document = load_minutes_document(previous_raw)
    backup_dir = Path(tempfile.mkdtemp(prefix="msjc-transfer-"))
    backup_path = backup_dir / "pre-transfer-main.json"
    backup_path.write_text(json.dumps(previous_raw), encoding="utf-8")
    summary = perform_write(
        client,
        document,
        document_id=document_id,
        expected_title=expected_title,
        input_tab="",
        output_tab=output_tab,
    )
    after = client.get_document(document_id)
    written = find_tab(after.get("tabs") or [], output_tab)
    main_text = normalized_plain_text(written)
    if planned != main_text:
        perform_write(
            client,
            previous_document,
            document_id=document_id,
            expected_title=expected_title,
            input_tab="",
            output_tab=output_tab,
        )
        raise WriteGuardError(
            "transfer plain-text check failed; the main tab was restored from "
            f"the pre-transfer backup at {backup_path}"
        )
    summary["mode"] = "transfer"
    summary["backupPath"] = str(backup_path)
    summary["plainTextMatch"] = True
    return summary


def perform_suggestion_review(
    client: Any,
    *,
    document_id: str,
    expected_title: str,
    output_tab: str,
    accept_ids: tuple[str, ...],
    reject_ids: tuple[str, ...],
) -> dict[str, Any]:
    """Accept or reject exact suggestion ids. Never prints suggestion text."""
    refuse_notes_output(output_tab)
    overlap = set(accept_ids) & set(reject_ids)
    if overlap:
        raise WriteGuardError("the same suggestion id cannot be accepted and rejected")
    if not accept_ids and not reject_ids:
        raise WriteGuardError("pass at least one suggestion id to accept or reject")
    doc = client.get_document(document_id)
    target = find_tab(doc.get("tabs") or [], output_tab)
    revision = str(doc.get("revisionId") or "")
    validate_target_identity(
        actual_title=str(doc.get("title") or ""),
        expected_title=expected_title,
        actual_output_tab=tab_title_of(target),
        expected_output_tab=output_tab,
        revision_id=revision,
    )
    pending = set(tab_pending_suggestion_ids(target))
    requested = set(accept_ids) | set(reject_ids)
    missing = sorted(requested - pending)
    if missing:
        raise WriteGuardError(
            "refusing suggestion review: requested ids are not pending on the output tab"
        )
    requests: list[dict[str, Any]] = []
    for suggestion_id in accept_ids:
        requests.append({"acceptSuggestion": {"suggestionId": suggestion_id}})
    for suggestion_id in reject_ids:
        requests.append({"rejectSuggestion": {"suggestionId": suggestion_id}})
    response = client.batch_update(
        document_id,
        attach_write_control({"requests": requests}, revision),
    )
    inspect_suggestion_batch_response(
        response,
        expected_count=len(requests),
        accept_count=len(accept_ids),
        reject_count=len(reject_ids),
    )
    return {
        "mode": "suggestion-review",
        "documentTitle": expected_title,
        "outputTab": output_tab,
        "acceptedCount": len(accept_ids),
        "rejectedCount": len(reject_ids),
        "url": f"https://docs.google.com/document/d/{document_id}/edit",
    }


def _print_write_result(
    summary: dict[str, Any],
    client: Any,
    *,
    document_id: str,
    expected_title: str,
    output_tab: str,
) -> int:
    print(json.dumps(summary, indent=2))
    report_format_check(
        client,
        document_id=document_id,
        expected_title=expected_title,
        output_tab=output_tab,
        output_stream=sys.stderr,
    )
    return 0


def report_format_check(
    client: Any,
    *,
    document_id: str,
    expected_title: str,
    output_tab: str,
    output_stream: TextIO,
    suggestions_view_mode: str | None = None,
) -> bool:
    """Re-read the output tab and print format departures. Never writes."""
    try:
        if suggestions_view_mode:
            doc = client.get_document(
                document_id, suggestions_view_mode=suggestions_view_mode
            )
        else:
            doc = client.get_document(document_id)
        actual_title = str(doc.get("title") or "")
        if actual_title != expected_title:
            raise FormatCheckError(
                f"document title {actual_title!r} does not match expected {expected_title!r}"
            )
        report = check_minutes_format(doc, output_tab)
    except Exception as exc:  # noqa: BLE001
        # Docs client errors are not a fixed set. Report that the format was not verified.
        print(f"format was not verified: {exc}", file=output_stream)
        return False
    print(report.render(), file=output_stream)
    return True


def _load_document(path: Path) -> MinutesDocument:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid minutes JSON: {exc}") from exc
    return load_minutes_document(raw)


_REPLACE_FLAGS = (
    ("--document-id", "document_id"),
    ("--expected-document-title", "expected_document_title"),
    ("--output-tab", "output_tab"),
)
_FULL_WRITE_FLAGS = _REPLACE_FLAGS + (("--input-tab", "input_tab"),)


def _require_flags(
    args: argparse.Namespace, names: tuple[tuple[str, str], ...], action: str
) -> None:
    missing = [flag for flag, attr in names if not getattr(args, attr)]
    if missing:
        raise SystemExit(f"refusing to {action} without " + ", ".join(missing))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write minutes into one Docs tab.")
    parser.add_argument("--input", default="", help="Semantic minutes JSON path.")
    parser.add_argument(
        "--replace",
        default="",
        help="Private JSON with find and replaceWith. Changes one phrase on the output tab.",
    )
    parser.add_argument("--write", action="store_true", help="Mutate the output tab.")
    parser.add_argument(
        "--check-format",
        action="store_true",
        help="Read the output tab and print format departures. Does not write.",
    )
    parser.add_argument(
        "--preview-accepted-suggestions",
        action="store_true",
        help="Read-only format check with pending suggestions previewed as accepted.",
    )
    parser.add_argument(
        "--accept-suggestions",
        default="",
        help="Comma-separated suggestion ids to accept. Requires --write.",
    )
    parser.add_argument(
        "--reject-suggestions",
        default="",
        help="Comma-separated suggestion ids to reject. Requires --write.",
    )
    parser.add_argument(
        "--transfer-from-document-id",
        default="",
        help="Approved Draft document id. Transfer mode.",
    )
    parser.add_argument(
        "--transfer-from-document-title",
        default="",
        help="Approved Draft document title. Required for transfer.",
    )
    parser.add_argument(
        "--transfer-from-tab",
        default="",
        help="Approved Draft tab title. Required for transfer.",
    )
    parser.add_argument("--document-id", default="")
    parser.add_argument("--expected-document-title", default="")
    parser.add_argument("--input-tab", default="")
    parser.add_argument("--output-tab", default="")
    parser.add_argument(
        "--confirmed-document-title",
        default="",
        help="Document title the request already named. Required for a full-tab replace.",
    )
    parser.add_argument(
        "--confirmed-output-tab",
        default="",
        help="Output tab the request already named. Required for a full-tab replace.",
    )
    parser.add_argument("--creds", default=str(DEFAULT_CREDS))
    parser.add_argument("--token", default=str(DEFAULT_TOKEN))
    args = parser.parse_args(argv)

    if args.check_format or args.preview_accepted_suggestions:
        if args.write or args.input or args.replace:
            raise SystemExit(
                "pass --check-format or --preview-accepted-suggestions alone, "
                "without --write, --input, or --replace"
            )
        if args.check_format and args.preview_accepted_suggestions:
            raise SystemExit(
                "pass either --check-format or --preview-accepted-suggestions, not both"
            )
        _require_flags(args, _REPLACE_FLAGS, "check format")
        client = docs_client(Path(args.creds), Path(args.token))
        verified = report_format_check(
            client,
            document_id=args.document_id,
            expected_title=args.expected_document_title,
            output_tab=args.output_tab,
            output_stream=sys.stdout,
            suggestions_view_mode=(
                "PREVIEW_SUGGESTIONS_ACCEPTED"
                if args.preview_accepted_suggestions
                else None
            ),
        )
        return 0 if verified else 1

    if args.accept_suggestions or args.reject_suggestions:
        if args.input or args.replace:
            raise SystemExit(
                "pass suggestion review without --input or --replace"
            )
        if not args.write:
            raise SystemExit("refusing suggestion review without --write")
        _require_flags(args, _REPLACE_FLAGS, "review suggestions")
        try:
            refuse_notes_output(args.output_tab)
            accept_ids = (
                _parse_suggestion_ids(args.accept_suggestions)
                if args.accept_suggestions
                else ()
            )
            reject_ids = (
                _parse_suggestion_ids(args.reject_suggestions)
                if args.reject_suggestions
                else ()
            )
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        client = docs_client(Path(args.creds), Path(args.token))
        try:
            summary = perform_suggestion_review(
                client,
                document_id=args.document_id,
                expected_title=args.expected_document_title,
                output_tab=args.output_tab,
                accept_ids=accept_ids,
                reject_ids=reject_ids,
            )
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        return _print_write_result(
            summary,
            client,
            document_id=args.document_id,
            expected_title=args.expected_document_title,
            output_tab=args.output_tab,
        )

    if args.transfer_from_document_id:
        if args.input or args.replace or args.accept_suggestions or args.reject_suggestions:
            raise SystemExit("pass transfer without --input, --replace, or suggestion review")
        if not args.write:
            raise SystemExit("refusing transfer without --write")
        _require_flags(args, _REPLACE_FLAGS, "transfer")
        if not args.transfer_from_document_title or not args.transfer_from_tab:
            raise SystemExit(
                "refusing transfer without --transfer-from-document-title and --transfer-from-tab"
            )
        try:
            require_full_tab_confirmation(
                document_title=args.expected_document_title,
                output_tab=args.output_tab,
                confirmed_document_title=args.confirmed_document_title,
                confirmed_output_tab=args.confirmed_output_tab,
                input_stream=sys.stdin,
                output_stream=sys.stderr,
            )
            refuse_notes_output(args.output_tab)
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        client = docs_client(Path(args.creds), Path(args.token))
        try:
            summary = perform_transfer(
                client,
                source_document_id=args.transfer_from_document_id,
                source_title=args.transfer_from_document_title,
                source_tab=args.transfer_from_tab,
                document_id=args.document_id,
                expected_title=args.expected_document_title,
                output_tab=args.output_tab,
            )
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        return _print_write_result(
            summary,
            client,
            document_id=args.document_id,
            expected_title=args.expected_document_title,
            output_tab=args.output_tab,
        )

    if args.replace:
        if args.input:
            raise SystemExit("pass either --input or --replace, not both")
        if not args.write:
            raise SystemExit("refusing to replace without --write")
        _require_flags(args, _REPLACE_FLAGS, "replace")
        source = Path(args.replace)
        if not input_is_private(source):
            raise SystemExit(
                "replace JSON must live under Sensitive/ or outside the repo before --write"
            )
        find_text, replacement = load_replace_pair(source)
        phrase_errors = minutes_phrase_errors(replacement)
        if phrase_errors:
            raise SystemExit("refusing the replacement: " + "; ".join(phrase_errors))
        try:
            refuse_notes_output(args.output_tab)
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        client = docs_client(Path(args.creds), Path(args.token))
        try:
            summary = perform_replace(
                client,
                document_id=args.document_id,
                expected_title=args.expected_document_title,
                output_tab=args.output_tab,
                find_text=find_text,
                replacement=replacement,
            )
        except WriteGuardError as exc:
            raise SystemExit(str(exc)) from exc
        return _print_write_result(
            summary,
            client,
            document_id=args.document_id,
            expected_title=args.expected_document_title,
            output_tab=args.output_tab,
        )

    if not args.input:
        raise SystemExit("pass --input, --replace, or --check-format")

    document = _load_document(Path(args.input))
    reasons: list[str] = []
    conflicts = absent_speaker_conflicts(document)
    if conflicts:
        names = ", ".join(conflicts)
        reasons.append(
            "marked not in attendance and credited with a speaking part: " + names
        )
    reasons.extend(minutes_shape_errors(document))
    if reasons:
        raise SystemExit("refusing the minutes: " + "; ".join(reasons))
    warnings = draft_check_warnings(document)
    if not args.write:
        print(json.dumps(dry_run_summary(document, warnings), indent=2))
        return 0
    for warning in warnings:
        print("draft check warning: " + warning, file=sys.stderr)

    _require_flags(args, _REPLACE_FLAGS, "write")
    source = Path(args.input)
    if not input_is_private(source):
        raise SystemExit(
            "minutes JSON must live under Sensitive/ or outside the repo before --write"
        )
    try:
        require_full_tab_confirmation(
            document_title=args.expected_document_title,
            output_tab=args.output_tab,
            confirmed_document_title=args.confirmed_document_title,
            confirmed_output_tab=args.confirmed_output_tab,
            input_stream=sys.stdin,
            output_stream=sys.stderr,
        )
    except WriteGuardError as exc:
        raise SystemExit(str(exc)) from exc
    try:
        refuse_notes_output(args.output_tab)
    except WriteGuardError as exc:
        raise SystemExit(str(exc)) from exc
    client = docs_client(Path(args.creds), Path(args.token))
    try:
        summary = perform_write(
            client,
            document,
            document_id=args.document_id,
            expected_title=args.expected_document_title,
            input_tab=args.input_tab,
            output_tab=args.output_tab,
        )
    except WriteGuardError as exc:
        raise SystemExit(str(exc)) from exc
    return _print_write_result(
        summary,
        client,
        document_id=args.document_id,
        expected_title=args.expected_document_title,
        output_tab=args.output_tab,
    )


if __name__ == "__main__":
    sys.exit(main())
