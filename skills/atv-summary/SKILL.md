---
name: atv-summary
description: Create or update quarterly ATV manager summaries, including Q1/Q2/Q3/Q4 summaries, from dated sales notes and prior To Manager reports. Also explain a named account's documented personal contribution and draft a Participation entry. Use for contribution-focused quarterly reporting, not monthly MBR PowerPoint decks or generic meeting summaries.
---

# ATV Summary

ATV here means the user's quarterly manager-summary workflow. Produce a first-person, evidence-backed account of the report owner's contributions and outcomes, using previous manager summaries for structure and voice. Do not invent an expansion of the acronym.

## Choose the requested mode

- **Create:** Build the requested quarterly summary and save it in the selected `To Manager` folder, normally as Markdown when that matches the references.
- **Refresh:** Re-read the existing summary and reconcile new files, user corrections, and changed account status into it. Preserve unrelated user edits, established formatting, and supported content.
- **Account contribution:** Answer questions such as “What did I do to help this account?” with dated, cited evidence and a concise, paste-ready Participation entry. This is read-only unless the user also requests a report edit.

Read [references/reporting-guide.md](references/reporting-guide.md) for the report outline, financial treatment, and completion checks. Use the actual prior reports over that fallback outline when their structure differs.

## Establish the reporting contract

Identify the report owner, fiscal quarter, explicit start/end dates, source roots, prior reports, output format, and destination from the request and available context. Resolve “now” using the user's current local date, not the previous report's cutoff. Infer fiscal boundaries from source labels or established references rather than assuming calendar quarters. If the explicit window crosses a fiscal boundary, resolve or clearly disclose the discrepancy; do not silently count later-quarter activity as the requested quarter.

For the established Obsidian workflow, look for `Sales Team FY<yy>/To Manager`, earlier fiscal-year quarterly summaries, and the latest comparable current-year summary. Use earlier summaries as format/history references, not as new-quarter accomplishments. Inspect the selected sales folder recursively, including relevant mapped-rep, unmapped, engineering, and management subfolders. Honor a narrower user-selected scope.

Do not assume a particular machine path, account mapping, quarter, or report owner. Use the sources actually available. State material access gaps rather than implying that inaccessible conversations or connectors were reviewed.

## Build an evidence ledger before writing

For each material claim, retain: account and verified aliases; source locator and date; event date if established; actor; action; result/status; amount/type and identifiers if applicable; and open gaps.

- Select activity by the documented meeting/event date, usually the dated filename in this vault workflow. Do not use modification time as the activity date. If filename, transcript, and generated summary disagree, inspect the underlying evidence and record the unresolved date instead of choosing the convenient one.
- Treat generated summaries and tags as leads. Check the underlying transcript or original record for material outcomes, dollars, personal attribution, and mixed-account notes. A filename does not make every topic in a transcript belong to that customer.
- Reconcile alternate names when supported by the user or sources. Do not merge similarly named companies or different opportunities merely because they sound alike. An alias correction does not authorize renaming source notes or changing a registry.
- Separate what the report owner did from what the rep, specialist, partner, or customer did. Use “coordinated,” “reviewed,” or “participated” when supported; reserve “built,” “led,” “resolved,” and “delivered” for evidence of that work. Presence on an invite alone is not proof of contribution.
- Distinguish proposed, scheduled, demonstrated, tested, approved, signed, deployed, and resolved. Do not promote a plan, workaround, or demo to a completed POC or production migration.
- Record-count metrics are source records, not necessarily unique meetings, customer calls, opportunities, or personal wins. Deduplicate recaps and overlapping conversations before making event counts.

## Attribute closes and historical contributions separately

A close supplied directly by the user can establish its stated value/type/IDs. Attribute that confirmation explicitly, with its date when known; the linked meeting notes establish the participation, not necessarily the booking. Do not silently replace a newer user confirmation with a stale “Assigned” registry value.

Keep new revenue, renewal value, total contract value, ARR, workload credit, consumption, and proposal figures distinct. Do not calculate net-new revenue by subtracting a vaguely named “workload amount.” Include only compatible, labeled values in a subtotal, and do not count one deal twice under two account names. Preserve material cancellation, clawback, or retention uncertainty next to a reported close.

When useful participation predates the reporting window, search the relevant prior-year account notes and label the work as historical support for the current close. Do not count it as current-quarter activity. If no in-window work is found, say that without asserting that none occurred. Do not fill a Participation cell with an invented implementation story just because a close is confirmed.

## Write and cite

Use specific action + customer need + supported outcome/status, not an opportunity list or product catalog. Cover technical discovery, sizing/BOMs, partner coordination, post-sale support, customer health, enablement, reusable engineering, mentoring, and cross-mapping continuity when evidenced. Do not claim other teams' wins, event attendance, customer praise, or certifications from general team updates.

Place a source citation beside each sourced customer bullet, deal participation description, and material narrative claim. In Obsidian, use resolving `[[note title|date · account]]` links, with vault-relative paths when titles are ambiguous; escape alias pipes inside Markdown tables. In chat or other formats, use supported clickable file/source links. Attribute user-supplied transaction facts separately from note-derived participation. Never fabricate source URLs or identifiers.

For a refresh, compare current source paths/hashes and dates against the prior coverage record when available, then update the evidence, current status, affected totals, and cutoff together. A newly added file may describe an older event. Avoid duplicating an account narrative or dropping a user correction during regeneration.

## Finish within scope

Save only when requested, to the requested destination, using a new version or recoverable backup if an existing file must be replaced. Verify the saved file, citations, date window, arithmetic, and preservation of user edits. For Markdown, inspect the resulting headings/tables; for Word/PDF/slides, use the available format-specific workflow and render/verify the final artifact.

Keep source notes and registries read-only. Do not move notes, retag files, send a manager email, publish customer material, or change another report merely because this skill was invoked. Explain a meaningful unresolved gap once, close to the affected result, instead of overwhelming the summary with repetitive disclaimers.
