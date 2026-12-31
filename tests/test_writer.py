import tempfile
import unittest
from pathlib import Path

from src.writer import (
    Digest, DraftError, Story, build_prompt, generate_draft, local_only, newest_digest,
    read_digest, validate_draft, x_weighted_length,
)

URL = "https://example.com/news/model"
OTHER = "https://example.com/news/other"


def story(status="confirmed"):
    return Story(
        id="a", headline="Model launched", summary="The company reported a 20% latency improvement.",
        why_it_matters="Cheaper inference is a possible consequence.", category="global_tech",
        status=status, score=90, published_at="2026-12-31T08:00:00+05:30",
        sources=[{"name": "Example official source", "url": URL, "kind": "primary"}],
    )


def digest(edition):
    return Digest(
        schema_version=1, edition=edition, generated_at=f"{edition}T09:00:00+05:30",
        status="complete", stories=[story()],
    )


def output(copy="A faster model may change deployment choices. " + URL):
    return {"text": copy, "visual_idea": "", "source_urls": [URL]}


class WriterTests(unittest.TestCase):
    def test_manual_selection_and_fake_runner(self):
        calls = []
        def fake(prompt, platform):
            calls.append((prompt, platform))
            return output()
        result = generate_draft([story()], "X", "Reach", "focus on India", runner=fake)
        self.assertEqual(result.source_urls, [URL])
        self.assertEqual(len(calls), 1)
        self.assertIn("focus on India", calls[0][0])
        self.assertIn("not additional factual evidence", calls[0][0])
        self.assertIn(URL, calls[0][0])

    def test_empty_selection_no_call(self):
        with self.assertRaises(DraftError):
            generate_draft([], "X", "Reach", runner=lambda *_: self.fail("called"))
        with self.assertRaises(DraftError):
            build_prompt([story(), story()], "X", "Trust")

    def test_reject_invented_or_missing_citations(self):
        for value in [
            output("No source."),
            output("Wrong source: " + OTHER),
            {"text": URL, "visual_idea": OTHER, "source_urls": [URL]},
            {"text": URL, "source_urls": [OTHER]},
        ]:
            with self.assertRaises(DraftError):
                validate_draft(value, [story()], "X")

    def test_developing_label(self):
        with self.assertRaises(DraftError):
            validate_draft(output("Is this true? " + URL), [story("developing")], "X")
        self.assertIn("Unconfirmed", validate_draft(output("Unconfirmed report: " + URL), [story("developing")], "X").text)

    def test_quantitative_guard(self):
        with self.assertRaises(DraftError):
            validate_draft(output("Latency improved 30%. " + URL), [story()], "X")
        validate_draft(output("The company reported a 20% latency improvement. " + URL), [story()], "X")

    def test_x_length(self):
        self.assertEqual(x_weighted_length("test " + URL), 28)
        with self.assertRaises(DraftError):
            validate_draft(output("a" * 260 + " " + URL), [story()], "X")

    def test_linkedin_and_medium_bounds(self):
        with self.assertRaises(DraftError):
            validate_draft(output("a" * 3001 + " " + URL), [story()], "LinkedIn")
        with self.assertRaises(DraftError):
            validate_draft(output(), [story()], "Medium")
        long_copy = ("This is an analysis of the reported model launch. " * 35) + URL
        validate_draft(output(long_copy), [story()], "Medium")

    def test_snapshot_and_latest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "digest.json"
            self.assertIsNone(read_digest(path))
            path.write_text(digest("2026-12-31").model_dump_json(), encoding="utf-8")
            self.assertEqual(read_digest(path).edition, "2026-12-31")
            self.assertEqual(newest_digest(read_digest(path), digest("2026-12-30")).edition, "2026-12-31")

    def test_local_only(self):
        self.assertTrue(local_only("127.0.0.1", "http://localhost:8501", "localhost:8501"))
        self.assertFalse(local_only(None))
        self.assertFalse(local_only("0.0.0.0"))
        self.assertFalse(local_only("127.0.0.1", "https://anything.streamlit.app"))
        self.assertFalse(local_only("127.0.0.1", host="remote.example:8501"))

    def test_bad_json_and_unknown_platform_fail(self):
        with self.assertRaises(DraftError):
            validate_draft("not JSON", [story()], "X")
        with self.assertRaises(DraftError):
            build_prompt([story()], "Instagram", "Reach")


class EditorInteractionTests(unittest.TestCase):
    def test_local_ui_select_then_generate_once(self):
        from unittest.mock import patch
        from streamlit import config
        from streamlit.testing.v1 import AppTest
        from src.writer import Draft
        prior = config.get_option("server.address")
        config.set_option("server.address", "127.0.0.1")
        try:
            at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "editor.py"), default_timeout=30)
            at.session_state["editor_digest"] = digest("2026-12-31").model_dump()
            with patch("src.writer.generate_draft", return_value=Draft.model_validate(output())) as fake:
                at.run()
                self.assertFalse(at.exception)
                self.assertEqual(fake.call_count, 0)
                self.assertTrue(at.button[1].disabled)
                at.multiselect(key="story_ids_X").select("a").run()
                self.assertFalse(at.exception)
                self.assertFalse(at.button[1].disabled)
                self.assertEqual(fake.call_count, 0)
                at.button[1].click().run()
                self.assertFalse(at.exception)
                self.assertEqual(fake.call_count, 1)
                self.assertEqual(at.text_area(key="editor_copy").value, output()["text"])
                at.run()
                self.assertEqual(fake.call_count, 1)
        finally:
            config.set_option("server.address", prior)


if __name__ == "__main__":
    unittest.main()
