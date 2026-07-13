# PROJECT: Project-Level Codex Rules

This folder installs project-level Codex rules into a specific project.

It is designed for this workflow:

1. Drag these files into a project root.
2. Double-click the installer.
3. Let Codex follow the installed project rules.

---

## Files

```text
PROJECT/
|-- install_project_rules.bat
|-- install_project_rules.ps1
|-- README_PROJECT_USAGE.md
|-- PROJECT_FILES/
    |-- AGENTS.md
    |-- .gitignore
    |-- .env.example
    |-- .editorconfig
    |-- .gitattributes
    |-- docs/
    |-- scripts/
    |-- data/
```

---

## Install into a project

Assume your project is:

```text
C:\Users\Administrator\Desktop\my_project
```

Steps:

1. Open this PROJECT folder.
2. Copy these items into your project root:

```text
install_project_rules.bat
install_project_rules.ps1
README_PROJECT_USAGE.md
PROJECT_FILES/
```

3. In the project root, double-click:

```text
install_project_rules.bat
```

The installer adds project rules and docs.

---

## Will it overwrite my files?

No by default.

The installer behavior is:

- If a file does not exist, create it.
- If a file already exists, skip it.

It does not overwrite source code.

---

## Main rules installed

### 1. Research before major planning

For new programs, major features, framework decisions, external integrations, data pipelines, scraping tasks, API integrations, or unfamiliar technical areas:

```text
research mainstream solutions
compare options
record findings
then plan implementation
```

Research notes go to:

```text
docs/TECH_RESEARCH.md
```

---

### 2. English-only internal project content

Internal project content must be English:

- code
- file names
- directory names
- variables
- functions
- comments
- docstrings
- logs
- tests
- internal docs
- markdown files
- commit messages

Chinese is allowed only for user-facing UI text.

Chinese UI strings should be isolated in:

```text
src/app/ui/
src/app/i18n/
src/app/locales/
src/app/constants/
```

---

### 3. Shared architecture for similar modules

Similar modules should share the same architecture and style.

Examples:

- similar API clients
- similar data fetchers
- similar UI pages
- similar service modules
- similar adapters
- similar validation flows

Before creating a similar module, Codex should search existing modules and reuse the current pattern.

Shared patterns are recorded in:

```text
docs/MODULE_PATTERNS.md
```

---

### 4. Feature linkage

Feature logic, business rules, validation, UI text, docs, tests, data sources, config, and secrets must be linked.

Feature links are recorded in:

```text
docs/FEATURE_MAP.md
```

Before changing a feature, Codex must check this file and update affected linked parts.

---

### 5. Data source traceability

External data sources must be recorded in:

```text
docs/DATA_SOURCES.md
data/source_registry.jsonl
```

Raw backups should go to:

```text
data/raw/
```

Processed outputs should go to:

```text
data/processed/
```

---

### 6. Safe secrets

Secrets may be used, but they must not be hard-coded or committed.

Use:

```text
.env
.env.local
secret manager
CI secret store
password manager
```

Document placeholders in:

```text
.env.example
docs/SECRETS.md
```

---

## Recommended Codex prompts

### Plan a new program or major feature

```text
Follow project rules to plan xxx. First research mainstream technical solutions, compare options, record findings in docs/TECH_RESEARCH.md, then propose an implementation plan. Do not edit code before the plan is clear.
```

### Create a similar module

```text
Before creating xxx, search for similar modules and identify the existing shared pattern. Reuse the pattern when possible. Update docs/MODULE_PATTERNS.md and docs/FEATURE_MAP.md if needed.
```

### Modify a feature

```text
Before modifying xxx, read docs/FEATURE_MAP.md and list all linked logic, rules, UI text, docs, tests, data sources, config, and secrets. Modify only planned files and update linked docs at the end.
```

### Fix a bug

```text
Fix xxx according to project rules. Read AGENTS.md and docs/CODEX_STATE.md first. Identify the cause, propose a plan, modify only planned files, run tests, and update docs/CODEX_STATE.md.
```

### Stop unrelated edits

```text
Stop. Run git status and git diff first. List all changed files and classify them as planned changes, out-of-plan changes, or files that should be reverted.
```

---

## 7. Incremental data pipeline by default

For data collection and analysis programs, the default design should use incremental automatic updates.

Codex should prefer:

- checkpoints
- cursors
- watermarks
- timestamps
- page tokens
- hashes
- idempotent merges
- duplicate detection
- state files under data/state/

Pipeline behavior is recorded in:

```text
docs/DATA_PIPELINE.md
```

---

## 8. Scheduled cache cleanup

Data and analysis programs should include a cache cleanup policy by default.

Cache policy is recorded in:

```text
docs/CACHE_POLICY.md
```

Cache files should normally live under:

```text
data/cache/
```

Cleanup should prefer temporary cache files before raw data or processed outputs.

Recommended prompt:

```text
Follow project rules to plan xxx. If this is a data collection or analysis workflow, design it as an incremental update pipeline by default. Include sync state, duplicate detection, raw backup, processed output, cache policy, cleanup schedule, and recovery behavior. Record the design in docs/DATA_PIPELINE.md and docs/CACHE_POLICY.md before editing code.
```


---

## Tool / Skill / Dependency Policy

This v7 pack allows Codex to install and call necessary free plugins, free connectors, official APIs, available skills, and Python packages.

Email, Koyfin, browser login, browser automation, and notification tools are not categorically banned. They may be used when configured and justified, with secrets masked and tool/provider status tracked.
