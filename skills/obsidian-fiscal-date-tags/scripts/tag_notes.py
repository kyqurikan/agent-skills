#!/usr/bin/env python3
"""Preview or apply filename-derived Obsidian tags. Python 3.10+, standard library only."""

from __future__ import annotations

import argparse
from datetime import date
import os
from pathlib import Path
import re
import stat
import tempfile


FILENAME = re.compile(r"^(FY[0-9]{2})(Q[1-4])[ \t]+([0-9]{4}-[0-9]{2}-[0-9]{2})(?=$|[ \t_-])")
DELIMITER = re.compile(r"---[ \t]*(?:\r?\n)?\Z")
KEY = re.compile(r"""^(?:([A-Za-z_][\w .-]*)|"([\w .-]+)"|'([\w .-]+)')[ \t]*:(?=$|[ \t])(.*)$""")
ITEM = re.compile(r"^( *)-[ \t]+(.+?) *$")
TAG = re.compile(r"#?[\w/-]+")
FY_Q = re.compile(r"(FY[0-9]{2})(Q[1-4])?\Z", re.IGNORECASE)
QUARTER = re.compile(r"Q[1-4]\Z", re.IGNORECASE)
EVENT_DATE = re.compile(r"(?:Date_)?([0-9]{1,2})-([0-9]{1,2})-([0-9]{2})\Z", re.IGNORECASE)


class Skip(Exception):
    """A note that cannot be safely tagged."""


def filename_tags(path: Path) -> tuple[str, str, str]:
    match = FILENAME.match(path.stem)
    if match is None:
        raise Skip("filename does not start with FYyyQq YYYY-MM-DD")
    fiscal, quarter, iso = match.groups()
    try:
        day = date.fromisoformat(iso)
    except ValueError as exc:
        raise Skip("filename date is not a valid calendar date") from exc
    return fiscal, quarter, f"{day.month:02d}-{day.day:02d}-{day.year % 100:02d}"


def tag_value(raw: str) -> str:
    if raw[:1] in ("'", '"') and raw[-1:] == raw[:1]:
        value = raw[1:-1]
    else:
        value = raw
    if not TAG.fullmatch(value) or (raw == value and (value.startswith("#") or value == "-")):
        raise Skip("unsupported YAML tag value or comment")
    return value


def ordered_tags(expected: tuple[str, str, str], raw_tags: list[str]) -> list[str]:
    other = []
    fiscal, quarter, event = expected
    for raw in raw_tags:
        tag = tag_value(raw).removeprefix("#")
        combined = FY_Q.fullmatch(tag)
        day = EVENT_DATE.fullmatch(tag)
        if combined:
            year, q = combined.groups()
            if year.upper() != fiscal or (q and q.upper() != quarter):
                raise Skip(f"existing #{tag} conflicts with filename tags #{fiscal} #{quarter}")
        elif QUARTER.fullmatch(tag):
            if tag.upper() != quarter:
                raise Skip(f"existing #{tag} conflicts with filename tag #{quarter}")
        elif day:
            normalized = "-".join(f"{int(part):02d}" for part in day.groups())
            if normalized != event:
                raise Skip(f"existing #{tag} conflicts with filename date #{event}")
        else:
            other.append(raw)
    return [*expected, *other]


def tag_block(properties: list[str]) -> tuple[int, int, list[str]]:
    """Find the tags field in ordinary Obsidian frontmatter without reserializing it."""
    matches = []
    seen_key = False
    for i, line in enumerate(properties):
        row = line.rstrip("\r\n")
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        match = KEY.fullmatch(row)
        if match is not None:
            seen_key = True
            key = next(k for k in match.groups()[:3] if k is not None)
            if key == "tags":
                matches.append((i, match[4].strip()))
            elif key.casefold() in {"tag", "tags"}:
                raise Skip("legacy or case-variant YAML tags property; resolve it before writing")
        elif not seen_key or (not row.startswith(" ") and ITEM.fullmatch(row) is None):
            raise Skip("unsupported top-level YAML structure")
    if not matches:
        return len(properties), len(properties), []
    if len(matches) != 1:
        raise Skip("duplicate top-level YAML tags properties")
    start, suffix = matches[0]
    if suffix:
        if not (suffix.startswith("[") and suffix.endswith("]")):
            raise Skip("YAML tags must be a plain list without comments")
        inside = suffix[1:-1].strip()
        values = [piece.strip() for piece in inside.split(",")] if inside else []
        return start, start + 1, values

    values = []
    end = start + 1
    indent = None
    for j in range(start + 1, len(properties)):
        row = properties[j].rstrip("\r\n")
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        item = ITEM.fullmatch(row)
        if item is None:
            if row.startswith(" "):
                raise Skip("unsupported content inside YAML tags block")
            break
        if j != end:
            raise Skip("comments or blank lines inside YAML tags list; manual review needed")
        if indent is not None and item[1] != indent:
            raise Skip("inconsistent YAML tag indentation")
        indent = item[1]
        values.append(item[2])
        end = j + 1
    return start, end, values


def update_note(original: bytes, expected: tuple[str, str, str]) -> bytes:
    # Use only actual line endings, not Unicode line separators in the body.
    text = original.decode("utf-8")
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    text = text.removeprefix(bom) if bom else text
    lines = re.findall(r"[^\n]*\n|[^\n]+$", text)
    newline = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"

    def render(tags: list[str]) -> str:
        return f"tags:{newline}" + "".join(f"  - {tag}{newline}" for tag in tags)

    if not lines or not DELIMITER.fullmatch(lines[0]):
        return (f"{bom}---{newline}{render(list(expected))}---{newline}{text}").encode("utf-8")
    close = next((i for i, row in enumerate(lines[1:], 1) if DELIMITER.fullmatch(row)), None)
    if close is None:
        raise Skip("unclosed YAML frontmatter")
    properties = lines[1:close]
    start, end, raw = tag_block(properties)
    proposed = ordered_tags(expected, raw)
    if [tag_value(t) for t in raw] == [tag_value(t) for t in proposed]:
        return original
    return (bom + lines[0] + "".join(properties[:start]) + render(proposed)
            + "".join(properties[end:]) + "".join(lines[close:])).encode("utf-8")


def eligible(path: Path) -> None:
    if path.name.startswith(".") or path.suffix.lower() != ".md":
        raise Skip("not a visible Markdown note")
    if path.parent.name != "AI Processed" or path.resolve(strict=True) != path:
        raise Skip("note must be directly inside a real AI Processed folder")


def checked_read(path: Path) -> tuple[bytes, os.stat_result]:
    eligible(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise Skip("not a regular owner-controlled note without hard links")
        return stream.read(), info


def atomic_update(path: Path, original: bytes, info: os.stat_result, updated: bytes) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".fiscal-tags-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(stream.fileno(), stat.S_IMODE(info.st_mode))
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        current, current_info = checked_read(path)
        if (current != original or not os.path.samestat(current_info, info)
                or current_info.st_mode != info.st_mode):
            raise Skip("file changed during the run")
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="AI Processed folder or direct Markdown note")
    parser.add_argument("--write", action="store_true", help="apply tags; default is read-only")
    args = parser.parse_args()
    target = Path(os.path.abspath(args.target.expanduser()))
    try:
        if target.resolve(strict=True) != target or any(p.startswith(".") for p in target.parts):
            raise Skip("use a real, non-hidden path")
        if target.is_dir():
            if target.name != "AI Processed":
                raise Skip("select an AI Processed folder directly")
            notes = sorted(p for p in target.iterdir() if p.suffix.lower() == ".md"
                           and not p.name.startswith(".") and not stat.S_ISDIR(p.lstat().st_mode))
        else:
            eligible(target)
            notes = [target]
    except (Skip, OSError, RuntimeError) as exc:
        parser.error(str(exc))

    planned = changed = unchanged = skipped = 0
    for note in notes:
        try:
            tags = filename_tags(note)
            original, info = checked_read(note)
            updated = update_note(original, tags)
            label = " ".join(f"#{t}" for t in tags)
            if original == updated:
                unchanged += 1
                print(f"UNCHANGED {note.name}: {label}")
            elif args.write:
                atomic_update(note, original, info, updated)
                changed += 1
                print(f"TAGGED {note.name}: {label}")
            else:
                planned += 1
                print(f"PREVIEW {note.name}: {label}")
        except (Skip, OSError, RuntimeError, UnicodeError) as exc:
            skipped += 1
            print(f"SKIPPED {note.name}: {exc}")
    print(f"{len(notes)} selected; {planned} would change; {changed} tagged; "
          f"{unchanged} unchanged; {skipped} skipped.")
    return 1 if skipped else 0


if __name__ == "__main__":
    raise SystemExit(main())
