"""Render run-approved attendance data without making connector calls."""

from __future__ import annotations

from datetime import datetime
import json
import re
import unicodedata


HEADING = "Meeting Invitees"
PLACEHOLDER = "Pull Invitees from calendar invite here."
FENCE = chr(96) * 3
LABEL = {
    "zoom": "Confirmed attendees — Zoom",
    "outlook": "Calendar invitees — attendance not verified",
}
ORACLE_SCOPE = "oracle-invitees"
ORACLE_SCOPE_LABEL = "Scope: Attendees invited at @oracle.com"
NO_ORACLE_INVITEES = "no-verified-oracle-invitees"
RECAP_WORD = re.compile(r"(?<![^\W_])recap(?![^\W_])", re.IGNORECASE)
SKIP_REASONS = {
    "user-skipped", "ambiguous", "not-found", "connector-unavailable", "no-safe-names",
}
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})\Z")


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field in meeting enrichment data.")
        result[key] = value
    return result


def safe_text(value: object, limit: int, field: str) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or re.search(r"[<>\x60]|://|\bwww\.|\b(?:pwd|passcode)=|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", value, re.I)
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in value)):
        raise ValueError(f"Unsafe or empty {field} in meeting enrichment data.")
    return value.strip()


def is_recap(title: str) -> bool:
    return RECAP_WORD.search(title) is not None


def parse_manifest(
    raw: bytes, plan_sha256: str, eligible: set[int], *,
    recap_ids: set[int] | frozenset[int] = frozenset(),
) -> dict[int, dict]:
    try:
        doc = json.loads(raw, object_pairs_hook=unique_keys)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Meeting enrichment is not valid UTF-8 JSON.") from exc
    if (not isinstance(doc, dict) or set(doc) != {"plan_sha256", "meetings"}
            or doc["plan_sha256"] != plan_sha256 or not isinstance(doc["meetings"], list)):
        raise ValueError("Meeting enrichment must be bound to the exact preview plan.")
    resolved = {}
    for item in doc["meetings"]:
        if not isinstance(item, dict) or type(item.get("id")) is not int:
            raise ValueError("Each meeting enrichment entry needs a valid preview ID.")
        number = item["id"]
        if number not in eligible or number in resolved:
            raise ValueError("Meeting enrichment refers to a duplicate or ineligible preview ID.")
        recap = number in recap_ids
        source = item.get("source")
        if source == "skip":
            skip_reasons = SKIP_REASONS | {NO_ORACLE_INVITEES} if recap else SKIP_REASONS
            if (set(item) != {"id", "source", "reason"} or not isinstance(item["reason"], str)
                    or item["reason"] not in skip_reasons):
                raise ValueError("Skipped meeting enrichment needs a recognized skip reason.")
            resolved[number] = item
            continue
        fields = {"id", "source", "title", "starts_at", "names"}
        if recap:
            fields.add("oracle_invitees")
            if "oracle_invitees" not in item:
                raise ValueError("Recap meeting enrichment requires a verified Oracle invitee allowlist.")
        if source not in ("zoom", "outlook") or set(item) != fields:
            raise ValueError("Meeting enrichment entry contains unsupported fields or source.")
        title = safe_text(item["title"], 300, "meeting title")
        when = item["starts_at"]
        if not isinstance(when, str) or not TIMESTAMP.fullmatch(when):
            raise ValueError("Meeting date and time need an explicit offset or Z.")
        try:
            datetime.fromisoformat(when[:-1] + "+00:00" if when.endswith("Z") else when)
        except ValueError as exc:
            raise ValueError("Meeting date and time are invalid.") from exc
        if not isinstance(item["names"], list) or not 1 <= len(item["names"]) <= 500:
            raise ValueError("Meeting enrichment needs a nonempty list of display names.")
        names = {}
        for value in item["names"]:
            name = safe_text(value, 180, "display name")
            names.setdefault(name.casefold(), name)
        entry = {"id": number, "source": source, "title": title,
                 "starts_at": when, "names": list(names.values())}
        if recap:
            allowlist = item["oracle_invitees"]
            if not isinstance(allowlist, list) or len(allowlist) > 500:
                raise ValueError("Oracle invitee allowlist must be a list of verified display names.")
            allowed = {safe_text(name, 180, "Oracle invitee display name").casefold()
                       for name in allowlist}
            entry["names"] = [name for key, name in names.items() if key in allowed]
            if not entry["names"]:
                resolved[number] = {"id": number, "source": "skip", "reason": NO_ORACLE_INVITEES}
                continue
            entry["scope"] = ORACLE_SCOPE
        resolved[number] = entry
    if resolved.keys() != eligible:
        raise ValueError("Resolve or explicitly skip every preview ID that needs a meeting lookup.")
    return resolved


def slot(ground, note: str) -> tuple[int, int, bool] | None:
    """Find only a blank invitees body or the exact template placeholder."""
    bounds = ground._section_bounds(note, HEADING)
    if bounds is None:
        return None
    _, start, end = bounds
    section = note[start:end]
    if not section.strip():
        return start, end, False
    lines = section.splitlines(keepends=True)
    nonblank = [i for i, line in enumerate(lines) if line.strip()]
    if len(nonblank) < 2:
        return None
    first, last = nonblank[0], nonblank[-1]
    if lines[first].rstrip("\r\n") != FENCE or lines[last].rstrip("\r\n") != FENCE:
        return None
    if "".join(lines[first + 1:last]).strip() not in ("", PLACEHOLDER):
        return None
    left = start + sum(map(len, lines[:first + 1]))
    right = start + sum(map(len, lines[:last]))
    return left, right, True


def needs_lookup(ground, note: str) -> bool:
    return ground._section_bounds(note, HEADING) is None or slot(ground, note) is not None


def enrich_note(ground, note: str, entry: dict) -> str | None:
    span = slot(ground, note)
    if span is None:
        return None
    start, end, fenced = span
    nl = ground._newline_for(note)
    scope = (ORACLE_SCOPE_LABEL,) if entry.get("scope") == ORACLE_SCOPE else ()
    rendered = nl.join((
        LABEL[entry["source"]],
        f"Meeting: {entry['title']}",
        f"Starts: {entry['starts_at']}",
        *scope,
        "",
        *(f"- {name}" for name in entry["names"]),
    )) + nl
    if not fenced:
        rendered = FENCE + nl + rendered + FENCE + nl + nl
    return note[:start] + rendered + note[end:]
