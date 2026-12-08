"""Behavioral tests using synthetic notes only."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "tag_notes.py"
sys.path.insert(0, str(SCRIPT.parent))

from tag_notes import Skip, filename_tags, update_note


TAGS = ("FY27", "Q3", "12-01-26")
NAME = "FY27Q3 2026-12-01 - Example.md"
PROPERTIES = b"---\ntags:\n  - FY27\n  - Q3\n  - 12-01-26\n---\n"


class TagTests(unittest.TestCase):
    def test_exact_example_and_zero_padding(self):
        self.assertEqual(filename_tags(Path(NAME)), TAGS)
        self.assertEqual(filename_tags(Path("FY27Q1 2026-07-04.md")), ("FY27", "Q1", "07-04-26"))

    def test_invalid_prefix_or_date(self):
        for name in ("FY27Q3 Sample Title.md", "x FY27Q3 2026-12-01.md",
                     "FY27Q5 2026-12-01.md", "FY27Q3 2026-02-29.md", "FY27Q3 2026-12-011.md"):
            with self.subTest(name=name), self.assertRaises(Skip):
                filename_tags(Path(name))
        self.assertEqual(filename_tags(Path("FY28Q4 2028-02-29.md"))[2], "02-29-28")

    def test_raw_note_body_preserved_byte_for_byte(self):
        body = "## Transcription\n```\nCafé. #DoNotEdit\u2028Another line.\n```".encode()
        self.assertEqual(update_note(body, TAGS), PROPERTIES + body)

    def test_block_aliases_consolidate_and_keep_unrelated_values(self):
        original = (
            b"---\r\nstatus: review # keep this\r\n"
            b'tags:\r\n  - "Customer_Example"\r\n  - Date_12-1-26\r\n  - fy27q3\r\n'
            b"  - Q3\r\n  - Topic/Word\r\n# keep this too\r\nowner: Review\r\n---\r\n"
            b"Body content\r\n"
        )
        expected = (
            b"---\r\nstatus: review # keep this\r\n"
            b'tags:\r\n  - FY27\r\n  - Q3\r\n  - 12-01-26\r\n  - "Customer_Example"\r\n'
            b"  - Topic/Word\r\n# keep this too\r\nowner: Review\r\n---\r\nBody content\r\n"
        )
        self.assertEqual(update_note(original, TAGS), expected)
        self.assertEqual(update_note(expected, TAGS), expected)

    def test_flow_list_and_bom(self):
        original = b"\xef\xbb\xbf---\ntags: ['TopicA', TopicB]\n---\nBody"
        expected = b"\xef\xbb\xbf---\ntags:\n  - FY27\n  - Q3\n  - 12-01-26\n  - 'TopicA'\n  - TopicB\n---\nBody"
        self.assertEqual(update_note(original, TAGS), expected)

    def test_existing_canonical_flow_list_is_not_reformatted(self):
        original = b"---\ntags: [FY27, Q3, 12-01-26, TopicA]\n---\n"
        self.assertEqual(update_note(original, TAGS), original)

    def test_add_to_existing_frontmatter_without_touching_inline_tags(self):
        original = b"---\nstatus: pending\n---\n#Customer_Example #Internal\n"
        expected = b"---\nstatus: pending\n" + PROPERTIES[4:] + b"#Customer_Example #Internal\n"
        self.assertEqual(update_note(original, TAGS), expected)

    def test_conflicting_tags_are_not_auto_replaced(self):
        for tag in ("FY26", "FY27Q2", "Q4", "Date_12-2-26", "12-01-25"):
            with self.subTest(tag=tag), self.assertRaisesRegex(Skip, "conflicts"):
                update_note(f"---\ntags: [{tag}]\n---\n".encode(), TAGS)

    def test_unsupported_yaml_is_not_rewritten(self):
        for properties in (
            b"---\ntags: [TopicA]",
            b"---\ntags: [A]\n'tags': [B]\n---\n",
            b"---\ntags: TagA\n---\n",
            b"---\nTags: [FY26, Q2]\n---\n",
            b"---\ntags:\n  - TopicA\n  # Keep comment\n  - TopicB\n---\n",
        ):
            with self.subTest(properties=properties), self.assertRaises(Skip):
                update_note(properties, TAGS)

    def cli(self, target, *args):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), str(target), *args],
                              capture_output=True, text=True)

    def test_batch_is_preview_first_and_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "AI Processed"
            folder.mkdir()
            actual = folder / NAME
            actual.write_bytes(b"Unrelated body")
            actual.chmod(0o640)
            invalid = folder / "FY27Q3 Undated.md"
            invalid.write_bytes(b"Untouched")
            deep = folder / "Nested"
            deep.mkdir()
            adjacent = deep / NAME
            adjacent.write_bytes(b"Excluded")
            outside = folder.parent / NAME
            outside.write_bytes(b"Outside selection")
            (folder / "FY27Q3 2026-12-01 - Symlink.md").symlink_to(outside)
            os.link(outside, folder / "FY27Q3 2026-12-01 - Hard link.md")

            preview = self.cli(folder)
            self.assertIn("1 would change; 0 tagged; 0 unchanged; 3 skipped", preview.stdout)
            self.assertEqual(actual.read_bytes(), b"Unrelated body")
            write = self.cli(folder, "--write")
            self.assertIn("0 would change; 1 tagged; 0 unchanged; 3 skipped", write.stdout)
            self.assertEqual(actual.read_bytes(), PROPERTIES + b"Unrelated body")
            self.assertEqual(actual.stat().st_mode & 0o777, 0o640)
            self.assertEqual(invalid.read_bytes(), b"Untouched")
            self.assertEqual(adjacent.read_bytes(), b"Excluded")
            self.assertEqual(outside.read_bytes(), b"Outside selection")
            self.assertIn("1 unchanged", self.cli(actual, "--write").stdout)
            self.assertEqual(self.cli(deep, "--write").returncode, 2)


if __name__ == "__main__":
    unittest.main()
