# Agent Skills

Reusable instructions for agents working on writing, development environments, design, and transcripts. Each skill has its own version and follows the [Agent Skills specification](https://agentskills.io/specification).

Each active skill includes `SKILL.md` for the agent's instructions. Skill READMEs, where available, cover installation and usage.

## Install a skill

From the project where you want to use it, run:

```bash
npx skills add kyqurikan/agent-skills --skill natural-writing
```

Choose the target agent when prompted. The [skills CLI](https://github.com/vercel-labs/skills) requires Node.js 22.20 or later and installs to the current project by default. Add `-g` for an installation across projects, or select Codex explicitly:

```bash
npx skills add kyqurikan/agent-skills --skill natural-writing -a codex
```

To see the available skills before installing:

```bash
npx skills add kyqurikan/agent-skills --list
```

Read the selected skill's instructions for runtime dependencies. Natural Writing requires no runtime tools or external services.

For a local checkout, you can also link a skill into your agent's skills directory. Replace the destination below with that directory's actual path:

```bash
ln -s "$PWD/skills/natural-writing" /path/to/agent/skills/natural-writing
```

## Choose a skill

### ✍️ [Natural Writing](./skills/natural-writing)

Drafting, editing, and reviewing prose with fewer generic AI writing habits. Preserves facts, uncertainty, voice, and useful detail; selects content for the reader; makes procedural checks actionable. Includes contextual examples and [comparison studies](evaluations/natural-writing/procedural-writing/REPORT.md). It does not judge authorship or promise detector evasion.

### 🧪 [Benchmark Improvement Loop](./skills/benchmark-improvement-loop)

Adding benchmarks and improving skills through comparable trials, independent outcome checks, separate development and confirmation sets, and recorded costs and failures. Repository agent instructions route benchmark work here.

### 🍎 [Apple Container Skill](./skills/apple-container-skill)

Running and troubleshooting Apple's `container` CLI on Apple silicon macOS: images, registries, networks, volumes, Container Machines, SSH forwarding, and experimental local Kubernetes. Guidance covers release differences and security fixes through 1.5.0.

### 🛠️ [DevContainer Helper](./skills/devcontainer-helper)

Designing and repairing Dev Containers and GitHub Codespaces: architecture, LTS images and Features, lockfiles, authentication, Docker access, prebuilds, WSL compatibility, and runtime validation.

### 🎨 [UX Designer](./skills/ux-designer)

Build, refine, critique and specify responsive interfaces using Refactoring UI principles. Use real content, visual hierarchy and browser checks for marketing pages, flows and dense workspaces. Includes optional CSS and Tailwind assets. [Interface benchmark](./benchmarks/ux-designer).

### 🔄 [GitHub Scrum Flow](./skills/github-scrum-flow)

Coordinating tracks, backlog items, GitHub issues, and branches through a PR-first Issue ↔ Track ↔ Branch workflow.

### 🎙️ [MacWhisper](./skills/macwhisper)

Listing and searching local transcriptions, fetching diarized transcripts with filtering, and tracking processed sessions. Supports read-only meeting metadata from an authorized Zoom connection. Local transcription workflows require macOS, MacWhisper, Node.js, and `sqlite3`.

### [Find Skills](./skills/find-skills)

Discover and install agent skills through the Skills CLI. This copy comes from [Vercel's Find Skills](https://github.com/vercel-labs/skills/tree/1c51a11654c2a8eded1b2ab21f48c76d18795ab2/skills/find-skills).

### [Reverse Engineer Anything](./skills/reverse-engineer-anything)

Inspect shipped artifacts and gather runtime evidence for systems you're authorized to analyze. The skill requires a separate [REA installation](https://github.com/morluto/rea).

## Custom skills

### 🏷️ [FY27 SR Tagging](./skills/fy27-sr-tagging)
Match FY27 sales notes to an SR mapping table using exact customer and owner tags, then preview or insert the corresponding SR Number and OppID tags.

- **Key Features:** YAML and inline-tag support, exact-pair corroboration, conflict detection, atomic writes, and idempotent verification.

### [Monthly Oracle Vault Maintenance](./skills/monthly-oracle-vault-maintenance)

Preview or run monthly Oracle Vault maintenance for sales tags, source maps, and the wiki. Uses the sibling FY27 SR Tagging skill for exact SR and OppID matches.

### [Obsidian Fiscal and Date Tags](./skills/obsidian-fiscal-date-tags)
Preview or apply filename-derived fiscal year, quarter, and date tags to Obsidian notes in a selected `AI Processed` folder.

### [Executive Summary](./skills/obsidian-executive-summary)

Generate and review an executive summary and technology lists from an Obsidian meeting transcript. Approved writes preserve the transcript and move the note to `AI Processed`.

### [Forced Summary](./skills/forced-summary)

When explicitly requested, insert the local model's summary and technology lists without factual-grounding review. The note goes to `AI Processed` for human review.

### [Master Summary](./skills/master-summary)

Run Executive Summary first, use Forced Summary for eligible failures, then apply fiscal year, quarter, and date tags to notes staged by that run. Requires the other two summary skills and Obsidian Fiscal and Date Tags.

### [ATV Quarterly Summary](./skills/atv-summary)
Create or refresh quarterly manager summaries from dated sales notes and earlier `To Manager` reports, or explain a named account's documented contribution.

- **Key Features:** First-person contribution narratives, inline source links, account-alias reconciliation, historical-versus-current activity, and clear separation of closes, renewals, pipeline, and revenue credit.
- **Invoke:** `$atv-summary`

### [MBR Monthly Review Deck](./skills/mbr-deck)
Create source-grounded monthly review PowerPoints using an existing example's 2x2 layout, including Trends, GtM opportunities/discussions, Risks, Innovation, and Health checks.

- **Key Features:** Template fidelity, inline customer/source citations, exact source registers, date-scoped evidence, and rendering/visual verification of the exported PPTX.
- **Invoke:** `$mbr-deck`

## ATV and MBR reporting examples

Use **ATV** for quarterly manager summaries and account-contribution write-ups. Provide the reporting window, sales-note folder, prior `To Manager` summaries, and destination.

```text
Use $atv-summary to create my Q2 manager summary using sales notes dated
<start date> through <cutoff date>. Follow my prior quarterly summaries,
include inline source links, and save it in my To Manager folder.
```

Use **MBR** for monthly PowerPoint reviews. Provide the month, account folders, example deck, and destination.

```text
Use $mbr-deck to create my <month year> MBR from the selected mapped and
unmapped account folders. Match <example.pptx>, include inline citations,
and render and verify the final PowerPoint before delivering it.
```

Both workflows distinguish supported outcomes from plans and estimates, and flag missing evidence. The skills contain reusable guidance; supply private customer notes and example reports at run time rather than adding them to this repository.

## Archived research

[Agent Browser Jev](./skills/agent-browser-jev) was retired on October 2, 2026. Its research report, evidence register, historical source, costs, failed experiments, and final NO-GO decisions remain available. The archive has no public `SKILL.md` and is excluded from installation discovery. Existing copies, old commits, tags, and forks remain available independently.

## Versions and releases

Skills use [Semantic Versioning](https://semver.org/) independently. An active skill's quoted `metadata.version` in `SKILL.md` is its canonical version; the root [changelog](CHANGELOG.md) records release history in [Keep a Changelog](https://keepachangelog.com/en/2.0.0/) format. Earlier unversioned development remains in Git history.

- **Major:** incompatible changes to triggering, required inputs, guarantees, outputs, or resource paths.
- **Minor:** compatible additions to capabilities, workflows, or material guidance.
- **Patch:** compatible corrections and clarifications.

To prepare a release:

1. Update the skill's version and matching changelog entry together.
2. Run `python3 .agents/scripts/validate_release_contract.py`, the skill-creator structural validator, and the checks relevant to that skill. Repository contributors should read [.agents/AGENTS.md](.agents/AGENTS.md) for the full requirements.
3. Commit or merge the validated change, then tag that commit as `<skill-name>/v<version>`, for example `natural-writing/v1.0.1`.
4. Create a GitHub Release from that tag using the matching committed changelog entry. Pushing commits alone does not create a GitHub Release.

Tag only committed changes. A retired skill removes `SKILL.md` and records its name, archived status, retirement version, and research paths in `ARCHIVE.json`. That manifest's `metadata.version` becomes the archive-contract version; retained executable package versions stay historical. The release validator checks the manifest and rejects public `SKILL.md` entrypoints inside archived directories.
