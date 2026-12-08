"""Exercise the real installed renderers, mounts and tag rules with a fake model."""

from argparse import Namespace
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import run_pipeline as pipeline


class PipelineTests(unittest.TestCase):
    def setUp(self):
        try:
            self.ground = pipeline.load("obsidian-executive-summary", "generate_summary.py")
            self.forced = pipeline.load("forced-summary", "generate_summary.py")
            self.tagger = pipeline.load("obsidian-fiscal-date-tags", "tag_notes.py")
        except pipeline.PipelineError as exc:
            self.skipTest(str(exc))
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.queue = self.base / "To Be Tagged FY27 Q3"
        self.queue.mkdir()
        self.review = self.queue / pipeline.REVIEW
        self.review.mkdir()
        self.prior = self.review / "FY27Q3 2026-12-01 - prior.md"
        self.prior.write_bytes(b"Existing review note outside this run")
        self.forced.VAULT_ROOT = self.base
        self.forced.ALLOWED_ROOTS = ()
        self.forced.PERMANENT_EXCEPTION_ROOTS = ()
        self.events = []
        self.ground.load_api_key = self.forced.load_api_key = lambda: "synthetic-test-credential"
        self.ground.request_summary = self.generate_grounded
        self.forced.request_summary = self.generate_forced
        self.tag_write = self.tagger.atomic_update
        self.tagger.atomic_update = self.record_tag
        self.deps = (self.ground, self.forced, self.tagger)

    def generate_grounded(self, transcript, _key):
        self.events.append(("preview", transcript))
        if "Generation fails" in transcript:
            raise self.ground.SummaryError("mock schema rejection")
        return self.ground.GeneratedContent("Grounded preview: " + transcript, (), ())

    def generate_forced(self, transcript, _key):
        self.events.append(("fallback", transcript))
        if "Fallback fails" in transcript:
            raise self.forced.SummaryError("mock fallback rejection")
        return self.forced.GeneratedContent("Forced response: " + transcript, (), ())

    def record_tag(self, path, original, info, updated):
        self.events.append(("tag", path.name))
        self.tag_write(path, original, info, updated)

    def note(self, name, text):
        path = self.queue / name
        path.write_text(text, encoding="utf-8")
        return path

    def preview(self, allow=True):
        with patch.object(pipeline.tempfile, "tempdir", str(self.base)):
            with contextlib.redirect_stdout(io.StringIO()):
                result = pipeline.preview(Namespace(
                    target=str(self.queue), filename_prefix="FY27Q3 ", allow_selected_holding_folder=allow,
                ), *self.deps)
        self.assertEqual(result, 0)
        run = next(self.base.glob("obsidian-summary-and-tag-*"))
        plan = pipeline.read_plan(run)
        return run, {Path(n["source"]).name: n for n in plan["notes"]}

    def finish(self, run, approve=(), reject=()):
        with contextlib.redirect_stdout(io.StringIO()):
            return pipeline.finish(Namespace(run=str(run), approve=approve, reject=reject), *self.deps)

    def results(self, run):
        return [json.loads(line) for line in (run / "results.jsonl").read_text().splitlines()]

    def test_phases_replay_and_preserve_unrelated_review_note(self):
        accepted = self.note("2026-12-01 - A.md", "Accepted: Café.")
        rejected = self.note("2026-12-02 - B.md", "Rejected preview.")
        failed = self.note("2026-12-03 - C.md", "Generation fails.")
        undated = self.note("No date.md", "A legitimate undated transcript.")
        rejected_twice = self.note("2026-12-04 - D.md", "Generation fails. Fallback fails.")
        collision = self.note("2026-12-05 - E.md", "Existing review target.")
        (self.review / ("FY27Q3 " + collision.name)).write_bytes(b"Do not overwrite")
        nested = self.queue / "Nested"
        nested.mkdir()
        (nested / "2026-12-01 - excluded.md").write_text("Out-of-scope subfolder")
        run, plan = self.preview()
        self.assertEqual(len(plan), 6)
        self.assertEqual({e[0] for e in self.events}, {"preview"})
        self.assertEqual(len(self.events), 5)
        self.assertEqual(accepted.read_text(), "Accepted: Café.")
        self.assertEqual(plan[failed.name]["status"], "generation-error")
        self.assertEqual(plan[collision.name]["status"], "blocked")
        self.assertEqual(self.finish(run, [plan[accepted.name]["id"], plan[undated.name]["id"]],
                                     [plan[rejected.name]["id"]]), 1)
        events = self.results(run)
        self.assertEqual([e["status"] for e in events],
                         ["blocked", "grounded", "grounded", "forced", "forced", "summary-error",
                          "tagged", "tag-error", "tagged", "tagged"])
        phases = [event for event, _ in self.events]
        self.assertEqual(phases, ["preview"] * 5 + ["fallback"] * 3 + ["tag"] * 3)
        out = self.review / ("FY27Q3 " + accepted.name)
        text = out.read_text()
        self.assertIn(plan[accepted.name]["summary"], text)
        self.assertIn(plan[accepted.name]["technology"], text)
        self.assertTrue(text.startswith("---\ntags:\n  - FY27\n  - Q3\n  - 12-01-26\n---\n"))
        self.assertTrue(self.ground.transcription_payload_is_preserved(text, "Accepted: Café.", "\n"))
        self.assertIn("Forced response: Rejected preview.",
                      (self.review / ("FY27Q3 " + rejected.name)).read_text())
        self.assertEqual(self.prior.read_bytes(), b"Existing review note outside this run")
        self.assertEqual(rejected_twice.read_bytes(), b"Generation fails. Fallback fails.")
        self.assertEqual(collision.read_bytes(), b"Existing review target.")
        self.assertEqual((self.review / ("FY27Q3 " + collision.name)).read_bytes(), b"Do not overwrite")
        self.assertTrue((self.review / ("FY27Q3 " + undated.name)).is_file())
        self.assertFalse(accepted.exists())

    def test_incomplete_review_then_concurrent_edit(self):
        source = self.note("2026-12-06 - Changed.md", "Original transcript.")
        run, plan = self.preview()
        with self.assertRaisesRegex(pipeline.PipelineError, "Classify every preview"):
            self.finish(run)
        self.assertFalse((run / "results.jsonl").exists())
        source.write_text("Changed transcript.", encoding="utf-8")
        self.assertEqual(self.finish(run, [plan[source.name]["id"]]), 1)
        self.assertEqual(source.read_text(), "Changed transcript.")
        self.assertEqual(self.results(run)[0]["status"], "summary-error")
        self.assertEqual(len(self.events), 1)
        self.assertFalse((self.review / ("FY27Q3 " + source.name)).exists())
        with self.assertRaises(FileExistsError):
            self.finish(run, [plan[source.name]["id"]])

    def test_forced_scope_is_not_extended_without_opt_in(self):
        source = self.note("2026-12-06 - Scope.md", "Generation fails.")
        run, _ = self.preview(allow=False)
        self.assertEqual(self.finish(run), 1)
        self.assertTrue(source.is_file())
        self.assertEqual([e[0] for e in self.events], ["preview"])
        self.assertIn("outside Sales Team FY26", self.results(run)[0]["error"])
        self.assertEqual(self.forced.PERMANENT_EXCEPTION_ROOTS, ())

    def test_tag_pass_rejects_changed_snapshot(self):
        output = self.review / "FY27Q3 2026-12-01 - changed.md"
        output.write_text("Changed after staging", encoding="utf-8")
        with self.assertRaisesRegex(pipeline.PipelineError, "changed since summary"):
            pipeline.apply_tags(self.tagger, output, pipeline.digest(b"Earlier"))
        self.assertEqual(output.read_text(), "Changed after staging")
        self.assertEqual(self.events, [])


if __name__ == "__main__":
    unittest.main()
