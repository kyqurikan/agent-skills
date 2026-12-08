---
name: obsidian-fiscal-date-tags
description: Preview or apply an Obsidian note's first three tags from a filename starting with FYyyQq YYYY-MM-DD. Use for notes directly inside an explicitly selected AI Processed folder, especially fiscal year, fiscal quarter, and date tagging after transcript processing. Do not use for Sales Team tag maintenance or for generating other tags.
---

# Obsidian Fiscal and Date Tags

Use the filename alone. `FY27Q3 2026-12-01 - Meeting.md` yields `#FY27 #Q3 #12-01-26`, in that order. Validate the calendar date and use the fiscal marker as written; do not infer a fiscal calendar. The date is intentionally bare and zero-padded here, not `Date_M-D-YY`. Do not change other workflows to match.

1. Use the explicitly selected `AI Processed` folder or a note directly in it. If the target is unclear, ask which folder. Do not recurse, inspect other notes, or use transcript content.
2. Run `python3 scripts/tag_notes.py "/absolute/path/to/AI Processed"` from the skill directory (or use the script's absolute path). For a single note, give its full path instead. The default previews proposed tags, existing matches, and skips without writing.
3. Add `--write` only when the user asks to apply the tags to that selection; otherwise report the preview. Tag-triggered Obsidian plugins such as Auto Note Mover may react to property changes. Do not configure those plugins, move files, or schedule runs.
4. Store the three tags first in the note's YAML `tags` list, without literal `#` characters. Preserve the relative order and spelling of other tags and the bytes of the note body and unrelated properties. Equivalent fiscal/date aliases in YAML are consolidated; conflicting YAML values, unsupported tag syntax, and filenames missing a valid date are reported and left untouched. Inline tags outside YAML are not edited.
5. Report counts and name any skips or failures. Successful application is idempotent; no model, external service, or credential is used.
