#!/usr/bin/env python3
"""Orchestrate Obsidian summaries, meeting enrichment, and fiscal tagging."""

from __future__ import annotations

import argparse
import contextlib
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


sys.dont_write_bytecode = True
import meeting_enrichment

SKILLS = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "skills"
REVIEW = "AI Processed"
HOLDING = re.compile(r"To Be Tagged FY[0-9]{2} Q[1-4]\Z")


class PipelineError(Exception):
    pass


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def load(name: str, script: str):
    path = SKILLS / name / "scripts" / script
    if not path.is_file():
        raise PipelineError(f"Required installed skill not found: {name}")
    spec = importlib.util.spec_from_file_location("_pipeline_" + name.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def selection(value: str) -> Path:
    path = Path(os.path.abspath(Path(value).expanduser()))
    if (path.resolve(strict=True) != path or
            any(p.startswith(".") or p.casefold() == REVIEW.casefold() for p in path.parts)):
        raise PipelineError("Select a real, visible input note or queue outside AI Processed.")
    if not path.is_dir() and path.suffix.lower() != ".md":
        raise PipelineError("Select a Markdown note or input folder.")
    return path


def candidates(target: Path) -> list[Path]:
    if not target.is_dir():
        return [target]
    notes = []
    direct = target.name.casefold().startswith("to be tagged fy")
    for root, dirs, files in os.walk(target, followlinks=False):
        dirs[:] = [] if direct else sorted(
            name for name in dirs
            if not name.startswith(".") and name.casefold() != REVIEW.casefold()
            and not name.casefold().startswith("to be tagged fy")
            and not (Path(root) / name).is_symlink()
        )
        notes.extend(Path(root) / name for name in files
                     if not name.startswith(".") and Path(name).suffix.lower() == ".md")
    return sorted(notes)


def exception_root(forced, target: Path) -> Path:
    root = target if target.is_dir() else target.parent
    if root.parent != forced.VAULT_ROOT.resolve(strict=True) or not HOLDING.fullmatch(root.name):
        raise PipelineError("The one-run exception is only for a specifically selected Vault root holding folder or its direct note.")
    return root


def preflight(skill, path: Path, prefix: str):
    path = skill.resolve_note(str(path))
    destination = skill.preflight_processed_destination(path, prefix)
    if destination == path:
        raise PipelineError("An existing AI Processed note is not a pipeline input.")
    raw, body, _ = skill.read_note(path)
    if not skill.is_placeholder_summary(skill.existing_summary_body(body)):
        raise PipelineError("A populated Executive Summary requires separate replacement approval.")
    transcript = skill.extract_transcription(body)
    editable = skill.ensure_transcription_fence(body)
    skill.validate_template_order(editable)
    if not skill.is_placeholder_technology_section(editable):
        skill.validate_technology_section(editable)
    return destination, raw, body, transcript, editable


def make_preview(ground, prefix: str, pair: tuple[int, Path]) -> dict:
    number, path = pair
    note = {"id": number, "source": str(path)}
    try:
        dest, raw, body, transcript, editable = preflight(ground, path, prefix)
    except (PipelineError, ground.SummaryError, OSError, ValueError, RuntimeError) as exc:
        return {**note, "status": "blocked", "error": str(exc)}
    record = {**note, "destination": str(dest), "snapshot": digest(raw),
              "meeting_invitees": "needs-lookup" if meeting_enrichment.needs_lookup(ground, editable) else "preserve"}
    if record["meeting_invitees"] == "needs-lookup" and meeting_enrichment.is_recap(path.stem):
        record["meeting_invitees_scope"] = meeting_enrichment.ORACLE_SCOPE
    try:
        value = ground._coerce_generated_content(ground.request_summary(transcript, ground.load_api_key()))
        newline = ground._newline_for(body)
        summary = ground.render_section(value.executive_summary, ground.meeting_date(path), newline)
        if ground.is_placeholder_technology_section(editable):
            technology = ground.render_technology_section(value, newline)
        else:
            heading, _, end = ground._section_bounds(editable, ground.TECHNOLOGY_SECTION_TITLE)
            technology = editable[heading.start():end].rstrip()
    except (ground.SummaryError, OSError, ValueError) as exc:
        return {**record, "status": "generation-error", "error": str(exc)}
    return {**record, "status": "preview", "generated": value,
            "transcript_hash": digest(transcript.encode("utf-8")),
            "summary": summary, "technology": technology}


def open_private(path: Path, flags: int, mode: str):
    return os.fdopen(os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600), mode, encoding="utf-8")


def preview(args, ground, forced, tagger) -> int:
    target = selection(args.target)
    extra = exception_root(forced, target) if args.allow_selected_holding_folder else None
    # Validate the literal prefix before contacting the endpoint, even for an empty queue.
    try:
        ground._prefixed_filename(Path("note.md"), args.filename_prefix)
    except ground.SummaryError as exc:
        raise PipelineError(str(exc)) from exc
    items = candidates(target)
    run = Path(tempfile.mkdtemp(prefix="master-summary-")).resolve()
    print(f"{len(items)} selected. Private plan: {run / 'plan.json'}", flush=True)
    with ThreadPoolExecutor(max_workers=min(4, len(items) or 1)) as workers:
        notes = list(workers.map(lambda pair: make_preview(ground, args.filename_prefix, pair),
                                 enumerate(items, 1)))
    plan = {"target": str(target), "target_is_dir": target.is_dir(), "prefix": args.filename_prefix,
            "exception": str(extra) if extra else None, "notes": notes}
    with open_private(run / "plan.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL, "w") as file:
        json.dump(plan, file, ensure_ascii=False)
    for note in notes:
        scope = (" — Meeting Invitees: Oracle invitees only"
                 if note.get("meeting_invitees_scope") == meeting_enrichment.ORACLE_SCOPE else "")
        print(f"{note['id']} {note['status']}: {note['source']}"
              + scope
              + (f" — {note['error']}" if "error" in note else ""))
    return 0


def read_private_bytes(run: Path, name: str, limit: int | None = None) -> bytes:
    info = run.lstat()
    if (run.resolve(strict=True) != run or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise PipelineError("Run directory must be a real, owner-only directory.")
    fd = os.open(run / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as file:
        info = os.fstat(file.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise PipelineError(f"{name} must be an owner-only regular file without links.")
        data = file.read() if limit is None else file.read(limit + 1)
        if limit is not None and len(data) > limit:
            raise PipelineError(f"{name} exceeds the allowed size.")
        return data


def read_plan(run: Path) -> dict:
    return json.loads(read_private_bytes(run, "plan.json"))


def validate_staged(skill, path: Path, old_body: str) -> bytes:
    path = skill.resolve_note(str(path))
    raw, body, _ = skill.read_note(path)
    skill.validate_template_order(body)
    skill.validate_technology_section(body)
    if not all(skill._find_unique_heading(body, title) for title in skill.CANONICAL_SECTION_TITLES):
        raise PipelineError("A reference section is missing after the summary move.")
    section = skill._section_bounds(body, "Executive Summary")
    fence = skill._outer_transcription_fence(body[section[1]:section[2]]) if section else None
    if not fence or not fence[1] or not skill.transcription_is_canonically_fenced(body):
        raise PipelineError("Expected canonical fences after the summary move.")
    old_payload, _, _ = skill._transcription_state(old_body)
    if not skill.transcription_payload_is_preserved(body, old_payload, skill._newline_for(old_body)):
        raise PipelineError("Could not verify transcription preservation after the summary move.")
    return raw


def summarize(skill, record: dict, prefix: str, forced: bool) -> tuple[Path, str]:
    path = Path(record["source"])
    destination, original, body, _, _ = preflight(skill, path, prefix)
    if str(destination) != record["destination"] or digest(original) != record["snapshot"]:
        raise PipelineError("Source or destination changed since preview; left untouched.")
    original_request = skill.request_summary
    if not forced:
        summary, oracle, non_oracle = record["generated"]
        reviewed = skill.GeneratedContent(summary, tuple(skill.OracleTechnology(*x) for x in oracle),
                                          tuple(non_oracle))

    def checked_request(transcript, credential):
        if digest(path.read_bytes()) != record["snapshot"]:
            raise skill.SummaryError("Source changed just before generation; left untouched.")
        if forced:
            return original_request(transcript, credential)
        if digest(transcript.encode("utf-8")) != record["transcript_hash"]:
            raise skill.SummaryError("Transcript differs from the grounded preview; left untouched.")
        return reviewed

    messages = io.StringIO()
    skill.request_summary = checked_request
    try:
        with contextlib.redirect_stderr(messages), contextlib.redirect_stdout(messages):
            code = skill.main([str(path), "--write", "--filename-prefix", prefix])
    finally:
        skill.request_summary = original_request
    if code:
        raise PipelineError(messages.getvalue().strip() or f"Summary skill exited with code {code}.")
    if os.path.lexists(path):
        raise PipelineError("The source is still present after the reported move; inspect both paths.")
    return destination, digest(validate_staged(skill, destination, body))


def apply_tags(tagger, path: Path, snapshot: str) -> tuple[str, list[str]]:
    tags = tagger.filename_tags(path)
    original, info = tagger.checked_read(path)
    if digest(original) != snapshot:
        raise PipelineError("Review note changed since summary staging; tags were not written.")
    updated = tagger.update_note(original, tags)
    if updated == original:
        return "already-tagged", list(tags)
    tagger.atomic_update(path, original, info, updated)
    return "tagged", list(tags)


def apply_meeting(ground, tagger, path: Path, snapshot: str, entry: dict) -> str | None:
    raw, info = tagger.checked_read(path)
    if digest(raw) != snapshot:
        raise PipelineError("Review note changed since summary staging; meeting details were not written.")
    body = raw.decode("utf-8")
    updated = meeting_enrichment.enrich_note(ground, body, entry)
    if updated is None:
        return None
    ground.validate_template_order(updated)
    if ground._transcription_state(updated) != ground._transcription_state(body):
        raise PipelineError("Meeting enrichment would change the transcription.")
    new_raw = updated.encode("utf-8")
    if new_raw != raw:
        tagger.atomic_update(path, raw, info, new_raw)
    return digest(new_raw)


def finish(args, ground, forced, tagger) -> int:
    run = Path(os.path.abspath(Path(args.run).expanduser()))
    raw_plan = read_private_bytes(run, "plan.json")
    plan = json.loads(raw_plan)
    target = Path(plan["target"])
    prefix = plan["prefix"]
    notes = plan["notes"]
    previews = {n["id"] for n in notes if n["status"] == "preview"}
    approved, rejected = set(args.approve), set(args.reject)
    if (len(approved) != len(args.approve) or len(rejected) != len(args.reject)
            or approved & rejected or approved | rejected != previews):
        raise PipelineError("Classify every preview ID exactly once with --approve or --reject.")
    if plan["exception"]:
        ext = exception_root(forced, target)
        if str(ext) != plan["exception"]:
            raise PipelineError("Selected holding-folder exception no longer matches the plan.")
        forced.PERMANENT_EXCEPTION_ROOTS = (*forced.PERMANENT_EXCEPTION_ROOTS, ext)
    for entry in notes:
        path = Path(entry["source"])
        if plan["target_is_dir"]:
            if not path.is_relative_to(target) or path == target:
                raise PipelineError("Run plan contains a path outside its selection.")
        elif path != target:
            raise PipelineError("Run plan contains a path outside its selection.")
    counters = {"grounded": 0, "forced": 0, "tagged": 0, "already-tagged": 0,
                "blocked": 0, "summary-error": 0, "tag-error": 0}
    meetings = None
    if getattr(args, "meeting_enrichment", False):
        eligible_notes = [n for n in notes if n["status"] != "blocked"
                          and n.get("meeting_invitees") == "needs-lookup"]
        eligible_ids = {n["id"] for n in eligible_notes}
        recap_ids = {n["id"] for n in eligible_notes
                     if meeting_enrichment.is_recap(Path(n["source"]).stem)}
        meetings = meeting_enrichment.parse_manifest(
            read_private_bytes(run, "meeting-enrichment.json", 1024 * 1024),
            digest(raw_plan), eligible_ids, recap_ids=recap_ids,
        )
        counters.update({"meeting-zoom": 0, "meeting-outlook": 0, "meeting-skipped": 0,
                         "meeting-error": 0})
    staged = []
    # Exclusive creation prevents simultaneous or accidental repeat writes for this run.
    with open_private(run / "results.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL, "w") as log:
        def record(status, item, **detail):
            event = {"id": item["id"], "source": item["source"], "status": status, **detail}
            line = json.dumps(event, ensure_ascii=False)
            print(line, flush=True)
            print(line, file=log, flush=True)
            os.fsync(log.fileno())
            counters[status] += 1

        for item in notes:
            if item["status"] == "blocked":
                record("blocked", item, error=item["error"])
        for fallback, skill in ((False, ground), (True, forced)):
            for item in notes:
                eligible = ((item["id"] in rejected or item["status"] == "generation-error")
                            if fallback else item["id"] in approved)
                if not eligible:
                    continue
                mode = "forced" if fallback else "grounded"
                try:
                    path, snapshot = summarize(skill, item, prefix, fallback)
                except (PipelineError, skill.SummaryError, OSError, ValueError, RuntimeError) as exc:
                    record("summary-error", item, stage=mode, error=str(exc))
                    continue
                staged.append((item, path, snapshot))
                record(mode, item, destination=str(path),
                       **({"reason": item.get("error", "grounding rejected")} if fallback else {}))

        if meetings is not None:
            enriched = []
            for item, path, snapshot in staged:
                entry = meetings.get(item["id"])
                if entry is None or entry["source"] == "skip":
                    reason = entry["reason"] if entry else "existing-invitees-preserved"
                    record("meeting-skipped", item, destination=str(path), reason=reason)
                else:
                    try:
                        new_snapshot = apply_meeting(ground, tagger, path, snapshot, entry)
                        if new_snapshot is None:
                            record("meeting-skipped", item, destination=str(path),
                                   reason="existing-invitees-preserved")
                        else:
                            snapshot = new_snapshot
                            record("meeting-" + entry["source"], item, destination=str(path))
                    except (PipelineError, ground.SummaryError, tagger.Skip, OSError, ValueError, RuntimeError) as exc:
                        record("meeting-error", item, destination=str(path), error=str(exc))
                enriched.append((item, path, snapshot))
            staged = enriched

        for item, path, snapshot in staged:
            try:
                status, tags = apply_tags(tagger, path, snapshot)
                record(status, item, destination=str(path), tags=tags)
            except (PipelineError, tagger.Skip, OSError, ValueError, RuntimeError) as exc:
                record("tag-error", item, destination=str(path), error=str(exc))

    print(json.dumps({"selected": len(notes), **counters}))
    if counters["forced"]:
        print("Forced summaries and technology classifications were not fact-checked and require human review.")
    return int(any(counters.get(s) for s in ("blocked", "summary-error", "meeting-error", "tag-error")))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode", required=True)
    p = subs.add_parser("preview", help="generate read-only grounded previews")
    p.add_argument("target")
    p.add_argument("--filename-prefix", required=True, help="exact prefix, or an explicit empty string")
    p.add_argument("--allow-selected-holding-folder", action="store_true",
                   help="apply only a user-authorized, one-run exception for the selected holding folder")
    f = subs.add_parser("finish", help="write summaries, enrich meetings when enabled, then tag")
    f.add_argument("run")
    f.add_argument("--approve", type=int, nargs="+", default=[])
    f.add_argument("--reject", type=int, nargs="+", default=[])
    f.add_argument("--meeting-enrichment", action="store_true",
                   help="use the owner-only meeting-enrichment.json bound to this run")
    f.add_argument("--write", action="store_true", required=True)
    args = parser.parse_args()
    try:
        deps = (load("obsidian-executive-summary", "generate_summary.py"),
                load("forced-summary", "generate_summary.py"),
                load("obsidian-fiscal-date-tags", "tag_notes.py"))
        return (preview if args.mode == "preview" else finish)(args, *deps)
    except (PipelineError, OSError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
