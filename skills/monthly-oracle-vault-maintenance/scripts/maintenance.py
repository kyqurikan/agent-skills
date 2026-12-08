#!/usr/bin/env python3
"""Plan and apply scoped monthly maintenance. All run artifacts stay local."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import stat
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path, PurePosixPath

import tags


FY26 = 'Sales Team FY26'
FY27 = 'Sales Team FY27'
ROOTS = (f'{FY26}/Corporate Citizenship Reps', f'{FY26}/Mapped Reps',
         *(f'{FY27}/{path}' for path in ('Engineering Management', 'Mapped Reps', 'Sales Management',
                                        'Training', 'UnMapped - Not Mapped to Me')))
TABLE = f'{FY27}/Tag and SRs.md'
MOVER = '.obsidian/plugins/auto-note-mover/data.json'
LOG = 'log.md'
STAGES = ('properties', 'sr', 'order')
HELPERS = {'agent.md', 'readme.md', 'index.md', LOG, 'tag and srs.md', 'sortspec.md',
           'fy26 sales team.md', 'fy26 sales team - demo page.md',
           'fy27 sales team.md', 'fy27 sales team - demo page.md'}
WIKI_ROOTS = ('01-sources', 'wiki')
WIKI_WRITES = ('01-sources/', 'wiki/entities/', 'wiki/topics/', 'wiki/synthesis/', 'wiki/timelines/')


def check(condition, problem):
    if not condition:
        raise ValueError(problem)


def now():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    check(path.resolve(strict=True) == path, f'Unexpected symlink or path: {path}')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as source:
        mode = os.fstat(source.fileno()).st_mode
        check(stat.S_ISREG(mode), f'Not a regular file: {path}')
        return source.read(), stat.S_IMODE(mode)


def record(data, mode):
    return {'sha256': digest(data), 'mode': mode}


def fingerprint(path):
    return record(*read(path))


def read_json(path):
    return json.loads(read(path)[0])


def write_private(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    check(path.parent.resolve(strict=True) == path.parent, f'Unexpected artifact directory: {path.parent}')
    with path.open('xb') as destination:
        destination.write(data)


def save(path, value):
    write_private(path, (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8'))


def write_progress(path, value):
    data = (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    with tempfile.NamedTemporaryFile(prefix='.journal-', dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def pruned(name):
    return name.startswith(('.', 'To Be Tagged FY')) or name.casefold() in {'obsidian management', 'dashboard assets'}


def generated(name):
    lower = name.casefold()
    return lower.endswith(('-dashboard.md', ' dashboard.md')) or lower == 'dashboard.md'


def business_path(rel):
    path = PurePosixPath(rel)
    return (not path.is_absolute() and '..' not in path.parts
            and not any(pruned(part) for part in path.parts)
            and path.suffix.lower() == '.md' and path.name.casefold() not in HELPERS
            and not generated(path.name) and any(rel.startswith(root + '/') for root in ROOTS))


def raise_error(error):
    raise error


def walk_markdown(root):
    check(root.is_dir() and root.resolve(strict=True) == root, f'Unavailable scoped root: {root}')
    for base, dirs, files in os.walk(root, topdown=True, onerror=raise_error, followlinks=False):
        parent = Path(base)
        check(parent.resolve(strict=True) == parent, f'Scoped directory changed: {parent}')
        dirs[:] = sorted(name for name in dirs if not pruned(name) and not (parent / name).is_symlink())
        for name in sorted(files):
            path = parent / name
            if not pruned(name) and not generated(name) and path.suffix.lower() == '.md' and stat.S_ISREG(path.lstat().st_mode):
                yield path


def source_paths(vault):
    paths = (path.relative_to(vault).as_posix() for root in ROOTS for path in walk_markdown(vault / root))
    return sorted(rel for rel in paths if business_path(rel))


def inventory(vault, content=None):
    result = {}
    for rel in source_paths(vault):
        data, mode = read(vault / rel)
        if content is not None:
            content[rel] = data
        result[rel] = record(data, mode)
    return result


def manual(vault):
    raw, _ = read(vault / MOVER)
    check(json.loads(raw).get('trigger_auto_manual') == 'Manual', 'Auto Note Mover is not Manual. No metadata writes are allowed.')
    return digest(raw)


def absent(path):
    return path.parent.resolve(strict=True) == path.parent and not path.exists() and not path.is_symlink()


def newline(data):
    endings = set(re.findall(rb'\r\n|\r|\n', data))
    check(len(endings) <= 1 and b'\r' not in endings, 'Mixed or unsupported line endings')
    return next(iter(endings), b'\n')


def log_append(before, text):
    ending = newline(before)
    final = before.endswith(ending)
    return (ending if final else ending * 2) + text.strip('\n').encode().replace(b'\n', ending) + (ending if final else b'')


def replace(path, before, data, mode):
    fd, name = tempfile.mkstemp(prefix='.monthly-maintenance-', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'wb') as staged:
            staged.write(data)
            os.fchmod(staged.fileno(), mode)
            staged.flush()
            os.fsync(staged.fileno())
        if before is None:
            check(absent(path), f'Planned new path appeared: {path}')
            os.link(temporary, path, follow_symlinks=False)
        else:
            check(fingerprint(path) == before, f'Target changed immediately before write: {path}')
            os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def append(path, before, original, staged):
    check(staged.startswith(original), 'Attempted rewrite of the append-only log')
    addition = staged[len(original):]
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW), 'ab', buffering=0) as stream:
        check(fingerprint(path) == before, 'log.md changed immediately before append')
        check(stream.write(addition) == len(addition), 'Short log append')
        os.fsync(stream.fileno())


def apply_targets(vault, run, stage, targets, outputs, guard, verify):
    progress = run / f'{stage}-journal.json'
    check(not progress.exists() and not progress.is_symlink(), f'{stage} already attempted; inspect the journal and use a new run if needed')
    backups = run / 'rollback' / stage
    originals = {}
    state = {'status': 'preflight', 'written': [], 'new': [], 'backup': str(backups)}
    try:
        for rel, row in targets.items():
            before = row['before']
            if before is None:
                check(absent(vault / rel), f'New path already present: {rel}')
                continue
            originals[rel], mode = read(vault / rel)
            check(record(originals[rel], mode) == before, f'Changed before rollback backup: {rel}')
            backup = backups / rel
            write_private(backup, originals[rel])
            check(read(backup)[0] == originals[rel], f'Rollback copy did not verify: {rel}')
        save(progress, state)
        guard(full=True)
        state['status'] = 'writing'
        write_progress(progress, state)
        for rel in sorted(targets, key=lambda rel: (rel == LOG, rel)):
            row = targets[rel]
            before = row['before']
            guard(full=False)
            data = outputs[rel]
            check(digest(data) == row['after']['sha256'], f'Staged file changed: {rel}')
            if before is not None:
                check(read(backups / rel)[0] == originals[rel], f'Backup changed: {rel}')
            if rel == LOG:
                append(vault / rel, before, originals[rel], data)
            else:
                replace(vault / rel, before, data, row['after']['mode'])
            state['written'].append(rel)
            if before is None:
                state['new'].append(rel)
            write_progress(progress, state)
            check(fingerprint(vault / rel) == row['after'], f'Post-write bytes or mode did not verify: {rel}')
        verify()
        state['status'] = 'verified' if targets else 'no_op'
        return state
    except BaseException:
        state['status'] = 'stopped'
        raise
    finally:
        write_progress(progress, state)


def initialize(vault, run, baseline):
    check(run.parent.resolve() == run.parent, 'Symlink in run directory parents')
    initial = inventory(vault)
    previous = None
    if baseline is not None:
        check(not baseline.is_relative_to(vault) and baseline.name == 'inventory.json', 'Expected an external inventory.json')
        check(read_json(baseline.parent / 'journal.json').get('status') == 'complete', 'Baseline run did not complete')
        previous = read_json(baseline)
        check(all(business_path(rel) and isinstance(row, dict) and re.fullmatch(r'[0-9a-f]{64}', row.get('sha256', ''))
                  for rel, row in previous.items()), 'Baseline contains an invalid path or fingerprint')
    run.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    run.mkdir(mode=0o700)
    save(run / 'run.json', {'vault': str(vault), 'started': now(), 'initial': initial})
    delta = {'baseline': str(baseline) if baseline else None,
             'added': sorted(initial.keys() - previous.keys()) if previous is not None else None,
             'removed': sorted(previous.keys() - initial.keys()) if previous is not None else None,
             'changed_before_run': sorted(rel for rel in previous.keys() & initial.keys() if previous[rel] != initial[rel]) if previous is not None else None}
    save(run / 'delta.json', delta)
    return {'approved': len(initial), **delta}


def inputs(vault, run, stage, notes=None):
    index = STAGES.index(stage)
    if index:
        previous = read_json(run / f'{STAGES[index - 1]}-result.json')
        check(previous['status'] in {'verified', 'no_op'}, 'Previous stage did not verify')
        expected = previous['inventory']
    else:
        previous = None
        expected = read_json(run / 'run.json')['initial']
    check(inventory(vault, notes) == expected, 'Approved source inventory changed since the preceding stage')
    check(previous is None or fingerprint(vault / LOG) == previous['log'], 'Log changed since the preceding stage')
    skip = set()
    if index:
        skip = {p for p, row in read_json(run / 'properties-plan.json')['findings'].items() if row['status'] == 'properties_anomaly'}
    if index > 1:
        check(fingerprint(vault / TABLE) == read_json(run / 'sr-plan.json')['table'], 'SR lookup changed after tagging')
    return expected, skip


def calculate(vault, run, stage, sr_script):
    notes = {}
    before, skip = inputs(vault, run, stage, notes)
    mover = manual(vault)
    table = None
    if stage == 'properties':
        findings, ready, issues = tags.properties(notes)
    elif stage == 'sr':
        raw, mode = read(vault / TABLE)
        table = record(raw, mode)
        parser = tags.load_sr_parser(sr_script)
        eligible = {p: data for p, data in notes.items() if p.startswith(FY27 + '/')}
        findings, ready, issues = tags.sr_tags(eligible, skip, raw, parser)
        checked, more, reviewed_issues = tags.sr_tags(eligible | ready, skip, raw, parser)
        statuses = {p: ('up_to_date' if r['status'] == 'ready' else r['status']) for p, r in findings.items()}
        check(not more and reviewed_issues == issues and {p: r['status'] for p, r in checked.items()} == statuses,
              'Staged SR additions would not verify. No writes allowed.')
    else:
        findings, ready, issues = tags.order_tags(notes, skip)
    blocked = sorted(p for p, row in findings.items() if row['status'] == 'order_blocker')
    counts = dict(Counter(row['status'] for row in findings.values()))
    targets = {p: {'before': before[p], 'after': record(data, before[p]['mode'])} for p, data in ready.items()}
    log_fp = fingerprint(vault / LOG)
    return {'stage': stage, 'inventory': before, 'targets': targets, 'mover': mover, 'table': table, 'log': log_fp,
            'counts': counts, 'findings': findings, 'source_issues': issues, 'blockers': blocked}, ready


def assert_controls(vault, plan):
    check(manual(vault) == plan['mover'], 'Auto Note Mover settings changed')
    check(plan['table'] is None or fingerprint(vault / TABLE) == plan['table'], 'SR lookup changed')


def metadata_plan(vault, run, stage, sr_script):
    plan, ready = calculate(vault, run, stage, sr_script)
    check(not (run / f'{stage}-plan.json').exists(), 'Stage plan already exists')
    for rel, data in ready.items():
        write_private(run / 'staged' / stage / rel, data)
    check(inventory(vault) == plan['inventory'], 'Sources changed during staging')
    assert_controls(vault, plan)
    save(run / f'{stage}-plan.json', plan)
    report = {'plan': str(run / f'{stage}-plan.json'), 'counts': plan['counts'], 'blocked': plan['blockers'],
              'source_issues': len(plan['source_issues'])}
    if stage == 'order':
        report |= {'reordered': sum(bool(r.get('reordered')) for r in plan['findings'].values()),
                   'date_conversions': sum(r.get('date_conversions', 0) for r in plan['findings'].values()),
                   'date_mismatches': sum('date_mismatch' in r for r in plan['findings'].values()),
                   'missing_dates': sum(bool(r.get('missing_date')) for r in plan['findings'].values())}
    return report


def metadata_apply(vault, run, stage, sr_script):
    plan = read_json(run / f'{stage}-plan.json')
    fresh, freshly_staged = calculate(vault, run, stage, sr_script)
    check(json.dumps(plan, sort_keys=True) == json.dumps(fresh, sort_keys=True), 'Metadata plan changed; stop before writing')
    check(not plan['blockers'], f'Order blocked on ambiguous dates: {plan["blockers"]}')
    targets = plan['targets'].copy()
    outputs = {p: read(run / 'staged' / stage / p)[0] for p in targets}
    check(outputs == freshly_staged, 'The staged metadata does not match its reviewed transformation')
    expected = plan['inventory'] | {p: row['after'] for p, row in targets.items()}
    log = fingerprint(vault / LOG)
    if targets:
        original, mode = read(vault / LOG)
        label = {'properties': 'Sales Tag Properties', 'sr': 'FY27 SR Tagging', 'order': 'Sales Tag Order'}[stage]
        status = ', '.join(f'{name}: {count}' for name, count in sorted(plan['counts'].items()))
        extra = ''
        if stage == 'order':
            findings = plan['findings'].values()
            extra = (f'- Reordered {sum(bool(row.get("reordered")) for row in findings)} lists and normalized '
                     f'{sum(row.get("date_conversions", 0) for row in findings)} bare dates. Review '
                     f'{sum("date_mismatch" in row for row in findings)} filename/date mismatches and '
                     f'{sum(bool(row.get("missing_date")) for row in findings)} missing dates.\n')
        entry = (f'## {now()} — Monthly Oracle Vault Maintenance · {label}\n\n'
                 f'- Changed {len(targets)} approved notes. Preview: {status}. SR table issues: {len(plan["source_issues"])}.\n' + extra +
                 '- Verified exact transforms, note modes and hashes, and Manual Auto Note Mover.\n'
                 f'- Details and rollback: `{run}`.\n')
        new_log = original + log_append(original, entry)
        outputs[LOG] = new_log
        targets[LOG] = {'before': log, 'after': record(new_log, mode)}
        write_private(run / 'staged' / stage / LOG, new_log)

    def guard(full):
        assert_controls(vault, plan)
        if full:
            check(inventory(vault) == plan['inventory'] and fingerprint(vault / LOG) == plan['log'], 'Prewrite inventory or log changed')

    def verify():
        contents = {}
        check(inventory(vault, contents) == expected, 'Post-write approved source inventory changed unexpectedly')
        assert_controls(vault, plan)
        if stage == 'properties':
            findings, ready, _ = tags.properties({p: contents[p] for p in freshly_staged})
            check(not ready and all(r['status'] == 'compliant' for r in findings.values()), 'Properties writes are not idempotent')
        if stage == 'sr':
            skip = {p for p, row in plan['findings'].items() if row['status'] == 'properties_anomaly'}
            checked, ready, issues = tags.sr_tags({p: contents[p] for p in plan['findings']}, skip, read(vault / TABLE)[0], tags.load_sr_parser(sr_script))
            statuses = {p: ('up_to_date' if r['status'] == 'ready' else r['status']) for p, r in plan['findings'].items()}
            check(not ready and {p: r['status'] for p, r in checked.items()} == statuses and issues == plan['source_issues'], 'SR follow-up differs from the preview')
        if stage == 'order':
            skip = {p for p, row in plan['findings'].items() if row['status'] == 'properties_anomaly'}
            checked, ready, _ = tags.order_tags(contents, skip)
            check(not ready and not any(r['status'] == 'order_blocker' for r in checked.values()), 'Valid ordered notes are not idempotent')
        check(fingerprint(vault / LOG) == targets.get(LOG, {'after': log})['after'], 'Metadata log did not verify')
        assert_controls(vault, plan)

    done = apply_targets(vault, run, stage, targets, outputs, guard, verify)
    counts = plan['counts'].copy()
    if stage == 'sr' and 'ready' in counts:
        counts['up_to_date'] = counts.get('up_to_date', 0) + counts.pop('ready')
    result = done | {'inventory': expected, 'counts': counts, 'log': fingerprint(vault / LOG)}
    save(run / f'{stage}-result.json', result)
    return {k: v for k, v in result.items() if k not in {'inventory', 'log'}}


def wiki_inventory(vault):
    scoped = (path for root in WIKI_ROOTS for path in walk_markdown(vault / root))
    paths = [vault / 'AGENT.md', vault / 'index.md', vault / LOG, *scoped]
    return {path.relative_to(vault).as_posix(): fingerprint(path) for path in sorted(paths)}


def wiki_sources(vault, run):
    prior = read_json(run / 'order-result.json')
    check(prior['status'] in {'verified', 'no_op'} and inventory(vault) == prior['inventory'], 'Source inventory changed after Order')
    return prior['inventory']


def wiki_before(vault, run):
    sources = wiki_sources(vault, run)
    current = wiki_inventory(vault)
    check(current[LOG] == read_json(run / 'order-result.json')['log'], 'Log changed after Order')
    save(run / 'wiki-before.json', {'sources': sources, 'wiki': current})
    return {'approved_sources': len(sources), 'maintained_files': len(current), 'snapshot': str(run / 'wiki-before.json')}


def wiki_target(rel):
    path = PurePosixPath(rel)
    return (rel in {LOG, 'index.md'} or
            (rel.startswith(WIKI_WRITES) and not any(pruned(part) or part == '..' for part in path.parts)
             and path.suffix == '.md' and not generated(path.name)))


def wiki_calculate(vault, run):
    baseline = read_json(run / 'wiki-before.json')
    check(wiki_sources(vault, run) == baseline['sources'], 'Sources changed during wiki staging')
    check(wiki_inventory(vault) == baseline['wiki'], 'Maintained wiki changed during staging')
    staged = run / 'wiki-staged'
    outputs = {}
    if staged.exists() or staged.is_symlink():
        check(staged.resolve(strict=True) == staged and staged.is_dir(), 'Invalid wiki staging directory')
        for base, dirs, filenames in os.walk(staged, followlinks=False, onerror=raise_error):
            parent = Path(base)
            for name in dirs:
                check(not pruned(name) and not (parent / name).is_symlink(), 'Unexpected wiki staging directory')
            for name in filenames:
                path = parent / name
                rel = path.relative_to(staged).as_posix()
                check(wiki_target(rel), f'Unexpected wiki target: {rel}')
                outputs[rel] = read(path)[0]
    check(not outputs or ({LOG, 'index.md'} <= outputs.keys() and len(outputs) > 1), 'Meaningful wiki changes require an index refresh and one log append')
    targets = {}
    for rel, data in outputs.items():
        old = baseline['wiki'].get(rel)
        ending = newline(data)
        if old is None:
            check(rel.startswith(WIKI_WRITES) and absent(vault / rel), f'Expected a new wiki note in an existing folder: {rel}')
            check(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*\.md', Path(rel).name), f'Expected a kebab-case page title: {rel}')
            check(data.startswith(b'---' + ending), f'New page needs frontmatter: {rel}')
        else:
            original, mode = read(vault / rel)
            check(record(original, mode) == old, f'Live wiki target changed: {rel}')
            check(ending == newline(original) and data.endswith(ending) == original.endswith(ending), f'Wiki line endings or final-newline state changed: {rel}')
            check(data != original, f'Remove unchanged bytes from the stage: {rel}')
            if original.startswith(b'---' + ending):
                check(data.startswith(b'---' + ending), f'Frontmatter would be removed: {rel}')
            if rel == LOG or rel.startswith('01-sources/'):
                check(data.startswith(original), f'Existing history would be rewritten: {rel}')
            if rel == LOG:
                added = data[len(original):].decode('utf-8')
                header = re.findall(r'(?m)^## [0-9]{4}-[0-9]{2}-[0-9]{2}T[^\n]+', added)
                check(len(header) == 1 and added.lstrip().startswith(header[0]), 'Append exactly one timestamped Wiki entry')
        targets[rel] = {'before': old, 'after': record(data, old['mode'] if old else 0o644)}
    tags.ruby('wiki', {rel: tags.encoded(data) for rel, data in outputs.items()})
    return {'sources': baseline['sources'], 'wiki': baseline['wiki'], 'targets': targets}, outputs


def wiki_plan(vault, run):
    plan, outputs = wiki_calculate(vault, run)
    save(run / 'wiki-plan.json', plan)
    return {'plan': str(run / 'wiki-plan.json'), 'wiki_targets': sorted(outputs),
            'new': [p for p in sorted(outputs) if plan['targets'][p]['before'] is None]}


def wiki_apply(vault, run):
    plan = read_json(run / 'wiki-plan.json')
    fresh, outputs = wiki_calculate(vault, run)
    check(plan == fresh, 'The reviewed wiki stage changed')
    expected = plan['wiki'] | {rel: row['after'] for rel, row in plan['targets'].items()}

    def guard(full):
        check(inventory(vault) == plan['sources'], 'Raw sources changed during Wiki')
        if full:
            check(wiki_inventory(vault) == plan['wiki'], 'The maintained wiki changed before commit')

    def verify():
        guard(full=False)
        check(wiki_inventory(vault) == expected, 'Wiki verification found a missing or changed page')

    result = apply_targets(vault, run, 'wiki', plan['targets'], outputs, guard, verify)
    save(run / 'inventory.json', plan['sources'])
    stages = {}
    for stage in STAGES:
        item = read_json(run / f'{stage}-result.json')
        stages[stage] = {'status': item['status'], 'notes_changed': sum(path != LOG for path in item['written']), 'counts': item['counts']}
    stages['wiki'] = result
    final = {'status': 'complete', 'started': read_json(run / 'run.json')['started'], 'completed': now(),
             'stages': stages, 'approved_sources': len(plan['sources'])}
    save(run / 'journal.json', final)
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='action', required=True)
    for action in ('init', 'plan', 'apply', 'wiki-before', 'wiki-plan', 'wiki-apply'):
        sub = subs.add_parser(action)
        sub.add_argument('--vault', type=Path, required=True)
        sub.add_argument('--run', type=Path, required=True)
        if action == 'init':
            sub.add_argument('--baseline', type=Path)
        if action in {'plan', 'apply'}:
            sub.add_argument('stage', choices=STAGES)
            sub.add_argument('--sr-script', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        vault = args.vault.expanduser().absolute()
        run = args.run.expanduser().absolute()
        check(vault.resolve(strict=True) == vault and vault.is_dir(), 'The approved vault must be a real directory')
        check(not run.resolve().is_relative_to(vault), 'Run, staged bytes and backups must be outside the vault')
        if args.action == 'init':
            result = initialize(vault, run, args.baseline.expanduser().absolute() if args.baseline else None)
        else:
            check(run.resolve(strict=True) == run and run.is_dir() and not stat.S_IMODE(run.stat().st_mode) & 0o077, 'Expected a private real run directory')
            check(read_json(run / 'run.json')['vault'] == str(vault), 'Run belongs to a different vault')
            with os.fdopen(os.open(run / '.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'wb') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                if args.action in {'plan', 'apply'}:
                    action = metadata_plan if args.action == 'plan' else metadata_apply
                    result = action(vault, run, args.stage, args.sr_script)
                else:
                    action = {'wiki-before': wiki_before, 'wiki-plan': wiki_plan, 'wiki-apply': wiki_apply}[args.action]
                    result = action(vault, run)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'Maintenance stopped: {error}\n')


if __name__ == '__main__':
    main()
