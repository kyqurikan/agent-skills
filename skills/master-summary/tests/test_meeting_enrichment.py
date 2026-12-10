"""Exercise meeting enrichment with synthetic notes and preselected rosters only."""

from argparse import Namespace
import contextlib
import io
import json
import unittest

import test_pipeline


pipeline = test_pipeline.pipeline
PLACEHOLDER = "Pull Invitees from calendar invite here."


class MeetingEnrichmentTests(unittest.TestCase):
    # Reuse the synthetic pipeline fixture without rediscovering its test methods.
    setUp = test_pipeline.PipelineTests.setUp
    generate_grounded = test_pipeline.PipelineTests.generate_grounded
    generate_forced = test_pipeline.PipelineTests.generate_forced
    record_tag = test_pipeline.PipelineTests.record_tag
    note = test_pipeline.PipelineTests.note
    preview = test_pipeline.PipelineTests.preview
    results = test_pipeline.PipelineTests.results

    def manifest(self, run, meetings, *, digest=None, mode=0o600):
        path = run / "meeting-enrichment.json"
        path.write_text(json.dumps({
            "plan_sha256": digest if digest is not None else pipeline.digest((run / "plan.json").read_bytes()),
            "meetings": meetings,
        }), encoding="utf-8")
        path.chmod(mode)
        return path

    def finish(self, run, approve=(), reject=()):
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            status = pipeline.finish(Namespace(
                run=str(run), approve=approve, reject=reject, meeting_enrichment=True,
            ), *self.deps)
        return status, stdout.getvalue()

    @staticmethod
    def record(note_id, source="zoom", **overrides):
        return {
            "id": note_id,
            "source": source,
            "title": "Synthetic onboarding",
            "starts_at": "2026-12-08T13:00:00-05:00",
            "names": ["Riley Example", "Sam Example"],
            **overrides,
        }

    def staged(self, source):
        return self.review / ("FY27Q3 " + source.name)

    def around_attendance(self, text):
        _, start, stop = self.ground._section_bounds(text, "Meeting Invitees")
        return text[:start], text[start:stop], text[stop:]

    def test_zoom_outlook_and_skip_apply_before_tags_preserving_other_sections(self):
        same_transcript = "Synthetic transcript, with café and exact spaces."
        zoom = self.note("2026-12-08 - A Zoom.md", same_transcript)
        skip = self.note("2026-12-08 - B Ambiguous.md", same_transcript)
        forced = self.note("2026-12-08 - C Forced.md", "Generation fails. This is a new note.")
        manually_filled = self.note(
            "2026-12-08 - D Manual.md",
            "## Meeting Invitees\n\n```\nMy manually maintained roster.\n```\n\n"
            "## Transcription\n```\nManual-record transcript.\n```\n",
        )
        run, plan = self.preview()
        self.assertEqual(plan[zoom.name]["meeting_invitees"], "needs-lookup")
        self.assertNotEqual(plan[manually_filled.name]["meeting_invitees"], "needs-lookup")
        self.manifest(run, [
            self.record(plan[zoom.name]["id"], title="[Review] Cloud@Customer"),
            {"id": plan[skip.name]["id"], "source": "skip", "reason": "ambiguous"},
            self.record(plan[forced.name]["id"], "outlook", names=["Jordan Example"]),
        ])
        approved = [plan[n.name]["id"] for n in (zoom, skip, manually_filled)]
        status, stdout = self.finish(run, approved)
        self.assertEqual(status, 0, stdout)
        events = self.results(run)
        stages = [e["status"] for e in events]
        self.assertEqual(stages.count("meeting-zoom"), 1)
        self.assertEqual(stages.count("meeting-outlook"), 1)
        self.assertEqual(
            {e["reason"] for e in events if e["status"] == "meeting-skipped"},
            {"ambiguous", "existing-invitees-preserved"},
        )
        self.assertEqual(stages.count("tagged"), 4)
        self.assertLess(stages.index("forced"), stages.index("meeting-outlook"))
        self.assertLess(stages.index("meeting-zoom"), stages.index("tagged"))
        self.assertLess(stages.index("meeting-outlook"), stages.index("tagged"))
        self.assertNotIn("Riley Example", stdout)
        self.assertNotIn("Jordan Example", (run / "results.jsonl").read_text())

        before, zoom_body, after = self.around_attendance(self.staged(zoom).read_text())
        skip_before, skip_body, skip_after = self.around_attendance(self.staged(skip).read_text())
        self.assertEqual((before, after), (skip_before, skip_after))
        self.assertIn("Confirmed attendees — Zoom", zoom_body)
        self.assertIn("Meeting: [Review] Cloud@Customer", zoom_body)
        self.assertIn("Riley Example", zoom_body)
        self.assertIn("Sam Example", zoom_body)
        self.assertNotIn(PLACEHOLDER, zoom_body)
        self.assertIn(PLACEHOLDER, skip_body)
        forced_text = self.staged(forced).read_text()
        _, forced_body, _ = self.around_attendance(forced_text)
        self.assertIn("Calendar invitees — attendance not verified", forced_body)
        self.assertIn("Jordan Example", forced_body)
        self.assertNotIn("Confirmed attendees", forced_body)
        self.assertIn("Forced response", forced_text)
        _, manual_body, _ = self.around_attendance(self.staged(manually_filled).read_text())
        self.assertIn("My manually maintained roster.", manual_body)
        self.assertNotIn("attendance not verified", manual_body)
        for source in (zoom, skip, forced, manually_filled):
            self.assertFalse(source.exists())
            self.assertTrue(self.staged(source).read_text().startswith(
                "---\ntags:\n  - FY27\n  - Q3\n  - 12-08-26\n---\n"
            ))
        self.assertEqual(self.prior.read_bytes(), b"Existing review note outside this run")

    def test_private_plan_cannot_be_reused_for_wrong_run_or_note(self):
        source = self.note("2026-12-08 - A.md", "Original text.")
        run, plan = self.preview()
        note_id = plan[source.name]["id"]
        valid = self.record(note_id)
        cases = (
            ("different plan", [valid], {"digest": "0" * 64}),
            ("unknown note", [self.record(note_id + 100)], {}),
            ("duplicate note", [valid, valid], {}),
            ("no decision", [], {}),
            ("public file", [valid], {"mode": 0o644}),
            ("fence injection", [self.record(note_id, names=["First\n```\n## Transcription"])], {}),
            ("email-only display name", [self.record(note_id, names=["person@example.com"])], {}),
            ("join link in title", [self.record(note_id, title="https://example.com/j/123")], {}),
            ("no time zone", [self.record(note_id, starts_at="2026-12-08T13:00:00")], {}),
        )
        for label, records, kwargs in cases:
            with self.subTest(label=label):
                self.manifest(run, records, **kwargs)
                with self.assertRaises((pipeline.PipelineError, ValueError, OSError)):
                    self.finish(run, [note_id])
                self.assertEqual(source.read_bytes(), b"Original text.")
                self.assertFalse((run / "results.jsonl").exists())
                self.assertFalse(self.staged(source).exists())
        self.assertEqual([event for event, _ in self.events], ["preview"])

    def test_user_can_skip_no_match_without_blocking_summary(self):
        source = self.note("2026-12-08 - Missing.md", "Transcript remains entirely intact.")
        run, plan = self.preview()
        note_id = plan[source.name]["id"]
        self.manifest(run, [{"id": note_id, "source": "skip", "reason": "user-skipped"}])
        status, stdout = self.finish(run, [note_id])
        self.assertEqual(status, 0, stdout)
        self.assertEqual([event["status"] for event in self.results(run)],
                         ["grounded", "meeting-skipped", "tagged"])
        output = self.staged(source).read_text()
        self.assertIn(PLACEHOLDER, output)
        self.assertTrue(self.ground.transcription_payload_is_preserved(
            output, "Transcript remains entirely intact.", "\n"
        ))

    def test_recap_filters_zoom_and_outlook_but_not_an_ordinary_note(self):
        zoom = self.note("2026-12-08 - Customer (rEcAp).md", "The Zoom recap transcript.")
        outlook = self.note("2026-12-08 - Customer - RECAP.md", "Generation fails. Outlook fallback.")
        ordinary = self.note("2026-12-08 - Recapping the status.md", "A Recap is mentioned here.")
        run, plan = self.preview()
        for recap in (zoom, outlook):
            self.assertEqual(plan[recap.name]["meeting_invitees_scope"], "oracle-invitees")
        self.assertNotIn("meeting_invitees_scope", plan[ordinary.name])
        self.manifest(run, [
            self.record(plan[zoom.name]["id"], oracle_invitees=["Riley Example", "Pat Example"]),
            self.record(plan[outlook.name]["id"], "outlook", oracle_invitees=["Sam Example"]),
            self.record(plan[ordinary.name]["id"], title="Recap on the Outlook calendar"),
        ])

        status, stdout = self.finish(run, [plan[n.name]["id"] for n in (zoom, ordinary)])
        self.assertEqual(status, 0, stdout)
        zoom_text = self.staged(zoom).read_text()
        _, zoom_body, _ = self.around_attendance(zoom_text)
        _, outlook_body, _ = self.around_attendance(self.staged(outlook).read_text())
        _, ordinary_body, _ = self.around_attendance(self.staged(ordinary).read_text())
        self.assertIn("Confirmed attendees — Zoom", zoom_body)
        self.assertIn("Calendar invitees — attendance not verified", outlook_body)
        for body in (zoom_body, outlook_body):
            self.assertIn("Scope: Attendees invited at @oracle.com", body)
        self.assertIn("- Riley Example\n", zoom_body)
        self.assertNotIn("Sam Example", zoom_body)
        self.assertNotIn("Pat Example", zoom_body, "An Outlook invite alone is not Zoom attendance.")
        self.assertIn("- Sam Example\n", outlook_body)
        self.assertNotIn("Riley Example", outlook_body)
        self.assertIn("Meeting: Recap on the Outlook calendar", ordinary_body)
        self.assertIn("- Riley Example\n", ordinary_body)
        self.assertIn("- Sam Example\n", ordinary_body)
        self.assertNotIn("Scope:", ordinary_body)
        self.assertTrue(self.ground.transcription_payload_is_preserved(
            zoom_text, "The Zoom recap transcript.", "\n"
        ))

    def test_recap_with_no_verified_names_or_user_skip_preserves_placeholder(self):
        unmatched = self.note("2026-12-08 - A Recap.md", "A new recap.")
        empty = self.note("2026-12-08 - B Recap.md", "A second new recap.")
        skipped = self.note("2026-12-08 - C Recap.md", "An intentionally skipped lookup.")
        existing = self.review / "FY27Q3 2026-12-05 - Existing Recap.md"
        untouched = b"## Meeting Invitees\n\nExisting review note outside this run.\n"
        existing.write_bytes(untouched)
        run, plan = self.preview()
        self.assertNotIn(existing.name, plan)
        self.manifest(run, [
            self.record(plan[unmatched.name]["id"], oracle_invitees=["Pat Example"]),
            self.record(plan[empty.name]["id"], "outlook", oracle_invitees=[]),
            {"id": plan[skipped.name]["id"], "source": "skip", "reason": "user-skipped"},
        ])

        sources = (unmatched, empty, skipped)
        status, stdout = self.finish(run, [plan[n.name]["id"] for n in sources])
        self.assertEqual(status, 0, stdout)
        events = self.results(run)
        self.assertEqual(
            [e["reason"] for e in events if e["status"] == "meeting-skipped"],
            ["no-verified-oracle-invitees", "no-verified-oracle-invitees", "user-skipped"],
        )
        self.assertEqual(sum(e["status"] == "tagged" for e in events), 3)
        for note in sources:
            text = self.staged(note).read_text()
            _, body, _ = self.around_attendance(text)
            self.assertIn(PLACEHOLDER, body)
            self.assertNotIn("Scope:", body)
            self.assertIn("Grounded preview", text)
        self.assertEqual(existing.read_bytes(), untouched)

    def test_recap_requires_safe_oracle_evidence_before_any_note_is_written(self):
        recap = self.note("2026-12-08 - Recap.md", "Original recap transcript.")
        ordinary = self.note("2026-12-08 - Status.md", "Original status transcript.")
        run, plan = self.preview()
        recap_id = plan[recap.name]["id"]
        ordinary_id = plan[ordinary.name]["id"]
        cases = (
            ("missing recap allowlist", self.record(recap_id), self.record(ordinary_id)),
            ("not a list", self.record(recap_id, oracle_invitees="Riley Example"), self.record(ordinary_id)),
            ("email in allowlist", self.record(recap_id, oracle_invitees=["riley@example.com"]),
             self.record(ordinary_id)),
            ("non-recap carries a recap allowlist", self.record(recap_id, oracle_invitees=["Riley Example"]),
             self.record(ordinary_id, oracle_invitees=["Riley Example"])),
        )
        for description, recap_entry, ordinary_entry in cases:
            with self.subTest(description=description):
                self.manifest(run, [recap_entry, ordinary_entry])
                with self.assertRaises((pipeline.PipelineError, ValueError, OSError)):
                    self.finish(run, [recap_id, ordinary_id])
                self.assertEqual(recap.read_bytes(), b"Original recap transcript.")
                self.assertEqual(ordinary.read_bytes(), b"Original status transcript.")
                self.assertFalse(self.staged(recap).exists())
                self.assertFalse(self.staged(ordinary).exists())
                self.assertFalse((run / "results.jsonl").exists())

    def test_recap_does_not_filter_manually_populated_invitees(self):
        recap = self.note(
            "2026-12-08 - Manual Recap.md",
            "## Meeting Invitees\n\n```\nMy manually maintained roster.\n```\n\n"
            "## Transcription\n```\nManual-record transcript.\n```\n",
        )
        original_invitees = self.around_attendance(recap.read_text())[1]
        run, plan = self.preview()
        self.assertEqual(plan[recap.name]["meeting_invitees"], "preserve")
        self.manifest(run, [])

        status, stdout = self.finish(run, [plan[recap.name]["id"]])
        self.assertEqual(status, 0, stdout)
        output_invitees = self.around_attendance(self.staged(recap).read_text())[1]
        self.assertEqual(output_invitees, original_invitees)
        self.assertEqual(
            [e["reason"] for e in self.results(run) if e["status"] == "meeting-skipped"],
            ["existing-invitees-preserved"],
        )


if __name__ == "__main__":
    unittest.main()
