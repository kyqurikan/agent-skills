"""Synthetic fixture tests. Never opens the live Oracle Vault."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import maintenance as m
import tags


MATCH = m.FY27 + '/Mapped Reps/Example/FY27Q3 2026-12-08 - Example.md'
FY26_NOTE = m.FY26 + '/Mapped Reps/FY26 8-1-25 - Example.md'
COLLISION = m.FY27 + '/Training/FY27Q3 2026-12-08 - Dates.md'
TABLE = b'''# Lookup

## SRs

| Company Name | CPR | SR Number | OppID |
| --- | --- | --- | --- |
| #Customer_Example | #CPR_Example | #SR1000 | #EX1234 |
| #Customer_Empty | #CPR_Example | | |
| #Customer_Bad | #CPR_Example | #SRX | #EX1235 |
'''


class VaultTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.vault = self.root / 'Vault'
        self.run = self.root / 'runs' / 'fixture'
        for rel in (*m.ROOTS, '01-sources', 'wiki/entities', 'wiki/topics', 'wiki/synthesis'):
            (self.vault / rel).mkdir(parents=True)
        self.put('AGENT.md', b'# Fixture manual\n')
        self.put('index.md', b'# Index\n')
        self.put(m.LOG, b'# Existing log\n')
        self.put(m.TABLE, TABLE)
        self.put(m.MOVER, b'{"trigger_auto_manual":"Manual"}')

    def put(self, rel, data, root=None):
        path = (root or self.vault) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def cli(self, action, *args, fail=None):
        script = Path(m.__file__)
        cmd = [sys.executable, '-B', str(script), action, '--vault', str(self.vault), '--run', str(self.run), *args]
        done = subprocess.run(cmd, capture_output=True, text=True)
        if fail:
            self.assertNotEqual(done.returncode, 0, done.stdout)
            self.assertIn(fail, done.stderr)
            return
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def advance(self, *through):
        for stage in through:
            self.cli('plan', stage)
            self.cli('apply', stage)

    def test_full_run_scoping_preservation_and_replay(self):
        initial = b'---\r\nproject: untouched\r\ntags: ["#Customer_Example", CPR_Example]\r\n---\r\n#12-08-26 #FY27 #Q3 #POC #POC\r\nTranscript #literal\r\n```\r\n#not-a-header\r\n```'
        path = self.put(MATCH, initial)
        path.chmod(0o640)
        fy26 = self.put(FY26_NOTE, b'#8-01-25 #FY26 #Q1 #CPR_Example #Customer_Example\nFY26 source')
        e = m.FY27 + '/Training/'
        mismatch = self.put(e + 'different-rep.md', b'---\ntags:\n  - CPR_Other\n  - Customer_Example\n---\nnotes\n')
        malformed = self.put(e + 'ambiguous-metadata.md', b'---\ntags: [FY27]\ntags: [Q1]\n---\nnotes\n')
        untagged = self.put(e + 'untagged.md', b'plain notes')
        expected_scope = {p.relative_to(self.vault).as_posix() for p in (path, fy26, mismatch, malformed, untagged)}
        excluded = [self.put(rel, b'#FY27 #CPR_Example #Customer_Example\nnot a source') for rel in (
            e + 'To Be Tagged FY27 Q3/note.md', e + '.hidden/note.md', e + 'local-dashboard.md', e + 'foo.base', e + 'index.md',
            m.FY27 + '/To Be Tagged FY27/note.md', m.FY27 + '/Engineering Team/note.md',
            m.FY26 + '/SR/note.md', m.FY26 + '/To Manager/note.md', 'Obsidian Management/note.md',
        )]
        (self.vault / e / Path('symlink.md')).symlink_to(excluded[0])
        (self.vault / e / Path('symlink-dir')).symlink_to(excluded[0].parent, target_is_directory=True)
        untouched = {p: p.read_bytes() for p in (mismatch, malformed, untagged, *excluded)}
        initial_log = (self.vault / m.LOG).read_bytes()

        self.assertEqual(self.cli('init')['approved'], 5)
        self.cli('plan', 'sr', fail='properties-result')
        props = self.cli('plan', 'properties')
        self.assertEqual(props['counts'], {'ready': 2, 'compliant': 1, 'properties_anomaly': 1, 'untagged': 1})
        self.assertEqual(path.read_bytes(), initial)
        self.cli('apply', 'properties')
        preview = self.cli('plan', 'sr')
        self.assertEqual(preview['counts']['pair_mismatch'], 1)
        self.assertEqual(preview['source_issues'], 2)
        self.assertEqual(self.cli('apply', 'sr')['counts']['up_to_date'], 1)
        self.assertNotIn(b'SR1000', fy26.read_bytes())
        self.cli('plan', 'order')
        self.cli('apply', 'order')
        self.assertEqual(path.read_bytes(), b'---\r\nproject: untouched\r\ntags:\r\n  - FY27\r\n  - Q3\r\n  - Date_12-08-26\r\n  - CPR_Example\r\n  - Customer_Example\r\n  - SR1000\r\n  - POC\r\n  - POC\r\n  - EX1234\r\n---\r\nTranscript #literal\r\n```\r\n#not-a-header\r\n```')
        self.assertEqual(path.stat().st_mode & 0o777, 0o640)
        self.assertEqual((self.run / 'rollback/properties' / MATCH).read_bytes(), initial)
        source_after = m.inventory(self.vault)
        self.assertEqual(set(source_after), expected_scope)

        self.cli('wiki-before')
        new = 'wiki/entities/example.md'
        stage = self.run / 'wiki-staged'
        log = (self.vault / m.LOG).read_bytes()
        self.put(new, b'---\ntitle: Example\ntype: entity\n---\n# Example\nEvidence: [[' + MATCH.removesuffix('.md').encode() + b']]\n', stage)
        self.put('index.md', b'# Index\n\n- [[wiki/entities/example]]\n', stage)
        self.put(m.LOG, log + b'\n## 2026-12-08T17:00:00-05:00 - Wiki\n\n- Added the Example entity.\n', stage)
        self.assertEqual(self.cli('wiki-plan')['new'], [new])
        final = self.cli('wiki-apply')
        self.assertEqual(final['status'], 'complete')
        self.assertEqual(final['stages']['wiki']['new'], [new])
        self.assertEqual(m.inventory(self.vault), source_after)
        self.assertTrue((self.vault / m.LOG).read_bytes().startswith(initial_log))
        self.assertEqual((self.vault / m.TABLE).read_bytes(), TABLE)
        for p, data in untouched.items():
            self.assertEqual(p.read_bytes(), data)

        saved = (self.vault / m.LOG).stat().st_mtime_ns
        first = self.run
        self.run = self.root / 'runs' / 'replay'
        self.assertEqual(self.cli('init', '--baseline', str(first / 'inventory.json'))['changed_before_run'], [])
        self.advance(*m.STAGES)
        self.cli('wiki-before')
        self.assertEqual(self.cli('wiki-plan')['wiki_targets'], [])
        second = self.cli('wiki-apply')
        self.assertTrue(all(row['status'] == 'no_op' for row in second['stages'].values()))
        self.assertEqual((self.vault / m.LOG).stat().st_mtime_ns, saved)

    def test_two_dates_block_whole_order_stage(self):
        blocked = self.put(COLLISION, b'---\ntags:\n  - FY27\n  - 12-08-26\n  - Date_12-08-26\n---\nsource\n')
        ready = self.put(MATCH, b'---\ntags:\n  - Internal\n  - FY27\n---\nsource\n')
        self.cli('init')
        self.advance('properties', 'sr')
        log = (self.vault / m.LOG).read_bytes()
        before = (blocked.read_bytes(), ready.read_bytes())
        self.assertEqual(self.cli('plan', 'order')['blocked'], [COLLISION])
        self.cli('apply', 'order', fail='Order blocked')
        self.assertEqual((blocked.read_bytes(), ready.read_bytes()), before)
        self.assertEqual((self.vault / m.LOG).read_bytes(), log)

    def test_concurrent_edit_and_manual_guard(self):
        note = self.put(MATCH, b'#FY27 #Q3\nsource\n')
        self.cli('init')
        self.cli('plan', 'properties')
        self.put(m.MOVER, b'{"trigger_auto_manual":"Auto"}')
        self.cli('apply', 'properties', fail='is not Manual')
        self.assertEqual(note.read_bytes(), b'#FY27 #Q3\nsource\n')
        self.put(m.MOVER, b'{"trigger_auto_manual":"Manual"}')
        self.put(MATCH, b'#FY27 #Q3\nchanged\n')
        self.cli('apply', 'properties', fail='inventory changed')
        self.assertEqual(note.read_bytes(), b'#FY27 #Q3\nchanged\n')

    def test_wiki_rejects_outside_scope_and_rewritten_history(self):
        self.put('01-sources/example.md', b'# Immutable map\n')
        self.cli('init')
        self.advance(*m.STAGES)
        self.cli('wiki-before')
        stage = self.run / 'wiki-staged'
        outside = self.put(MATCH, b'must not write', stage)
        self.cli('wiki-plan', fail='Unexpected wiki target')
        outside.unlink()
        self.put('01-sources/example.md', b'# Mutated history\n', stage)
        self.put('index.md', b'# New index\n', stage)
        log = (self.vault / m.LOG).read_bytes()
        self.put(m.LOG, log + b'\n## 2026-12-08T17:00:00-05:00 - Wiki\n', stage)
        self.cli('wiki-plan', fail='history would be rewritten')
        self.assertEqual((self.vault / '01-sources/example.md').read_bytes(), b'# Immutable map\n')

    def test_inline_header_backtick_and_ambiguous_yaml(self):
        plain = b'---\nstatus: active\n---\n#FY27 #Q3\ntext\n'
        quoted = b'---\n"tags": ["#FY27", Q3]\nstatus: active\n---\ntext\n'
        complex_yaml = b'---\n{tags: [FY27], synopsis: intact}\n---\ntext\n'
        duplicate = b'---\ntags: [FY27]\n"tags": [Q3]\n---\n'
        stray = b'Intro\n#FY27 #Q3\nother\n'
        findings, staged, _ = tags.properties(dict(plain=plain, quoted=quoted, complex=complex_yaml, duplicate=duplicate, stray=stray))
        self.assertEqual(set(staged), {'plain', 'quoted'})
        self.assertEqual(staged['plain'], b'---\nstatus: active\ntags:\n  - FY27\n  - Q3\n---\ntext\n')
        self.assertIn(b'\nstatus: active\n---\ntext\n', staged['quoted'])
        self.assertTrue(all(findings[name]['status'] == 'properties_anomaly' for name in ('complex', 'duplicate', 'stray')))


if __name__ == '__main__':
    unittest.main()
