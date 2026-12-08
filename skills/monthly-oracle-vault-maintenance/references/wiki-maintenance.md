# Wiki stage

Capture the wiki baseline before drafting. The helper checks the post-Order approved source inventory and creates a `wiki` snapshot of the controlled pages. `delta.json` compares the initial run inventory against the provided baseline and identifies new, missing and pre-run changed paths. `order-result.json` carries the verified post-Order inventory; each stage plan retains its exact before/after hashes.

```sh
python3 -B scripts/maintenance.py wiki-before --vault "$vault" --run "$run"
```

- Inventory first. For removed/added pairs, use an exact verified fingerprint or independent evidence to establish a move/rename. A similar title alone is an ambiguity. Do not silently assume a pre-run hash change is a transcript change, or that an unexplained change is tag-only. Document verified provenance.
- Reuse the existing leaf source maps and rollups under `01-sources/`. Keep their historical bytes and add dated deltas or successors as specified by `AGENT.md`. Update only affected maps and counts. Each eligible source must appear once in the active map lists or manifests. Historical paths are not the active inventory. Never follow excluded historical links into their destinations.
- Review new or materially changed evidence in the approved sources, corroborating generated summaries against the recorded content where it matters. Update existing canonical pages under `wiki/` (or the established wiki-layer paths explicitly defined by `AGENT.md`). Create a kebab-case page only for a distinct, durable subject that cannot be placed in an existing page. Cite the most specific approved source or a traceable synthesis near each claim. Keep time-bound proposals, decisions, contradictory assertions, the source of uncertainty, and what evidence would resolve it separate. Never reuse unverified pricing, licensing, security or compliance claims as current product truth.
- Refresh `index.md` after meaningful wiki or map changes. Verify every active source-map entry resolves to an approved note with no omissions or duplicates. Check current internal links and index descriptions/categories. Repair live stale links only when the intended destination is unambiguous. Preserve historical lists and report the distinction. Surface ambiguous targets and gaps; never expand the approved scope. Check that important claims have source or synthesis links and no new path points to holding or excluded territory. Existing dashboard links can be retained without reading or editing their targets.
- Stage complete replacement bytes outside the vault under `<run>/wiki-staged/`, mirroring vault-relative paths for the exact intended targets. Preserve unrelated YAML, bytes, line endings, mode and final-newline state for existing pages. Include only one append to `log.md` for the stage. Include the timestamp, scope and reasons, pages changed, evidence and uncertainties, validation, and the private run directory. A no-op has no staged files or log entry.

Before invoking `wiki-plan`, review the exact diffs, YAML, claim trails, active links and counts. The helper verifies mechanical scope, baseline hashes, line endings and append-only files. It does not make semantic decisions or replace the agent's active-link and provenance audit. `wiki-apply` uses the reviewed staged outputs and writes `inventory.json` and a completed `journal.json` outside the vault for the next run. Use it after a verified no-op too; it will not write to the vault in that case.

```sh
python3 -B scripts/maintenance.py wiki-plan --vault "$vault" --run "$run"
python3 -B scripts/maintenance.py wiki-apply --vault "$vault" --run "$run"
```

Finish with one summary. Include unresolved metadata anomalies, broken or ambiguous links, contradictions, and suggested next approved evidence. Report whether the current source-map coverage matches the approved inventory and where the private audit and rollback originals live.
