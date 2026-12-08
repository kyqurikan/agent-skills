# Monthly runbook

Run from the skill directory. Set `vault` to the already approved vault and `runs` to the private run archive outside it. These are shell examples, not scheduler directives. `init` creates the run folder exclusively. Use the most recent completed run's `inventory.json` as the optional baseline. Never confuse an unfinished run or a historical source-map count with the active inventory. No baseline is better than an unverified baseline.

```sh
vault="$HOME/Documents/Oracle Vault"
runs="${CODEX_HOME:-$HOME/.codex}/oracle-vault-maintenance/runs"
run="$runs/$(date +%Y%m%dT%H%M%S%z)"
python3 -B scripts/maintenance.py init --vault "$vault" --run "$run"
```

To use a baseline, add `--baseline /absolute/path/to/previous/inventory.json` to `init`. Keep the run archive private. The run artifacts can contain non-public paths, tag values, note backups and staged notes. Never put them in Git or send them to an external summarizer. The scripts never require network access.

## Metadata stages

For each of `properties`, `sr`, then `order`, run `plan`, review the counts, skip reasons, exact paths and staged changes, and then run `apply` with the same stage and run path when authorized. The Properties stage always comes first. Commands for later stages require the prior stage's verified result. For a read-only preview, stop before applying; if the first plan has changes, do not preview a later stage against unnormalized live files.

```sh
python3 -B scripts/maintenance.py plan properties --vault "$vault" --run "$run"
python3 -B scripts/maintenance.py apply properties --vault "$vault" --run "$run"
```

For `sr`, install `fy27-sr-tagging` next to this skill, or pass `--sr-script` with the trusted `tag_fy27_srs.py` path at both plan and apply. The helper imports the table parser and OppID recognizer only. It never calls the standalone scanner or writer. Do not broaden target roots when a pair fails to match. Invalid or incomplete rows and existing conflicting tags need human review. A proposed ID that cannot be represented as a bare YAML string is skipped.

Order uses these families: `FY##`, `Q#`, `Date_`, `CPR_` / `CPR_Manager_` / `RVP_` / `ENG_Manager_`, `Customer…`, `Partner_`, `Specialist_`, numeric SR IDs, `POC` / `JEP` / `RFP`, then `Internal` / `NoShow` / `Training` / `Enablement` / `Troubleshooting` / `External` / `Canceled` / `Cancelled`, then other tags including OppIDs. Use case-insensitive ordering with a deterministic tie-break within families, numeric SR order, and the listed fixed order for lifecycle/status. Never infer a date from the filename when a tag is missing or disagrees. The filename is audit evidence only.

The helper checks Manual Auto Note Mover before and after each metadata stage and before each write. It checks full approved-note inventories between stages, stages exact bytes, keeps external rollback originals, rechecks hashes and modes immediately before each write, and verifies the resulting inventory. The SR stage also verifies the unchanged lookup and transitions from `ready` to `up_to_date`. A changed metadata stage appends one entry to `log.md`; a no-op appends nothing. Do not toggle plugins, retry writes blindly, or rewrite an earlier log entry. On failure, point to the journal's written paths and rollback originals. Do not automatically restore over concurrent edits.

After verified Order, proceed to [wiki maintenance](wiki-maintenance.md).
