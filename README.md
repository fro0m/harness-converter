<div align="center">

<img src="docs/images/harness-converter-banner-dark.png" alt="Harness Converter — write AI rules once, use them across AI coding tools" width="100%">

# Harness Converter

**Write your AI coding rules once. Deploy them to 20 AI tools.**

Stop copy-pasting your project rules between `.cursor/rules/`, `CLAUDE.md`, `.github/instructions/`, `AGENTS.md`, `.windsurf/rules/`, `.kiro/steering/` and a dozen other files. Harness Converter turns **one** parameterized rule source into every harness format on disk — in one command.

[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
[![AI tools](https://img.shields.io/badge/AI%20tools-20-brightgreen)](#supported-tools)
[![Runtime deps](https://img.shields.io/badge/runtime%20deps-click%20only-informational)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-linux%20%7C%20macOS%20%7C%20Windows-lightgrey)](#installation)
[![License-free tests](https://img.shields.io/badge/tests-pytest%20%2B%20golden%20files-success)](tests/)

[Quick start](#quick-start) · [Supported tools](#supported-tools) · [How it works](#how-it-works) · [Install into a project](#installing-a-converted-harness-into-a-project) · [FAQ](#faq)

</div>

---

> Scope: what the converter does and how to run, install and develop with it.
> Structure: why, supported tools, quick start, how it works, usage, installing a converted harness, FAQ, development. Not here: the Ubego rules it converts (the AI toolkits) and the generated harnesses. Read this declaration before you add to the document
> (`software-developers-onboarding/product_development_workflow.md` §11).

## Why

Every AI coding tool invented its own rules format:

- **Cursor** wants `.cursor/rules/*.mdc` with `description`/`globs`/`alwaysApply` frontmatter
- **Claude Code** wants `.claude/rules/*.md` plus a `CLAUDE.md` with `@imports`
- **GitHub Copilot** wants `.github/instructions/*.instructions.md` with `applyTo` globs
- **OpenAI Codex / ZCode** want one root `AGENTS.md`
- **Devin Desktop** (formerly Windsurf) wants `.devin/rules/*.md` with `trigger: always_on`
- **Kiro, Zed, TRAE, Qoder, Junie, CodeBuddy, Augment Code, …** each want something else again

Maintaining the same rules in 20 formats by hand is copy-paste drift waiting to happen. Harness Converter is the single source of truth: author rules **once** as Cursor `.mdc` files (optionally parameterized with `{variables}`), then generate every target layout — correctly escaped, correctly placed, and validated — with one command. Switch AI tools whenever you like; your project rules come with you.

<div align="center">
<img src="docs/images/harness-converter-banner-alt.png" alt="Switch AI tools — keep your project rules" width="100%">
</div>

## Supported tools

One `.mdc` source becomes **all** of these, in a single run:

| # | Tool | Output location | Format | Docs |
|---|------|-----------------|--------|------|
| 1 | **VS Code + GitHub Copilot** | `.github/instructions/*.instructions.md` | YAML frontmatter (`applyTo`, `description`) | [VS Code docs](https://code.visualstudio.com/docs/agent-customization/custom-instructions) |
| 2 | **Visual Studio + GitHub Copilot** | shares `.github/instructions/` with VS Code | same `applyTo` files | [VS docs](https://learn.microsoft.com/en-us/visualstudio/ide/copilot-chat-context) |
| 3 | **Cursor** | `.cursor/rules/*.mdc` | pass-through (source format) | [Cursor docs](https://cursor.com/docs/context/rules) |
| 4 | **Devin Desktop** (formerly Windsurf) | `.devin/rules/*.md` | `trigger: always_on` frontmatter | [Devin Desktop FAQ](https://docs.devin.ai/desktop/devin-desktop-faq) |
| 5 | **Roo Code** | `.roo/rules/*.md` | plain markdown | [Roo docs](https://docs.roocode.com/features/custom-instructions/) |
| 6 | **Cline** | `.clinerules/*.md` | plain markdown | [Cline docs](https://github.com/saoudrizwan/cline/blob/main/docs/rules.md) |
| 7 | **Kilo Code** | `.kilo/rules/*.md` (+ legacy `.kilocode/rules/`) | plain markdown + `kilo.jsonc` | [Kilo docs](https://kilo.ai/docs/customize/custom-rules) |
| 8 | **Gemini CLI** | `.gemini/*.md` + `GEMINI.md` | `@import` master file | [Gemini CLI docs](https://github.com/google-gemini/gemini-cli/blob/main/docs/config.md) |
| 9 | **Google Antigravity** | `.agent/rules/*.md` | plain markdown | [Antigravity docs](https://codelabs.developers.google.com/getting-started-google-antigravity#7) |
| 10 | **Qwen Code** | `.qwen/*.md` + `QWEN.md` | `@import` master file | [Qwen docs](https://qwenlm.github.io/qwen-code-docs/en/users/configuration/settings/) |
| 11 | **Claude Code** | `.claude/rules/*.md` + `CLAUDE.md` | `@import` master file | [Claude Code docs](https://code.claude.com/docs/en/memory) |
| 12 | **OpenAI Codex** | `AGENTS.md` | all rules concatenated | [Codex docs](https://developers.openai.com/codex/guides/agents-md) |
| 13 | **ZCode** | shares `AGENTS.md` with Codex | all rules concatenated | [ZCode docs](https://zcode.z.ai/en/docs/agents) |
| 14 | **Kiro** | `.kiro/steering/*.md` | plain markdown (always included) | [Kiro docs](https://kiro.dev/docs/steering/) |
| 15 | **Zed** | `.rules` | all rules concatenated | [Zed docs](https://zed.dev/docs/ai/rules) |
| 16 | **JetBrains IDEs + Junie** | `.junie/AGENTS.md` | all rules concatenated | [Junie docs](https://junie.jetbrains.com/docs/guidelines-and-memory.html) |
| 17 | **TRAE** | `.trae/rules/*.md` | plain markdown | [TRAE docs](https://docs.trae.ai/ide/rules) |
| 18 | **Qoder** | `.qoder/rules/*.md` | plain markdown | [Qoder docs](https://docs.qoder.com/user-guide/rules) |
| 19 | **Augment Code** | `.augment/rules/*.md` | plain markdown (`always_apply`) | [Augment docs](https://docs.augmentcode.com/setup-augment/guidelines) |
| 20 | **CodeBuddy IDE** | `CODEBUDDY.md` | all rules concatenated | [CodeBuddy docs](https://www.codebuddy.ai/docs/ide/User-guide/Rules) |

Plus the **Codex `.rules` command-policy scaffold** (`.codex/rules/default.rules`) — an inert, hand-curatable Starlark `prefix_rule()` starter, distinct from the natural-language `AGENTS.md` ([Codex rules docs](https://learn.chatgpt.com/docs/agent-configuration/rules)).

Every output location and frontmatter contract above is taken from the tool's official documentation, and all YAML frontmatter is emitted through one always-quotes escaping path — descriptions containing `:`, `#`, or quotes stay valid YAML in every target.

## Quick start

```bash
# 1. Get the converter
git clone https://github.com/fro0m/harness-converter.git
cd harness-converter
poetry install            # or: pip install -e .

# 2. Lay out your rules (Cursor .mdc format), optionally with {variables}
mkdir -p my-rules/raw-rules-template
cat > my-rules/raw-rules-template/coding_standards.mdc <<'EOF'
{
  "name": "Coding Standards",
  "description": "How {ApplicationName} code is written",
  "content": "- Write tests first\n- No silent exceptions"
}
EOF
cat > my-rules/rules_definitions.json <<'EOF'
{ "ApplicationName": "MyProject" }
EOF

# 3. Convert — output dir is required
harness-converter my-rules -o path/to/output
```

The output directory now contains every harness format, ready to commit into any project (or install with [`install_harness.sh`](#installing-a-converted-harness-into-a-project)).

## How it works

A 4-stage pipeline runs on every invocation:

1. **Template variable substitution** — `{variable}` placeholders in `raw-rules-template/` are replaced from `rules_definitions.json`. Any missing variable aborts the run with the full list (and no partial output).
2. **Path & file validation** — every file path referenced in the rules (quoted paths, backticked paths, absolute/relative paths) is checked to exist. Broken references are reported before anything ships.
3. **Format conversion** — each `.mdc` rule is converted to all 20 targets: frontmatter targets get always-quoted YAML (`render_frontmatter`), plain-markdown targets get a `# description` header + body, single-file targets get the rules concatenated.
4. **Deployment** — files land in each tool's documented directory structure; non-template files are copied through unchanged.

Example: one rule in, everything out.

```
raw-rules-template/coding_standards.mdc
└── output/
    ├── .github/instructions/coding_standards.instructions.md   # VS Code + Visual Studio
    ├── .cursor/rules/coding_standards.mdc                       # Cursor
    ├── .devin/rules/coding_standards.md                         # Devin Desktop
    ├── .roo/rules/coding_standards.md                           # Roo Code
    ├── .clinerules/coding_standards.md                          # Cline
    ├── .kilo/rules/coding_standards.md + kilo.jsonc             # Kilo Code
    ├── .gemini/coding_standards.md + GEMINI.md                  # Gemini CLI
    ├── .agent/rules/coding_standards.md                         # Antigravity
    ├── .qwen/coding_standards.md + QWEN.md                      # Qwen Code
    ├── .claude/rules/coding_standards.md + CLAUDE.md            # Claude Code
    ├── .kiro/steering/coding_standards.md                       # Kiro
    ├── .qoder/rules/coding_standards.md                         # Qoder
    ├── .trae/rules/coding_standards.md                          # TRAE
    ├── .augment/rules/coding_standards.md                       # Augment Code
    ├── .junie/AGENTS.md                                         # Junie
    ├── .rules                                                   # Zed
    ├── CODEBUDDY.md                                             # CodeBuddy
    ├── .codex/rules/default.rules                               # Codex command policy
    └── AGENTS.md                                                # Codex + ZCode
```

### YAML escaping done right

Frontmatter targets share **one** renderer that single-quotes every scalar value with proper `''` escaping:

```yaml
---
description: 'Deploy: use # FF0000 only'
applyTo: '**'
---
```

A description containing `:`, `#`, or quotes is valid YAML in **every** target — the classic copy-paste bug where one tool escaped it and another didn't cannot happen, because the escaping path is shared.

## Usage

```bash
# Default configuration (rules_definitions.json next to raw-rules-template/)
harness-converter /path/to/project -o /path/to/output

# Explicit configuration file
harness-converter /path/to/project /path/to/rules-description.json -o /path/to/output

# Help
harness-converter --help
```

- The output directory (`-o`) is always explicit — the converter never writes outside it.
- Subdirectory structure inside `raw-rules-template/` is preserved inside each tool's rules directory (for tools whose docs require flat directories — Kilo Code, Augment Code — files are flattened automatically).
- Non-template files in the source tree are copied to the output unchanged.

### Programmatic use

```python
from harness_converter.converter import convert_file, convert_directory

outputs = convert_file("rule.mdc", output_dir="dist")
# -> {"vscode": ".github/instructions/rule.instructions.md", "cursor": ..., ...}

all_outputs = convert_directory("cooked_rules_template", output_dir="dist")
# -> {"vscode": [...], "devin": [...], "codex": [...], "copied": [...], ...}
```

## Installing a converted harness into a project

`install_harness.sh` runs the full pipeline — **convert → install → verify** — and deploys the entire generated bundle into a target project:

```bash
./install_harness.sh <toolkit_dir> <target_dir> [rules_definitions.json] [--link]
```

- Installs **every** top-level bundle entry: all harness directories (`.agent/`, `.augment/`, `.claude/`, `.clinerules/`, `.codebuddy/`, `.codex/`, `.cursor/`, `.devin/`, `.gemini/`, `.junie/`, `.kiro/`, `.kilo/`, `.kilocode/`, `.qoder/`, `.qwen/`, `.roo/`, `.trae/`, `.rules`), `AGENTS.md`, `CODEBUDDY.md`, `kilo.jsonc`, and anything else the converter copied through.
- By default **copies**; `--link` **symlinks** each entry so the target always reflects the live toolkit without reinstalling.
- Merges `.github/instructions/` into an existing real `.github/` (never clobbers your workflows), force-replaces the other generated entries.
- **Verifies the installed files in the target** — every rule file the bundle contains must exist in the target with byte-identical content (missing or diverging files fail the install), then every referenced path in the *installed* files must resolve. `VERIFY_ONLY=1` runs just these checks against an already-installed target (no conversion, no install) — handy for auditing an existing install.
- Flat rules directories (Kilo Code, Augment Code) get collision-safe filenames: same-named rules from different subdirectories become `subdir__name.md` instead of silently overwriting each other.
- Non-interactive and idempotent: re-running cleanly updates the target.

```bash
# Typical use (convert + copy all harness formats in + verify)
./install_harness.sh /path/to/toolkit /path/to/target/project

# Symlink the harness into the target instead of copying
./install_harness.sh /path/to/toolkit /path/to/target/project --link

# Install a pre-built bundle only (skip conversion)
INSTALL_BUNDLE=/path/to/bundle ./install_harness.sh /path/to/toolkit /path/to/target/project

# Audit an existing install (verify installed files + references only)
VERIFY_ONLY=1 ./install_harness.sh /path/to/toolkit /path/to/target/project
```

## FAQ

**Do I have to use Cursor to author the rules?**
No. The `.mdc` shape is just a markdown file with a small JSON/YAML header (`description` + `content`). Cursor users get a native round trip (the source *is* the Cursor output); everyone else just writes two fields.

**Which tools can I exclude?**
All targets are generated in one run by design — the point is that any tool's harness is already there when you (or a teammate) switch. Extra files in a repo are inert for tools that don't read them.

**Why an `AGENTS.md` shared by Codex and ZCode?**
Both tools discover the same plain-markdown `AGENTS.md` at the project root, so the converter writes it once and both targets point at it — no duplicate file to drift.

**Does it handle quotes/colons in descriptions?**
Yes — every frontmatter value is emitted through one always-quoted YAML renderer with `''` escaping. Descriptions like `Deploy: use # FF0000` stay valid in VS Code, Devin Desktop, and Cursor alike.

**Windows?**
Pure Python + pathlib-friendly paths; runs anywhere Python 3.8+ runs (Linux, macOS, Windows).

## Development

```bash
poetry install                 # or pip install -e .

# Unit tests (frontmatter helpers, escaping regression, converter equivalence,
# collision-safe flat naming, per-file master/bundle merging)
python -m pytest tests/ -v

# End-to-end installer tests (copy + symlink modes, tamper detection,
# broken references, empty bundle)
tests/test_install_harness.sh

# End-to-end demo conversion (writes golden outputs + a full project conversion)
python tests/test_converter.py

# Full pipeline smoke test
harness-converter my-rules -o /tmp/out
```

The repo tracks a golden conversion snapshot under `tests/test-mdc-files/` — the converted outputs of the sample rule in every format — so format regressions show up as reviewable diffs.

## Installation

**Poetry (recommended)**

```bash
poetry install
poetry run harness-converter --help
```

**pip**

```bash
pip install -e .
harness-converter /path/to/project -o /path/to/output
```

**No install** — run straight from the checkout:

```bash
./run_converter.sh /path/to/project -o /path/to/output
```

---

<div align="center">

**Write rules once. Use them across AI coding tools.**
⭐ Star this repo if it saved you an afternoon of format archaeology.

</div>
