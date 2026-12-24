"""Writer guards. Standard library only; no Google client imports."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from msjc_board_secretary.builder import document_to_paragraphs  # noqa: E402
from msjc_board_secretary.schema import WriteGuardError, load_minutes_document  # noqa: E402
from msjc_board_secretary import write_tab  # noqa: E402

SAMPLE = Path(__file__).resolve().parents[1] / "sample_minutes.json"
DOCUMENT_TITLE = "April 2026 Board Meeting Minutes 20260412"


def write_argv(path: Path, *extra: str) -> list[str]:
    return [
        "--input",
        str(path),
        "--write",
        "--document-id",
        "doc",
        "--expected-document-title",
        DOCUMENT_TITLE,
        "--input-tab",
        "Notes",
        "--output-tab",
        "Test",
        *extra,
    ]


def write_minutes(client, document, **overrides):
    values = {
        "document_id": "doc",
        "expected_title": DOCUMENT_TITLE,
        "input_tab": "Notes",
        "output_tab": "Test",
    }
    values.update(overrides)
    return write_tab.perform_write(client, document, **values)


def replace_on_tab(client, phrase, **overrides):
    values = {
        "document_id": "doc",
        "expected_title": DOCUMENT_TITLE,
        "output_tab": "Test",
        "find_text": phrase,
        "replacement": "the 2026 balance is year to date",
    }
    values.update(overrides)
    return write_tab.perform_replace(client, **values)


@contextmanager
def block_credentials(on_call=None):
    called = {"creds": 0}

    def boom(*args, **kwargs):
        called["creds"] += 1
        if on_call is not None:
            return on_call(*args, **kwargs)
        raise AssertionError("credentials constructed")

    original_creds = write_tab.load_credentials
    original_build = write_tab.build_docs_service
    write_tab.load_credentials = boom
    write_tab.build_docs_service = boom
    try:
        yield called
    finally:
        write_tab.load_credentials = original_creds
        write_tab.build_docs_service = original_build


class FakeDocs:
    def __init__(self, doc: dict, *, fail_on_update: int | None = None) -> None:
        self.doc = doc
        self.updates: list[dict] = []
        self.fail_on_update = fail_on_update
        self.reads = 0

    def get_document(self, document_id: str) -> dict:
        self.reads += 1
        return self.doc

    def batch_update(self, document_id: str, body: dict) -> dict:
        self.updates.append(body)
        if self.fail_on_update is not None and len(self.updates) == self.fail_on_update:
            raise RuntimeError("network timeout")
        self.doc = dict(self.doc)
        self.doc["revisionId"] = f"rev-{len(self.updates) + 1}"
        return {}


def _content_for(document) -> list[dict]:
    """Docs-shaped paragraphs so later passes see the same item count as the plan."""
    content = []
    cursor = 1
    for paragraph in document_to_paragraphs(document):
        body = paragraph.text + "\n"
        style = "HEADING_3" if paragraph.kind == "h3" else "NORMAL_TEXT"
        end = cursor + len(body)
        content.append(
            {
                "startIndex": cursor,
                "endIndex": end,
                "paragraph": {
                    "elements": [{"textRun": {"content": body}}],
                    "paragraphStyle": {"namedStyleType": style},
                },
            }
        )
        cursor = end
    return content


def _doc(title: str = DOCUMENT_TITLE, document=None) -> dict:
    notes = {
        "tabProperties": {"title": "Notes", "tabId": "tab-notes"},
        "documentTab": {
            "body": {
                "content": [
                    {
                        "startIndex": 1,
                        "endIndex": 2,
                        "paragraph": {"elements": [{"textRun": {"content": "\n"}}]},
                    }
                ]
            }
        },
    }
    test_content = _content_for(document) if document is not None else notes["documentTab"]["body"]["content"]
    test = {
        "tabProperties": {"title": "Test", "tabId": "tab-test"},
        "documentTab": {"body": {"content": test_content}},
    }
    return {"title": title, "revisionId": "rev-1", "tabs": [notes, test]}


def _phrase_doc(phrase: str, *, copies_on_output: int = 1) -> dict:
    doc = _doc()
    doc["tabs"][0]["documentTab"]["body"]["content"] = [
        {"paragraph": {"elements": [{"textRun": {"content": phrase + "\n"}}]}}
    ]
    output = (phrase + "\n") * copies_on_output or "\n"
    doc["tabs"][1]["documentTab"]["body"]["content"] = [
        {"paragraph": {"elements": [{"textRun": {"content": output}}]}}
    ]
    return doc


class WriteGuardTests(unittest.TestCase):
    def test_dry_run_does_not_construct_credentials(self) -> None:
        with block_credentials():
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = write_tab.main(["--input", str(SAMPLE)])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["mode"], "dry-run")
            self.assertGreater(payload["pass1Requests"], 0)
            self.assertEqual(payload["draftCheckWarnings"], [])

    def test_draft_check_warning_does_not_block_dry_run_or_write(self) -> None:
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        hall = next(
            item
            for item in raw["items"]
            if item.get("kind") == "bullet" and item.get("text", "").startswith("Jordan Hale")
        )
        hall["text"] = "Jordan Hale said the hall rental is TBD."
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "minutes.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                code = write_tab.main(["--input", str(path)])
            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["mode"], "dry-run")
            self.assertTrue(
                any("TBD" in warning for warning in payload["draftCheckWarnings"])
            )

            def reached(*_args, **_kwargs):
                raise SystemExit("credentials reached")

            with block_credentials(reached) as called:
                err = io.StringIO()
                with redirect_stderr(err):
                    with self.assertRaises(SystemExit) as caught:
                        write_tab.main(
                            write_argv(
                                path,
                                "--confirmed-document-title",
                                DOCUMENT_TITLE,
                                "--confirmed-output-tab",
                                "Test",
                            )
                        )
                self.assertEqual(str(caught.exception), "credentials reached")
                self.assertIn("draft check warning:", err.getvalue())
                self.assertIn("TBD", err.getvalue())
                self.assertEqual(called["creds"], 1)

    def test_absent_speaker_refuses_write_before_credentials(self) -> None:
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        raw["items"].append(
            {"kind": "bullet", "level": 1, "text": "Taylor Morgan said the hall is open."}
        )
        with block_credentials() as called:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "minutes.json"
                path.write_text(json.dumps(raw), encoding="utf-8")
                with self.assertRaises(SystemExit) as caught:
                    write_tab.main(write_argv(path))
            self.assertIn("Taylor Morgan", str(caught.exception))
            self.assertEqual(called["creds"], 0)

    def test_shape_refuses_before_credentials(self) -> None:
        raw = json.loads(SAMPLE.read_text(encoding="utf-8"))
        presenter = next(item for item in raw["items"] if item["kind"] == "presenter")
        presenter["text"] = "Presented by Alex Rivera"
        with block_credentials() as called:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "minutes.json"
                path.write_text(json.dumps(raw), encoding="utf-8")
                with self.assertRaises(SystemExit) as caught:
                    write_tab.main(["--input", str(path)])
            self.assertIn("presenter must be", str(caught.exception))
            self.assertEqual(called["creds"], 0)

    def test_repo_json_refuses_write_before_credentials(self) -> None:
        with block_credentials() as called:
            with self.assertRaises(SystemExit):
                write_tab.main(write_argv(SAMPLE))
            self.assertEqual(called["creds"], 0)

    def _run_replace(self, replacement: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "replace.json"
            path.write_text(
                json.dumps({"find": "hall rental", "replaceWith": replacement}),
                encoding="utf-8",
            )
            write_tab.main(
                [
                    "--replace",
                    str(path),
                    "--write",
                    "--document-id",
                    "doc",
                    "--expected-document-title",
                    DOCUMENT_TITLE,
                    "--output-tab",
                    "Test",
                ]
            )

    def test_replace_phrase_refuses_before_credentials(self) -> None:
        with block_credentials() as called:
            for replacement, needle in (
                ("the mover is ___", "placeholder ___"),
                ("XXX seconds", "placeholder XXX"),
                ("xxx seconds", "placeholder XXX"),
                ("### II. Accept Minutes", "markdown"),
                ("II) Budget", "Roman numeral"),
            ):
                with self.assertRaises(SystemExit) as caught:
                    self._run_replace(replacement)
                self.assertIn(needle, str(caught.exception))
                self.assertIn("refusing the replacement", str(caught.exception))
            self.assertEqual(called["creds"], 0)

    def test_clean_replace_reaches_credentials(self) -> None:
        def reached(*_args, **_kwargs):
            raise SystemExit("credentials reached")

        with block_credentials(reached) as called:
            for replacement in (
                "the hall rental is confirmed",
                "D'var Torah",
                "2027 Membership Pricing",
                "Item #4",
                "See II. above",
                "Presented by D. Schwartz",
                "Update from M. Rivera",
            ):
                with self.assertRaises(SystemExit) as caught:
                    self._run_replace(replacement)
                self.assertEqual(str(caught.exception), "credentials reached")
            self.assertEqual(called["creds"], 7)

    def test_replace_one_match_is_limited_to_the_output_tab(self) -> None:
        phrase = "2026 is year to date"
        fake = FakeDocs(_phrase_doc(phrase))
        summary = replace_on_tab(fake, phrase)
        self.assertEqual(summary["matches"], 1)
        self.assertEqual(len(fake.updates), 1)
        request = fake.updates[0]["requests"][0]["replaceAllText"]
        self.assertEqual(request["tabsCriteria"]["tabIds"], ["tab-test"])
        self.assertEqual(request["replaceText"], "the 2026 balance is year to date")
        self.assertEqual(fake.updates[0]["writeControl"]["requiredRevisionId"], "rev-1")

    def test_replace_refuses_unless_the_output_tab_has_one_match(self) -> None:
        phrase = "2026 is year to date"
        for copies in (0, 2):
            fake = FakeDocs(_phrase_doc(phrase, copies_on_output=copies))
            with self.assertRaises(WriteGuardError):
                replace_on_tab(fake, phrase)
            self.assertEqual(fake.updates, [])

    def test_same_tab_and_wrong_title_do_not_mutate(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        same = FakeDocs(_doc(document=document))
        same.doc["tabs"][1]["tabProperties"]["tabId"] = "tab-notes"
        with self.assertRaises(WriteGuardError):
            write_minutes(same, document)
        self.assertEqual(same.updates, [])

        wrong = FakeDocs(_doc("Other title", document))
        with self.assertRaises(WriteGuardError):
            write_minutes(wrong, document)
        self.assertEqual(wrong.updates, [])

    def test_missing_revision_aborts_before_mutation(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document))
        client.doc["revisionId"] = ""
        with self.assertRaises(WriteGuardError):
            write_minutes(client, document)
        self.assertEqual(client.updates, [])

    def test_each_batch_locks_the_prior_revision(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document))
        summary = write_minutes(client, document)
        self.assertGreaterEqual(len(client.updates), 1)
        self.assertEqual(client.updates[0]["writeControl"]["requiredRevisionId"], "rev-1")
        for previous, body in enumerate(client.updates):
            self.assertEqual(body["writeControl"]["requiredRevisionId"], f"rev-{previous + 1}")
        self.assertEqual(summary["tabId"], "tab-test")
        self.assertNotIn("Motion", json.dumps(summary))

    def test_later_pass_failure_prints_recovery(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document), fail_on_update=2)
        err = io.StringIO()
        with redirect_stderr(err):
            with self.assertRaises(RuntimeError):
                write_minutes(client, document)
        self.assertIn("Pass 1 replaced the tab", err.getvalue())
        self.assertEqual(len(client.updates), 2)

    def test_private_temp_file_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "minutes.json"
            path.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertTrue(write_tab.input_is_private(path))
        self.assertFalse(write_tab.input_is_private(SAMPLE))

    def test_output_tab_must_match_exactly(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document))
        with self.assertRaises(WriteGuardError) as caught:
            write_minutes(client, document, output_tab="test")
        self.assertIn("output tab", str(caught.exception))
        self.assertEqual(client.updates, [])

    def test_replace_refuses_an_inexact_output_tab(self) -> None:
        phrase = "2026 is year to date"
        fake = FakeDocs(_phrase_doc(phrase))
        with self.assertRaises(WriteGuardError) as caught:
            replace_on_tab(fake, phrase, output_tab="test")
        self.assertIn("output tab", str(caught.exception))
        self.assertEqual(fake.updates, [])

    def test_unconfirmed_write_refuses_before_credentials(self) -> None:
        original_stdin = sys.stdin
        sys.stdin = io.StringIO("")
        try:
            with block_credentials() as called:
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "minutes.json"
                    path.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
                    with self.assertRaises(SystemExit) as caught:
                        write_tab.main(
                            write_argv(
                                path,
                                "--confirmed-document-title",
                                DOCUMENT_TITLE,
                            )
                        )
                self.assertIn("output tab", str(caught.exception))
                self.assertEqual(called["creds"], 0)
        finally:
            sys.stdin = original_stdin


class InstructionTextTests(unittest.TestCase):
    def test_sign_in_text_and_step_8_agree(self) -> None:
        root = Path(__file__).resolve().parents[3]
        package = Path(__file__).resolve().parents[1]
        skill = (root / ".cursor/skills/msjc-board-secretary/SKILL.md").read_text(encoding="utf-8")
        readme = (package / "README.md").read_text(encoding="utf-8")
        reauth = (package / "reauth.py").read_text(encoding="utf-8")
        step = skill.split("<!-- step-8 -->", 1)[1].split("<!-- step-9 -->", 1)[0]
        self.assertIn("--replace` together with `--write`", step)
        self.assertIn("pass 1 has replaced the tab", step)
        self.assertIn(
            "That check does not cover italic, underline, or motion bold; check those yourself.",
            skill,
        )
        self.assertNotIn("before Google accepts it", skill)
        self.assertNotIn("browser", write_tab.REAUTH_MESSAGE.casefold())
        self.assertIn("sign-in prompt where it is shown", write_tab.REAUTH_MESSAGE)
        for text in (skill, readme, reauth):
            folded = text.casefold()
            self.assertNotIn("browser approval", folded)
            self.assertNotIn("browser prompt", folded)
            self.assertNotIn("browser sign-in", folded)


class TtyStream(io.StringIO):
    def isatty(self) -> bool:
        return True


class ConfirmationTests(unittest.TestCase):
    title = "April 2026 Board Meeting Minutes 20260412"

    def test_document_title_alone_is_not_confirmation(self) -> None:
        self.assertFalse(
            write_tab.full_tab_replace_is_confirmed(
                document_title=self.title,
                output_tab="Minutes",
                confirmed_document_title=self.title,
                confirmed_output_tab="",
            )
        )
        with self.assertRaises(WriteGuardError) as caught:
            write_tab.require_full_tab_confirmation(
                document_title=self.title,
                output_tab="Minutes",
                confirmed_document_title=self.title,
                confirmed_output_tab="",
                input_stream=io.StringIO(""),
                output_stream=io.StringIO(),
            )
        message = str(caught.exception)
        self.assertIn("document title", message)
        self.assertIn("output tab", message)

    def test_named_document_and_tab_skip_the_prompt(self) -> None:
        write_tab.require_full_tab_confirmation(
            document_title=self.title,
            output_tab="Minutes",
            confirmed_document_title=self.title,
            confirmed_output_tab="Minutes",
            input_stream=io.StringIO(""),
            output_stream=io.StringIO(),
        )

    def test_tty_prompt_requires_both_titles(self) -> None:
        prompt = io.StringIO()
        write_tab.require_full_tab_confirmation(
            document_title=self.title,
            output_tab="Minutes",
            confirmed_document_title="",
            confirmed_output_tab="",
            input_stream=TtyStream(f"{self.title}\tMinutes\n"),
            output_stream=prompt,
        )
        self.assertIn(self.title, prompt.getvalue())
        self.assertIn("Minutes", prompt.getvalue())
        with self.assertRaises(WriteGuardError):
            write_tab.require_full_tab_confirmation(
                document_title=self.title,
                output_tab="Minutes",
                confirmed_document_title="",
                confirmed_output_tab="",
                input_stream=TtyStream(f"{self.title}\n"),
                output_stream=io.StringIO(),
            )


class FormatCheckCliTests(unittest.TestCase):
    def _patch_client(self, client):
        original_creds = write_tab.load_credentials
        original_build = write_tab.build_docs_service
        original_client = write_tab.GoogleDocsClient
        write_tab.load_credentials = lambda *_args, **_kwargs: object()
        write_tab.build_docs_service = lambda *_args, **_kwargs: object()
        write_tab.GoogleDocsClient = lambda _service: client
        return original_creds, original_build, original_client

    def _restore_client(self, originals) -> None:
        (
            write_tab.load_credentials,
            write_tab.build_docs_service,
            write_tab.GoogleDocsClient,
        ) = originals

    def test_write_runs_format_check_and_departures_do_not_undo_the_write(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document))
        originals = self._patch_client(client)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "minutes.json"
                path.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
                out = io.StringIO()
                err = io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    code = write_tab.main(
                        write_argv(
                            path,
                            "--confirmed-document-title",
                            DOCUMENT_TITLE,
                            "--confirmed-output-tab",
                            "Test",
                        )
                    )
        finally:
            self._restore_client(originals)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(len(client.updates), 1)
        self.assertIn("format check:", err.getvalue())
        self.assertIn("departure", err.getvalue())

    def test_write_says_format_was_not_verified_when_reread_fails(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))

        class FailAfterWrite(FakeDocs):
            def __init__(self, doc: dict) -> None:
                super().__init__(doc)
                self.fail_reads = False

            def get_document(self, document_id: str) -> dict:
                if self.fail_reads:
                    raise RuntimeError("re-read failed")
                return super().get_document(document_id)

            def batch_update(self, document_id: str, body: dict) -> dict:
                result = super().batch_update(document_id, body)
                return result

        client = FailAfterWrite(_doc(document=document))
        originals = self._patch_client(client)
        original_write = write_tab.perform_write

        def write_then_fail_reread(*args, **kwargs):
            summary = original_write(*args, **kwargs)
            client.fail_reads = True
            return summary

        write_tab.perform_write = write_then_fail_reread
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "minutes.json"
                path.write_text(SAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err):
                    code = write_tab.main(
                        write_argv(
                            path,
                            "--confirmed-document-title",
                            DOCUMENT_TITLE,
                            "--confirmed-output-tab",
                            "Test",
                        )
                    )
        finally:
            write_tab.perform_write = original_write
            self._restore_client(originals)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(len(client.updates), 1)
        self.assertIn("format was not verified", err.getvalue())
        self.assertNotIn("no departures", err.getvalue())

    def test_standalone_check_format_is_read_only(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        client = FakeDocs(_doc(document=document))
        originals = self._patch_client(client)
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                code = write_tab.main(
                    [
                        "--check-format",
                        "--document-id",
                        "doc",
                        "--expected-document-title",
                        DOCUMENT_TITLE,
                        "--output-tab",
                        "Test",
                    ]
                )
        finally:
            self._restore_client(originals)
        self.assertEqual(code, 0)
        self.assertEqual(client.updates, [])
        self.assertIn("format check:", out.getvalue())

    def test_standalone_check_reports_could_not_check(self) -> None:
        document = load_minutes_document(json.loads(SAMPLE.read_text(encoding="utf-8")))
        raw = _doc(document=document)
        raw["tabs"][1]["documentTab"].pop("namedStyles", None)
        client = FakeDocs(raw)
        originals = self._patch_client(client)
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                code = write_tab.main(
                    [
                        "--check-format",
                        "--document-id",
                        "doc",
                        "--expected-document-title",
                        DOCUMENT_TITLE,
                        "--output-tab",
                        "Test",
                    ]
                )
        finally:
            self._restore_client(originals)
        self.assertEqual(code, 0)
        self.assertIn("could not check", out.getvalue())
        self.assertNotIn("every listed rule could be checked", out.getvalue())

    def test_standalone_check_format_exits_nonzero_when_not_verified(self) -> None:
        class FailRead(FakeDocs):
            def get_document(self, document_id: str) -> dict:
                raise RuntimeError("re-read failed")

        client = FailRead(_doc())
        originals = self._patch_client(client)
        try:
            out = io.StringIO()
            with redirect_stdout(out):
                code = write_tab.main(
                    [
                        "--check-format",
                        "--document-id",
                        "doc",
                        "--expected-document-title",
                        DOCUMENT_TITLE,
                        "--output-tab",
                        "Test",
                    ]
                )
        finally:
            self._restore_client(originals)
        self.assertNotEqual(code, 0)
        self.assertIn("format was not verified", out.getvalue())
        self.assertEqual(client.updates, [])


if __name__ == "__main__":
    unittest.main()
