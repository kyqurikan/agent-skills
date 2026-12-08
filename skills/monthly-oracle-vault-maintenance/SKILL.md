---
name: monthly-oracle-vault-maintenance
description: Normalize sales tag properties, add exact FY27 SR/OppID matches, order sales tags, and maintain source maps and the living Oracle Vault wiki. Use for the combined monthly maintenance, a manual rerun, or its audit. Excludes transcript processing and dashboard changes.
metadata:
  version: "1.0.0"
---

# Monthly Oracle Vault Maintenance

Use the authoritative `~/Documents/Oracle Vault` for the established workflow. An explicitly authorized alternative vault is allowed. Read its `AGENT.md` completely, then `index.md`, recent relevant `log.md` entries and the latest completed combined run record. Do not ask again for already-approved paths. This skill executes maintenance, not scheduler changes, and never publishes the vault or run artifacts.

## Scope

The scripts enforce these seven business-note roots:

- `Sales Team FY26/Corporate Citizenship Reps/`
- `Sales Team FY26/Mapped Reps/`
- `Sales Team FY27/Engineering Management/`
- `Sales Team FY27/Mapped Reps/`
- `Sales Team FY27/Sales Management/`
- `Sales Team FY27/Training/`
- `Sales Team FY27/UnMapped - Not Mapped to Me/`

Prune `To Be Tagged FY*` and hidden directories before traversal. Skip symlinks, generated dashboards and Bases, helpers and unrelated paths. `Sales Team FY26/SR`, `Sales Team FY26/To Manager`, and `Sales Team FY27/Engineering Team` are outside this allowlist. Never enumerate, read, hash, link, modify or synthesize holding-folder contents. The only supporting control reads are `Sales Team FY27/Tag and SRs.md` for the SR lookup and `.obsidian/plugins/auto-note-mover/data.json` for the Manual-mode guard. Neither is edited or mapped. Leave dashboard/Base files and formulas untouched.

## Run

Read [the runbook](references/runbook.md) for the CLI and rollback protocol. The metadata helper uses Python 3.10+, Ruby/Psych and the sibling `fy27-sr-tagging` skill's table parser. Use one isolated run record outside the vault. For a preview, write only to that run record. For an authorized apply, review each stage's manifest, apply it, then continue from its verified output. A safe per-note skip or clean no-op can advance. Stop the run on an unmet guard, blocked stage, concurrent edit, or verification failure.

1. **Tag properties.** Normalize only a valid top-level YAML tags list and an unambiguous leading tag-only header (or one immediately after frontmatter). Preserve tag order, multiplicity and unrelated bytes. Leave untagged notes unchanged. Carry anomaly skips into the subsequent metadata stages.
2. **FY27 SR tagging.** Use only the five approved FY27 roots. Apply only a single case-sensitive Customer/CPR match with a complete SR/OppID pair from the same table row. Preserve all existing tags. Skip conflicts, mismatches and unsupported metadata. Confirm the ready notes became up to date. Never run the standalone skill's broad recursive scan.
3. **Tag order.** Canonically order valid YAML lists and add `Date_` only to a bare `M-D-YY` tag, preserving its digits. Block Order writes on ambiguous date structure or collisions. Report filename/date-tag disagreements and missing dates without guessing.
4. **Wiki.** From here treat raw notes as immutable. Follow [wiki maintenance](references/wiki-maintenance.md) to compare the post-Order inventory with the prior baseline and active maps, triangulate durable changes from approved notes, and stage the minimum useful changes. Preserve historical map snapshots and conflicting claims. Verify provenance, coverage, index placement, and active links. Append one wiki entry to `log.md` only when this stage makes meaningful changes.

Finish with **one summary** of the four stages, review items and next evidence, coverage and validation, and the external audit/rollback location. Report no vault writes for a clean no-op and distinguish skipped work from completed work.
