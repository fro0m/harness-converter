#!/usr/bin/env python3
"""
Regression tests for the collision and clobber fixes.

- Trello P4YQveOV: flat targets (Kilo Code, Augment Code) must fold the source's
  relative subdirectory into the output filename, and any generated filename
  that would overwrite an earlier output of the same run must be reported
  instead of failing silently.
- Trello C7KpqFpg: per-file mode (convert_file) must MERGE master-file imports
  (GEMINI.md / QWEN.md / CLAUDE.md) and concatenated bundles (AGENTS.md, .rules,
  .junie/AGENTS.md, CODEBUDDY.md) instead of leaving only the last rule.

Run with: venv/bin/python -m pytest tests/test_collision_and_merge.py -v
"""
import os
import shutil
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))

from harness_converter.converter import convert_directory, convert_file


def _write_rule(root, rel_dir, name, description, body):
    d = os.path.join(root, rel_dir)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, name + ".mdc")
    with open(path, "w", encoding="utf-8") as f:
        f.write('{"description": "%s", "content": "%s"}' % (description, body))
    return path


@pytest.fixture
def workspace():
    ws = tempfile.mkdtemp()
    yield ws
    shutil.rmtree(ws, ignore_errors=True)


# --- P4YQveOV: flat-target filename collisions --------------------------------

def _same_named_rules(ws):
    """Two rules named the same in different subdirectories, distinct content."""
    for rel, body in (("one", "rule ONE"), ("two", "rule TWO")):
        _write_rule(os.path.join(ws, "src"), rel, "same", rel + " desc", body)
    return convert_directory(os.path.join(ws, "src"), os.path.join(ws, "out"))


@pytest.mark.parametrize("target", ["kilo_code", "kilo_code_legacy", "augment_code"])
def test_flat_targets_do_not_lose_same_named_rules(workspace, target):
    results = _same_named_rules(workspace)
    flat_files = sorted(os.path.basename(p) for p in results[target] if p.endswith(".md"))
    assert flat_files == ["one__same.md", "two__same.md"]


def test_flat_collision_files_keep_their_own_content(workspace):
    _same_named_rules(workspace)
    one = open(os.path.join(workspace, "out/.kilo/rules/one__same.md")).read()
    two = open(os.path.join(workspace, "out/.kilo/rules/two__same.md")).read()
    assert "rule ONE" in one and "rule ONE" not in two
    assert "rule TWO" in two and "rule TWO" not in one


def test_flat_target_stays_flat_for_nested_rules(workspace):
    results = _same_named_rules(workspace)
    for p in results["kilo_code"]:
        if p.endswith(".md"):
            assert os.path.basename(os.path.dirname(p)) == "rules"


def test_normalization_collision_warns_instead_of_silently_losing(workspace, capsys):
    """Input dirs a-b and a_b normalize to the same output name: must warn."""
    for rel in ("a-b", "a_b"):
        _write_rule(os.path.join(workspace, "src"), rel, "same", "X", "x body")
    convert_directory(os.path.join(workspace, "src"), os.path.join(workspace, "out"))
    warnings = [l for l in capsys.readouterr().out.splitlines() if "overwrites" in l]
    assert warnings, "expected an overwrite warning for the normalization collision"


def test_nonflat_targets_keep_subdirectory_structure(workspace):
    _same_named_rules(workspace)
    assert os.path.isfile(os.path.join(workspace, "out/.roo/rules/one/same.md"))
    assert os.path.isfile(os.path.join(workspace, "out/.roo/rules/two/same.md"))
    assert os.path.isfile(os.path.join(workspace, "out/.claude/rules/two/same.md"))


# --- C7KpqFpg: per-file mode accumulates masters and bundles -------------------

def _convert_two_files(ws):
    outs = []
    for name, body in (("alpha", "alpha body"), ("beta", "beta body")):
        path = _write_rule(ws, ".", name, name + " desc", body)
        outs.append(convert_file(path, os.path.join(ws, "out")))
    return outs


@pytest.mark.parametrize("master,needle", [
    (".gemini/GEMINI.md", "@alpha.md"),
    (".qwen/QWEN.md", "@alpha.md"),
    (".claude/CLAUDE.md", "@rules/alpha.md"),
])
def test_per_file_mode_accumulates_master_imports(workspace, master, needle):
    _convert_two_files(workspace)
    content = open(os.path.join(workspace, "out", master)).read()
    assert needle in content
    assert needle.replace("alpha", "beta") in content


@pytest.mark.parametrize("bundle", ["AGENTS.md", ".rules", ".junie/AGENTS.md", "CODEBUDDY.md"])
def test_per_file_mode_accumulates_bundle_bodies(workspace, bundle):
    _convert_two_files(workspace)
    content = open(os.path.join(workspace, "out", bundle)).read()
    assert "alpha body" in content and "beta body" in content


def test_per_file_mode_masters_and_bundles_are_idempotent(workspace):
    _convert_two_files(workspace)
    # Re-convert alpha: neither imports nor bodies may duplicate
    alpha = _write_rule(workspace, ".", "alpha", "alpha desc", "alpha body")
    convert_file(alpha, os.path.join(workspace, "out"))
    gemini = open(os.path.join(workspace, "out/.gemini/GEMINI.md")).read()
    agents = open(os.path.join(workspace, "out/AGENTS.md")).read()
    assert gemini.count("@alpha.md") == 1
    assert agents.count("alpha body") == 1


def test_per_file_single_conversion_matches_directory_mode_master(workspace):
    """A fresh per-file conversion writes the same master shape as directory mode."""
    path = _write_rule(workspace, ".", "solo", "solo desc", "solo body")
    convert_file(path, os.path.join(workspace, "out"))
    gemini = open(os.path.join(workspace, "out/.gemini/GEMINI.md")).read()
    assert gemini == "# Gemini CLI Rules\n\n@solo.md\n"
