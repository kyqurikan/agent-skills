"""Deterministic transformations over already scoped note bytes."""

import base64
import importlib.util
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parent
BARE_DATE = re.compile(r'([0-9]{1,2})-([0-9]{1,2})-([0-9]{2})')
DATE_TAG = re.compile(r'Date_' + BARE_DATE.pattern)
LIFECYCLE = ('POC', 'JEP', 'RFP')
STATUS = ('Internal', 'NoShow', 'Training', 'Enablement', 'Troubleshooting',
          'External', 'Canceled', 'Cancelled')


def ruby(mode, inputs):
    done = subprocess.run(['ruby', str(SCRIPTS / 'frontmatter.rb'), mode], input=json.dumps(inputs),
                          text=True, capture_output=True)
    if done.returncode:
        raise ValueError(f'YAML {mode} check failed: {done.stderr.strip()}')
    return json.loads(done.stdout)


def encoded(data):
    return base64.b64encode(data).decode('ascii')


def properties(notes):
    findings, ready = {}, {}
    names = list(notes)
    for start in range(0, len(names), 32):
        batch = {rel: encoded(notes[rel]) for rel in names[start:start + 32]}
        for rel, result in ruby('properties', batch).items():
            if 'bytes' in result:
                ready[rel] = base64.b64decode(result.pop('bytes'), validate=True)
            findings[rel] = result
    return findings, ready, []


def yaml_tags(data):
    lines = data.splitlines(keepends=True)
    if not lines or lines[0].rstrip(b'\r\n') != b'---':
        return None
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip(b'\r\n') == b'---'), None)
    if end is None:
        raise ValueError('Unclosed frontmatter after Properties')
    start = next((i + 1 for i in range(1, end) if lines[i].rstrip(b'\r\n') == b'tags:'), None)
    if start is None:
        return None
    stop = start
    stored = []
    eol = b'\r\n' if lines[start - 1].endswith(b'\r\n') else b'\n'
    while stop < end and lines[stop].startswith(b'  - '):
        if not lines[stop].endswith(eol):
            raise ValueError('Inconsistent tag line ending')
        stored.append(lines[stop][4:-len(eol)].decode('utf-8'))
        stop += 1
    if not stored:
        raise ValueError('Noncanonical list after Properties')
    return stored, b''.join(lines[:start]), b''.join(lines[stop:]), eol


def with_tags(frame, tags):
    _, prefix, suffix, eol = frame
    return prefix + b''.join(b'  - ' + tag.encode('utf-8') + eol for tag in tags) + suffix


def load_sr_parser(path):
    if path is None:
        path = SCRIPTS.parent.parent / 'fy27-sr-tagging/scripts/tag_fy27_srs.py'
    path = Path(path).expanduser().resolve(strict=True)
    spec = importlib.util.spec_from_file_location('_monthly_sr_table_parser', path)
    if spec is None or spec.loader is None:
        raise ValueError('Cannot load the trusted FY27 SR parser')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sr_tags(notes, skip, table, parser):
    text = table.decode('utf-8-sig')
    headings = list(re.finditer(r'(?m)^##[ \t]+SRs[ \t]*\r?$', text))
    if len(headings) != 1:
        raise ValueError('Expected one ## SRs section in the lookup note')
    start = headings[0].end()
    section = re.split(r'(?m)^#{1,2}[ \t]+', text[start:], maxsplit=1)[0]
    records, conflicts, issues = parser.parse_source_table('\n' * text[:start].count('\n') + section)
    companies = {key[0] for key in records.keys() | conflicts}
    findings, candidates = {}, {}

    def record(rel, status, **details):
        findings[rel] = {'status': status, **details}

    for rel, data in notes.items():
        if rel in skip:
            record(rel, 'properties_anomaly')
            continue
        frame = yaml_tags(data)
        if not frame:
            record(rel, 'untagged')
            continue
        tags = ['#' + value for value in frame[0]]
        tag_set = set(tags)
        bad = [key for key in sorted(conflicts) if set(key) <= tag_set]
        if bad:
            record(rel, 'source_conflict', pairs=bad)
            continue
        matches = [row for key, row in records.items() if set(key) <= tag_set]
        if len(matches) > 1:
            record(rel, 'ambiguous', table_lines=sorted(row.line for row in matches))
            continue
        if not matches:
            known = sorted(tag_set & companies)
            cprs = sorted(value for value in tag_set if parser.CPR_RE.fullmatch(value))
            record(rel, 'pair_mismatch', customers=known, cpr_tags=cprs) if known and cprs else record(rel, 'unmatched')
            continue
        row = matches[0]
        wrong = sorted({t for t in tag_set if parser.SR_RE.fullmatch(t) and t != row.sr}
                       | {t for t in tag_set if not parser.SR_RE.fullmatch(t) and parser.looks_like_opp(t) and t != row.opp})
        if wrong:
            record(rel, 'existing_conflict', table_line=row.line, tags=wrong)
            continue
        missing = [tag[1:] for tag in (row.sr, row.opp) if tag not in tag_set]
        if not missing:
            record(rel, 'up_to_date', table_line=row.line)
            continue
        anchor = max(i for i, tag in enumerate(tags) if tag in row.key) + 1
        candidates[rel] = (frame, anchor, missing, row.line)

    strings = {tag for _, _, missing, _ in candidates.values() for tag in missing}
    safe = ruby('bare', sorted(strings)) if strings else {}
    ready = {}
    for rel, (frame, anchor, missing, line) in candidates.items():
        if not all(safe[tag] for tag in missing):
            record(rel, 'metadata_error', detail='An output ID is not a bare YAML string', table_line=line)
            continue
        tag_list = frame[0]
        ready[rel] = with_tags(frame, tag_list[:anchor] + missing + tag_list[anchor:])
        record(rel, 'ready', additions=missing, table_line=line)
    return findings, ready, [vars(issue) for issue in issues]


def order_key(tag):
    low = tag.casefold()
    if re.fullmatch(r'FY[0-9]{2}', tag):
        return (0, low, tag)
    if re.fullmatch(r'Q[0-9]', tag):
        return (1, low, tag)
    if DATE_TAG.fullmatch(tag):
        return (2, low, tag)
    for index, prefixes in enumerate((('CPR_', 'CPR_Manager_', 'RVP_', 'ENG_Manager_'),
                                      ('Customer',), ('Partner_',), ('Specialist_',)), 3):
        if tag.startswith(prefixes):
            return (index, low, tag)
    if match := re.fullmatch(r'SR([0-9]+)', tag, re.I):
        return (7, int(match[1]), low, tag)
    if tag in LIFECYCLE:
        return (8, LIFECYCLE.index(tag), tag)
    if tag in STATUS:
        return (9, STATUS.index(tag), tag)
    return (10, low, tag)


def filename_date(rel):
    name = Path(rel).stem
    iso = re.search(r'(?<![0-9])([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})(?![0-9])', name)
    if iso:
        year, month, day = map(int, iso.groups())
        return [month, day, year % 100]
    legacy = re.search(r'(?<![0-9])' + BARE_DATE.pattern + r'(?![0-9])', name)
    return list(map(int, legacy.groups())) if legacy else None


def order_tags(notes, skip):
    findings, ready = {}, {}
    for rel, data in notes.items():
        if rel in skip:
            findings[rel] = {'status': 'properties_anomaly'}
            continue
        frame = yaml_tags(data)
        if not frame:
            findings[rel] = {'status': 'untagged'}
            continue
        tags = frame[0]
        dates = [tag for tag in tags if tag.startswith('Date_')]
        bare = [tag for tag in tags if BARE_DATE.fullmatch(tag)]
        if len(dates) + len(bare) > 1 or any(not DATE_TAG.fullmatch(tag) for tag in dates):
            findings[rel] = {'status': 'order_blocker', 'detail': 'Ambiguous date tags', 'tags': dates + bare}
            continue
        converted = ['Date_' + tag if BARE_DATE.fullmatch(tag) else tag for tag in tags]
        ordered = sorted(converted, key=order_key)
        assert Counter(converted) == Counter(ordered)
        row = {'status': 'compliant'}
        if not dates and not bare:
            row['missing_date'] = True
        else:
            tag_date = list(map(int, (DATE_TAG if dates else BARE_DATE).fullmatch((dates or bare)[0]).groups()))
            observed = filename_date(rel)
            if observed is not None and tag_date != observed:
                row['date_mismatch'] = {'filename': observed, 'tag': tag_date}
        if ordered != tags:
            ready[rel] = with_tags(frame, ordered)
            row.update(status='ready', reordered=converted != ordered, date_conversions=len(bare))
        findings[rel] = row
    return findings, ready, []
