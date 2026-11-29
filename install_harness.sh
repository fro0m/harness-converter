#!/bin/bash
# install_harness.sh — convert a toolkit and install its harness bundle into a
# target project.
#
# Full pipeline: convert -> install -> verify.
#
# Usage: install_harness.sh <toolkit_dir> <target_dir> [rules_definitions.json] [--link]
# Env:   VERIFY_ONLY=1 skips conversion and install and only verifies an
#        already-installed target (bundle must exist as the comparison source).
#
# - Converts <toolkit_dir> via harness-converter into <toolkit_dir>/copy-content-to-prj-directory
#   (using the given rules_definitions.json, or the toolkit's default).
# - Installs the ENTIRE bundle into <target_dir> — that is, every top-level entry
#   produced by the converter: all harness formats (.agent/, .augment/, .claude/,
#   .clinerules/, .codebuddy/, .codex/, .cursor/, .devin/, .gemini/,
#   .github/instructions/, .junie/, .kiro/, .kilo/, .kilocode/, .qoder/, .qwen/,
#   .roo/, .trae/, .rules, AGENTS.md, CODEBUDDY.md, kilo.jsonc) plus any other
#   files the converter copied through. By default it COPIES them; with --link
#   it SYMLINKS each top-level bundle entry into the target instead (so the
#   harness always reflects the live toolkit without reinstall). Symlinks are
#   machine-local and should be gitignored in the target repo.
# - Force-replaces the generated harness entries in <target_dir> (these are
#   generated files, never hand-edited). Merges .github/instructions/ into an
#   existing .github/ rather than clobbering other .github content.
# - Verifies the INSTALLED files in the target (every bundle rule file must
#   exist there with identical content) and then verifies every referenced
#   path in the installed rule files resolves against the target.
#
# Designed to be non-interactive and idempotent.
#
# Portability: this script locates the harness-converter source relative to its
# own location (no hardcoded paths). Python is resolved as follows:
#   1. <repo>/venv/bin/python   (if a local venv exists)
#   2. python3 on PATH, with PYTHONPATH=<repo>/src
set -euo pipefail

# Resolve the directory containing this script (the repo root).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONVERTER_DIR="$SCRIPT_DIR"

# Resolve a working Python interpreter + converter invocation.
# Prefer a local venv; fall back to system python3 with PYTHONPATH pointing at src.
# PY_ENV holds any env-var assignments needed so 'harness_converter' is importable.
if [ -x "$CONVERTER_DIR/venv/bin/python" ]; then
  PY="$CONVERTER_DIR/venv/bin/python"
  # The venv may be bare (package not installed into it); always expose this
  # checkout's src on PYTHONPATH so 'harness_converter' is importable.
  PY_ENV=("PYTHONPATH=$CONVERTER_DIR/src")
  CONVERTER=("env" "${PY_ENV[@]}" "$PY" -m harness_converter.cli)
else
  PY="$(command -v python3 || true)"
  if [ -z "$PY" ]; then
    echo "Error: python3 not found on PATH and no venv at $CONVERTER_DIR/venv." >&2
    exit 1
  fi
  PY_ENV=("PYTHONPATH=$CONVERTER_DIR/src")
  CONVERTER=("env" "${PY_ENV[@]}" "$PY" -m harness_converter.cli)
fi

if [ "$#" -lt 2 ]; then
  echo "Usage: $0 <toolkit_dir> <target_dir> [rules_definitions.json] [--link]" >&2
  echo "  --link  Install the bundle as symlinks into the target (default: copy)." >&2
  exit 1
fi

# Parse options (--link/-l may appear anywhere); collect positionals.
LINK_MODE=0
positionals=()
for arg in "$@"; do
  case "$arg" in
    --link|-l) LINK_MODE=1 ;;
    *) positionals+=("$arg") ;;
  esac
done
if [ "${#positionals[@]}" -lt 2 ]; then
  echo "Usage: $0 <toolkit_dir> <target_dir> [rules_definitions.json] [--link]" >&2
  exit 1
fi

TOOLKIT="$(cd "${positionals[0]}" && pwd)"
TARGET="$(cd "${positionals[1]}" && pwd)"
CONFIG="${positionals[2]:-$TOOLKIT/rules_definitions.json}"
# BUNDLE may be overridden (e.g. web toolkit's per-variant output dirs).
BUNDLE="${INSTALL_BUNDLE:-$TOOLKIT/copy-content-to-prj-directory}"
# VERIFY_ONLY=1 skips conversion and install and only runs the dangling-entry,
# installed-file and reference checks against an already-installed target
# (auditing an existing install; also how the verification regression tests
# simulate a tampered target — Trello DLcsp665). The bundle must exist: it is
# the reference the installed files are compared against.
VERIFY_ONLY="${VERIFY_ONLY:-0}"

echo "==> Toolkit : $TOOLKIT"
echo "==> Target  : $TARGET"
echo "==> Config  : $CONFIG"
echo "==> Bundle  : $BUNDLE"
echo "==> Python  : $PY"
if [ "$LINK_MODE" -eq 1 ]; then
  echo "==> Mode    : symlink (--link)"
else
  echo "==> Mode    : copy (default)"
fi
if [ "$VERIFY_ONLY" -eq 1 ]; then
  echo "==> Mode    : verify-only (no conversion, no install)"
fi

# 1. Convert (skip if INSTALL_BUNDLE preset and bundle already exists — install-only mode)
if [ "$VERIFY_ONLY" -eq 1 ]; then
  echo "==> Converting... (skipped — verify-only mode)"
elif [ -z "${INSTALL_BUNDLE:-}" ]; then
  echo "==> Converting..."
  rm -rf "$TOOLKIT/cooked_rules_template" "$BUNDLE"
  if ! conv_out="$("${CONVERTER[@]}" "$TOOLKIT" "$CONFIG" -o "$BUNDLE" 2>&1)"; then
    echo "$conv_out" | tail -20 >&2
    echo "Error: conversion failed for $TOOLKIT" >&2
    exit 1
  fi
  echo "$conv_out" | sed -n '/Stage 2/,/completed successfully/p'
else
  echo "==> Converting... (skipped — using preset bundle $BUNDLE)"
fi

if [ ! -d "$BUNDLE" ]; then
  echo "Error: bundle not found at $BUNDLE" >&2
  exit 1
fi

# 2. Clean generated harness artifacts in target (generated files; never hand-edited).
#    Remove both real dirs/files and any leftover symlinks from prior symlink installs.
#    CRITICAL: remove any symlink BEFORE operating on a path beneath it. If .github is a
#    symlink into the bundle, `rm -rf target/.github/instructions` would follow the link
#    and delete the bundle's own files. So: unlink .github first, then clean instructions.
#    NOTE: .github is NOT removed wholesale when real — a project may have real
#    .github/workflows. Only .github/instructions (the harness output) is removed.
#    Skipped in verify-only mode: the target under audit must not be touched.
if [ "$VERIFY_ONLY" -eq 1 ]; then
  echo "==> Cleaning generated entries in target... (skipped — verify-only mode)"
else
echo "==> Cleaning generated entries in target..."
# Every top-level entry the converter emits (harness dirs + root files).
# .windsurf/ is kept in the cleanup list for legacy bundles; the converter now
# emits .devin/ (Devin Desktop, formerly Windsurf).
GENERATED_TOP=(.agent .augment .claude .clinerules .codebuddy .codex .cursor .devin .gemini .junie .kiro .kilo .kilocode .qoder .qwen .roo .trae .windsurf .rules kilo.jsonc AGENTS.md CODEBUDDY.md)
for d in "${GENERATED_TOP[@]}"; do
  if [ -L "$TARGET/$d" ] || [ -e "$TARGET/$d" ]; then rm -rf "$TARGET/$d"; fi
done
if [ -L "$TARGET/.github" ]; then
  rm -f "$TARGET/.github"                       # leftover symlink from a prior install
else
  rm -rf "$TARGET/.github/instructions"         # real .github — clear only the harness output
fi
fi

# 3. Install the ENTIRE bundle into the target.
#    Iterate every top-level bundle entry. Each entry is installed whole — either
#    copied or symlinked into the target. The ONE special case is .github: a project
#    may keep its own real .github/ (e.g. workflows), so only .github/instructions is
#    deployed and merged, never clobbering the rest of .github.
#    Skipped in verify-only mode: the target under audit must not be touched.
if [ "$VERIFY_ONLY" -eq 1 ]; then
  echo "==> Installing all bundle entries... (skipped — verify-only mode)"
else
echo "==> Installing all bundle entries..."
# pushd (not cd): the working directory is restored afterwards so the
# verification globs below can be qualified explicitly (Trello DLcsp665 — the
# bare cd made later globs resolve against the bundle, "verifying" files that
# were never installed).
pushd "$BUNDLE" >/dev/null

install_count=0

# Install one top-level bundle entry into the target.
# Args: <entry basename>. Uses LINK_MODE, $BUNDLE, $TARGET from the environment.
# Handles ALL bundle entries; .github is the only entry that needs special handling
# (merge instructions only) — everything else is installed wholesale.
install_entry() {
  local entry="$1"
  local src="$BUNDLE/$entry"

  if [ "$entry" = ".github" ]; then
    # .github: preserve any existing real .github content; only deploy instructions.
    mkdir -p "$TARGET/.github"
    rm -rf "$TARGET/.github/instructions"
    if [ -d "$BUNDLE/.github/instructions" ]; then
      if [ "$LINK_MODE" -eq 1 ]; then
        ln -sfn "$BUNDLE/.github/instructions" "$TARGET/.github/instructions"
        echo "  linked: .github/instructions"
      else
        mkdir -p "$TARGET/.github/instructions"
        cp -R "$BUNDLE/.github/instructions/." "$TARGET/.github/instructions/"
        echo "  merged: .github/instructions"
      fi
      install_count=$((install_count + 1))
    fi
    return
  fi

  # mcp.json: targets commonly keep it as a symlink into this very bundle;
  # copying onto it would abort with "are the same file". Same file -> skip,
  # any other symlink -> replace with a fresh copy.
  if [ "$entry" = "mcp.json" ] && [ -L "$TARGET/$entry" ]; then
    if [ "$(stat -Lc %d:%i "$TARGET/$entry" 2>/dev/null)" = "$(stat -Lc %d:%i "$src" 2>/dev/null)" ]; then
      echo "  skipped: $entry (target already links to this bundle file)"
      install_count=$((install_count + 1))
      return
    fi
    rm -f "$TARGET/$entry"
  fi

  # All other entries (harness dirs + root files): install wholesale.
  if [ "$LINK_MODE" -eq 1 ]; then
    ln -sfn "$src" "$TARGET/$entry"
    echo "  linked: $entry"
  else
    cp -R "$entry" "$TARGET/"
    echo "  copied: $entry"
  fi
  install_count=$((install_count + 1))
}

# Iterate every top-level entry — regular and dotfiles — so nothing is skipped.
shopt -s dotglob nullglob
for entry in *; do
  # Explicit if so a broken symlink ([ -e ] fails) never returns non-zero
  # and aborts the whole install under set -e.
  if [ -e "$entry" ]; then
    install_entry "$entry"
  else
    echo "skipping broken entry: $entry"
  fi
done
shopt -u dotglob nullglob
popd >/dev/null

echo "  installed $install_count top-level bundle entries"
fi

# 3b. Guard: every installed entry must exist and must not be a dangling
#     symlink. A symlink install that points at a toolkit bundle that is
#     missing (or was installed from a nonexistent source) leaves the target
#     with broken AGENTS.md / .claude/... entries that silently disable all
#     rules. Fail loudly here so the breakage is caught at install time.
echo "==> Checking installed entries resolve (no dangling links/files)..."
dangling=0
CHECK_ENTRIES=("${GENERATED_TOP[@]}" .github/instructions mcp.json)
for d in "${CHECK_ENTRIES[@]}"; do
  if [ -L "$TARGET/$d" ] || [ -e "$TARGET/$d" ]; then
    if [ -L "$TARGET/$d" ] && [ ! -e "$TARGET/$d" ]; then
      echo "  DANGLING: $TARGET/$d -> $(readlink "$TARGET/$d")" >&2
      dangling=$((dangling + 1))
    fi
  fi
done
if [ "$dangling" -ne 0 ]; then
  echo "Error: $dangling installed entry(ies) are dangling symlinks — toolkit bundle missing or incomplete: $BUNDLE" >&2
  exit 1
fi
echo "  ok: no dangling entries"

# 4. Verify the INSTALLED files in the target — not the bundle (Trello DLcsp665:
#    the previous implementation expanded these globs against the bundle cwd, so
#    step 4 "verified" bundle files that were never installed; in copy mode any
#    divergence between bundle and target went undetected). The globs are
#    expanded against the BUNDLE — the record of what should have been
#    installed — and every match must exist in the TARGET with byte-identical
#    content (cmp, equivalent to comparing sha256 digests). In symlink mode the
#    comparison reads through the link, also catching dangling installs.
#    Globs are recursive (**) so nested rule subdirectories are verified too.
#    A bundle with rule files but zero verified target files is fatal — missing
#    glob matches are never treated as success.
echo "==> Verifying installed files in target against bundle..."
shopt -s globstar nullglob
RULE_FILE_GLOBS=(
  "AGENTS.md"
  ".claude/CLAUDE.md" ".claude/rules/**/*.md"
  ".agent/rules/**/*.md"
  ".clinerules/**/*.md"
  ".roo/rules/**/*.md"
  ".devin/rules/**/*.md"
  ".kilocode/rules/**/*.md"
  ".kilo/rules/**/*.md"
  ".gemini/**/*.md"
  ".qwen/**/*.md"
  ".github/instructions/**/*.md"
  ".cursor/rules/**/*.mdc"
  ".kiro/steering/**/*.md"
  ".qoder/rules/**/*.md"
  ".augment/rules/**/*.md"
  ".junie/AGENTS.md"
  ".trae/rules/**/*.md"
  ".rules"
  "CODEBUDDY.md"
)
verify_total=0
verify_fail=0
TARGET_RULE_FILES=()
for g in "${RULE_FILE_GLOBS[@]}"; do
  for bundle_file in "$BUNDLE"/$g; do
    [ -f "$bundle_file" ] || continue
    rel="${bundle_file#"$BUNDLE/"}"
    target_file="$TARGET/$rel"
    verify_total=$((verify_total + 1))
    if [ ! -f "$target_file" ]; then
      echo "  MISSING in target: $rel" >&2
      verify_fail=$((verify_fail + 1))
      continue
    fi
    if ! cmp -s "$bundle_file" "$target_file"; then
      echo "  CONTENT MISMATCH: $rel" >&2
      verify_fail=$((verify_fail + 1))
    fi
    TARGET_RULE_FILES+=("$target_file")
  done
done
shopt -u globstar nullglob
if [ "$verify_total" -eq 0 ]; then
  echo "Error: no rule files found in the bundle for verification — bundle is empty or incomplete: $BUNDLE" >&2
  exit 1
fi
if [ "$verify_fail" -ne 0 ]; then
  echo "Error: $verify_fail of $verify_total installed file(s) missing in target or diverging from the bundle: $TARGET" >&2
  exit 1
fi
echo "  ok: $verify_total installed files match the bundle"

# 4b. Verify referenced paths resolve (validate against the target dir, reading
#     the INSTALLED target files collected above — not the bundle: an agent that
#     reads .claude/rules/general.md must not hit a dangling reference either).
#     Fatal: missing cross-repo references (../…) and missing rule documents
#     (.md/.mdx/.rules/.json). Warn-only: build outputs and tool artifacts
#     (dist/, node_modules/, .venv/… exist only after a local build).
echo "==> Verifying references..."
env "${PY_ENV[@]}" "$PY" - "$TARGET" "${TARGET_RULE_FILES[@]}" <<'PYEOF'
import sys
from harness_converter.converter import extract_file_paths_from_content, validate_file_path
base = sys.argv[1]
files = [a for a in sys.argv[2:] if __import__('os').path.isfile(a)]
fatal_exts = ('.md', '.mdx', '.rules', '.json')
total = 0
missing_fatal, missing_warn = [], []
for f in files:
    content = open(f, encoding='utf-8').read()
    for p in extract_file_paths_from_content(content):
        if any(s in p.lower() for s in ('http://', 'https://', 'mailto:', 'ftp://')):
            continue
        total += 1
        ok, _ = validate_file_path(p, base)
        if not ok and p.endswith('.'):
            ok, _ = validate_file_path(p.rstrip('.'), base)
        if ok:
            continue
        if p.startswith('../') or p.endswith(fatal_exts):
            missing_fatal.append((f, p))
        else:
            missing_warn.append((f, p))
print(f"  files: {len(files)} | references: {total} | fatal: {len(missing_fatal)} | warn: {len(missing_warn)}")
for f, p in missing_fatal:
    print(f"    MISSING (fatal): {p}   [{f}]")
for f, p in missing_warn:
    print(f"    missing (warn):  {p}   [{f}]")
sys.exit(1 if missing_fatal else 0)
PYEOF
echo "==> Done: $TARGET"
