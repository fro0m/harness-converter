#!/usr/bin/env python3
"""
Unit tests for the shared frontmatter helpers and the converters built on them.

Regression tests for Trello card 01rkxsiX: the five formerly copy-pasted
frontmatter blocks had diverged — VS Code escaped the description but the
Devin (Windsurf) target did not, so a description containing ':' or '#'
produced invalid YAML. All frontmatter now flows through render_frontmatter,
which always single-quotes scalar values.

Run with: venv/bin/python -m pytest tests/test_frontmatter.py -v
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

from harness_converter.converter import (
    parse_frontmatter,
    render_frontmatter,
    convert_to_vscode_instructions,
    convert_to_devin_instructions,
    convert_to_roo_instructions,
    convert_to_cline_instructions,
    convert_to_kilo_code_instructions,
    convert_to_gemini_cli_instructions,
    convert_to_antigravity_instructions,
    convert_to_qwen_code_instructions,
    convert_to_claude_code_instructions,
    convert_to_codex_instructions,
    convert_to_zcode_instructions,
)


# --- parse_frontmatter -------------------------------------------------------

def test_parse_frontmatter_json_shape():
    meta, body = parse_frontmatter('{"description": "D", "content": "B"}')
    assert meta == {"description": "D"}
    assert body == "B"


def test_parse_frontmatter_json_without_description():
    meta, body = parse_frontmatter('{"name": "N", "content": "B"}')
    assert meta == {}
    assert body == "B"


def test_parse_frontmatter_fenced_yaml():
    meta, body = parse_frontmatter("---\ndescription: 'D'\nglobs: **/*\n---\n\nB\n")
    assert meta == {"description": "D", "globs": "**/*"}
    assert body.strip() == "B"


def test_parse_frontmatter_plain_markdown():
    meta, body = parse_frontmatter("# Header\n\nBody")
    assert meta == {}
    assert body == "# Header\n\nBody"


def test_parse_frontmatter_malformed_fences_treated_as_body():
    meta, body = parse_frontmatter("---\nno closing fence")
    assert meta == {}
    assert body == "no closing fence"


def test_parse_frontmatter_unquotes_both_quote_styles():
    meta, _ = parse_frontmatter("---\na: 'x'\nb: \"y\"\n---\nbody")
    assert meta == {"a": "x", "b": "y"}


# --- render_frontmatter ------------------------------------------------------

def test_render_frontmatter_quotes_every_scalar():
    rendered = render_frontmatter({"trigger": "always_on", "globs": "**/*"})
    assert rendered == "---\ntrigger: 'always_on'\nglobs: '**/*'\n---"


def test_render_frontmatter_escapes_colon_hash_and_quotes():
    rendered = render_frontmatter({"description": "Deploy: use # FF0000, it's 'red'"})
    # 'it''s' is the YAML single-quote escape; the whole value stays one scalar
    assert "description: 'Deploy: use # FF0000, it''s ''red'''" in rendered
    if HAS_YAML:
        assert yaml.safe_load(rendered.split("---")[1])["description"] == "Deploy: use # FF0000, it's 'red'"


# --- the card's bug: ':' / '#' in descriptions produced invalid YAML ----------

DESCRIPTION_WITH_SPECIALS = "Deploy: use # FF0000 only"

@pytest.mark.skipif(not HAS_YAML, reason="PyYAML not installed")
@pytest.mark.parametrize("converter", [convert_to_vscode_instructions, convert_to_devin_instructions])
def test_frontmatter_targets_emit_valid_yaml_for_special_descriptions(converter):
    for source in (
        '{"description": "%s", "content": "body"}' % DESCRIPTION_WITH_SPECIALS,
        "---\ndescription: %s\n---\n\nbody" % DESCRIPTION_WITH_SPECIALS,
    ):
        output = converter(source)
        fm = output.split("---")[1]
        parsed = yaml.safe_load(fm)
        assert parsed["description"] == DESCRIPTION_WITH_SPECIALS


def test_vscode_instructions_shape():
    output = convert_to_vscode_instructions('{"description": "D", "content": "B"}')
    assert output == "---\ndescription: 'D'\napplyTo: '**'\n---\n\nB"


def test_vscode_instructions_without_description():
    output = convert_to_vscode_instructions("B")
    assert output == "---\napplyTo: '**'\n---\n\nB"


def test_devin_instructions_shape():
    output = convert_to_devin_instructions('{"description": "D", "content": "B"}')
    assert output == (
        "---\ntrigger: 'always_on'\ndescription: 'D'\nglobs: '**/*'\n---\n\nB"
    )


def test_devin_instructions_empty_description_is_quoted_empty_string():
    output = convert_to_devin_instructions("B")
    assert "description: ''" in output


# --- plain-markdown targets share one implementation --------------------------

def test_cline_kilo_roo_outputs_are_identical():
    for source in ('{"description": "D", "content": "B"}', "---\ndescription: D\n---\nB"):
        expected = convert_to_roo_instructions(source)
        assert convert_to_cline_instructions(source) == expected
        assert convert_to_kilo_code_instructions(source) == expected


def test_roo_description_becomes_header():
    assert convert_to_roo_instructions('{"description": "D", "content": "B"}') == "# D\n\nB"
    assert convert_to_roo_instructions("B") == "B"


@pytest.mark.parametrize("converter", [
    convert_to_gemini_cli_instructions,
    convert_to_antigravity_instructions,
    convert_to_qwen_code_instructions,
    convert_to_claude_code_instructions,
    convert_to_codex_instructions,
    convert_to_zcode_instructions,
])
def test_delegating_plain_targets_match_roo(converter):
    assert converter('{"description": "D", "content": "B"}') == "# D\n\nB"


def test_converters_round_trip_through_parse_frontmatter():
    """Output of a frontmatter target re-parses to the same description + body."""
    meta, body = parse_frontmatter(convert_to_devin_instructions(
        '{"description": "D: #x", "content": "B"}'))
    assert meta["description"] == "D: #x"
    assert body.strip() == "B"
