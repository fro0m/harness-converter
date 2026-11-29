#!/usr/bin/env bash
# End-to-end tests for install_harness.sh (Trello DLcsp665 + P4YQveOV).
#
# Covers:
#   - full convert -> install -> verify pipeline in copy mode (nested rules,
#     collision-safe flat Kilo/Augment names)
#   - symlink mode (--link) with verification reading through the links
#   - VERIFY_ONLY mode: MISSING in target, CONTENT MISMATCH detection
#   - broken reference detection (fatal)
#   - empty bundle: verification must not treat "no matches" as success
#
# Run: tests/test_install_harness.sh
set -u
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALLER="$SCRIPT_DIR/../install_harness.sh"

PASS=0
FAIL=0
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

say()  { printf '%s\n' "$*"; }
ok()   { say "  PASS: $*"; PASS=$((PASS + 1)); }
bad()  { say "  FAIL: $*"; FAIL=$((FAIL + 1)); }

# make_toolkit <dir> — a small toolkit with nested + same-basename rules
make_toolkit() {
  local tk="$1"
  mkdir -p "$tk/raw-rules-template/subdir" "$tk/raw-rules-template/subdir2"
  cat > "$tk/rules_definitions.json" <<'EOF'
{ "ApplicationName": "TestApp" }
EOF
  cat > "$tk/raw-rules-template/coding.mdc" <<'EOF'
{"description": "Coding rules", "content": "Follow the TestApp coding rules."}
EOF
  cat > "$tk/raw-rules-template/subdir/same.mdc" <<'EOF'
{"description": "Subdir rule", "content": "Subdir variant of the same-named rule."}
EOF
  cat > "$tk/raw-rules-template/subdir2/same.mdc" <<'EOF'
{"description": "Subdir2 rule", "content": "Subdir2 variant of the same-named rule."}
EOF
}

say "=== install_harness.sh tests ==="

# --- 1. Happy path, copy mode -------------------------------------------------
say "1. copy mode: convert + install + verify"
tk="$TMP_ROOT/copy/toolkit"; tg="$TMP_ROOT/copy/target"
make_toolkit "$tk"; mkdir -p "$tg"
if "$INSTALLER" "$tk" "$tg" > "$TMP_ROOT/copy.log" 2>&1; then
  ok "installer exited 0"
else
  bad "installer exited non-zero"; sed -n '1,40p' "$TMP_ROOT/copy.log"
fi
grep -q "installed files match the bundle" "$TMP_ROOT/copy.log" \
  && ok "verification reported matching installed files" \
  || bad "no 'installed files match the bundle' line (see copy.log)"
# Collision-safe flat names for the two same-basename nested rules
for f in "subdir__same.md" "subdir2__same.md" "coding.md"; do
  [ -f "$tg/.kilo/rules/$f" ] && ok ".kilo/rules/$f installed" || bad ".kilo/rules/$f missing"
done
[ -f "$tg/.kilo/rules/subdir/same.md" ] && bad "flat kilo target nested a subdir (collision risk)" \
  || ok "flat kilo target contains no nested subdir"
grep -q "Subdir2 variant" "$tg/.kilo/rules/subdir2__same.md" \
  && ok "collision-safe file kept its own content" || bad "subdir2__same.md has wrong content"
# Nested non-flat target preserved the subdirectory
[ -f "$tg/.claude/rules/subdir/same.md" ] && ok ".claude/rules/subdir/same.md installed (nested)" \
  || bad "nested .claude rule missing"
[ -f "$tg/AGENTS.md" ] && ok "AGENTS.md installed" || bad "AGENTS.md missing"

# --- 2. Symlink mode ----------------------------------------------------------
say "2. symlink mode (--link): verify reads through the links"
tk="$TMP_ROOT/link/toolkit"; tg="$TMP_ROOT/link/target"
make_toolkit "$tk"; mkdir -p "$tg"
if "$INSTALLER" "$tk" "$tg" --link > "$TMP_ROOT/link.log" 2>&1; then
  ok "installer exited 0"
else
  bad "installer exited non-zero"; sed -n '1,40p' "$TMP_ROOT/link.log"
fi
[ -L "$tg/AGENTS.md" ] && ok "AGENTS.md is a symlink" || bad "AGENTS.md is not a symlink"
grep -q "installed files match the bundle" "$TMP_ROOT/link.log" \
  && ok "verification reads through the links" \
  || bad "verification failed in symlink mode (see link.log)"

# --- 3. VERIFY_ONLY: missing target file --------------------------------------
#    NOTE: run against the COPY-mode install from test 1. In symlink mode the
#    target IS the bundle (deleting "in the target" deletes from the bundle),
#    so a missing-file divergence can only exist in copy mode.
say "3. verify-only mode detects a missing installed file"
COPY_TK="$TMP_ROOT/copy/toolkit"; COPY_TG="$TMP_ROOT/copy/target"
rm -f "$COPY_TG/.roo/rules/subdir/same.md"
if VERIFY_ONLY=1 "$INSTALLER" "$COPY_TK" "$COPY_TG" > "$TMP_ROOT/missing.log" 2>&1; then
  bad "verify-only exited 0 despite a missing installed file"
else
  ok "verify-only exited non-zero for a missing installed file"
fi
grep -q "MISSING in target: .roo/rules/subdir/same.md" "$TMP_ROOT/missing.log" \
  && ok "reported the exact missing file" || bad "did not report the missing file (see missing.log)"

# --- 4. VERIFY_ONLY: tampered target content ----------------------------------
say "4. verify-only mode detects changed installed content"
"$INSTALLER" "$COPY_TK" "$COPY_TG" >> "$TMP_ROOT/reinstall.log" 2>&1 \
  && ok "reinstall restored the deleted file" || bad "reinstall failed (see reinstall.log)"
printf '\nTAMPERED\n' >> "$COPY_TG/AGENTS.md"
if VERIFY_ONLY=1 "$INSTALLER" "$COPY_TK" "$COPY_TG" > "$TMP_ROOT/tamper.log" 2>&1; then
  bad "verify-only exited 0 despite tampered AGENTS.md"
else
  ok "verify-only exited non-zero for tampered content"
fi
grep -q "CONTENT MISMATCH: AGENTS.md" "$TMP_ROOT/tamper.log" \
  && ok "reported the tampered file" || bad "did not report the mismatch (see tamper.log)"
"$INSTALLER" "$COPY_TK" "$COPY_TG" >> "$TMP_ROOT/reinstall.log" 2>&1 \
  && VERIFY_ONLY=1 "$INSTALLER" "$COPY_TK" "$COPY_TG" > "$TMP_ROOT/clean.log" 2>&1 \
  && ok "clean target passes verify-only" || bad "verify-only failed on a clean install (see clean.log)"

# --- 5. Broken reference is fatal ---------------------------------------------
say "5. broken reference in an installed rule is fatal"
tk="$TMP_ROOT/ref/toolkit"; tg="$TMP_ROOT/ref/target"
make_toolkit "$tk"; mkdir -p "$tg"
cat > "$tk/raw-rules-template/broken.mdc" <<'EOF'
{"description": "Broken ref", "content": "See `docs/does_not_exist.md` for details."}
EOF
if "$INSTALLER" "$tk" "$tg" > "$TMP_ROOT/ref.log" 2>&1; then
  bad "installer exited 0 despite a broken reference"
else
  ok "installer exited non-zero for a broken reference"
fi
grep -q "MISSING (fatal)" "$TMP_ROOT/ref.log" \
  && ok "reported the missing reference as fatal" || bad "no fatal reference report (see ref.log)"

# --- 6. Empty bundle: no silent success ---------------------------------------
say "6. empty bundle fails verification (no glob matches is not success)"
tk="$TMP_ROOT/empty/toolkit"; tg="$TMP_ROOT/empty/target"
mkdir -p "$tk" "$tg" "$TMP_ROOT/empty/bundle"
if INSTALL_BUNDLE="$TMP_ROOT/empty/bundle" "$INSTALLER" "$tk" "$tg" > "$TMP_ROOT/empty.log" 2>&1; then
  bad "installer exited 0 on an empty bundle"
else
  ok "installer exited non-zero on an empty bundle"
fi
grep -q "no rule files found in the bundle" "$TMP_ROOT/empty.log" \
  && ok "reported no-rule-files error" || bad "no no-rule-files error (see empty.log)"

say ""
say "=== $PASS passed, $FAIL failed ==="
[ "$FAIL" -eq 0 ]
