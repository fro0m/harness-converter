"""
Converter module that transforms AI coding rules and instruction files (harnesses)
among different IDEs and AI agentic environments.
Supports VS Code + GitHub Copilot (and Visual Studio), Cursor, Devin Desktop
(formerly Windsurf), Roo Code, Cline, Gemini CLI, Kilo Code, Google Antigravity,
Qwen Code, Claude Code, OpenAI Codex, ZCode, Kiro, Zed, TRAE, Qoder, CodeBuddy,
Augment Code, and JetBrains Junie.
"""
import os
import json
import re
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable


def normalize_directory_component(name: str) -> str:
    """
    Normalize a single directory component.

    Directories should use hyphens between parts, not underscores.
    """
    if not name or name in ('.', '..'):
        return name

    prefix = ''
    if name.startswith('.'):
        prefix = '.'
        name = name[1:]

    normalized = re.sub(r'[_\s]+', '-', name)
    normalized = re.sub(r'-+', '-', normalized)
    return prefix + normalized


def normalize_relative_path(path: str) -> str:
    """Normalize all components of a relative path for directories."""
    if not path or path == '.':
        return ''

    parts = path.split(os.sep)
    normalized_parts = [normalize_directory_component(part) for part in parts if part and part != '.']
    return os.sep.join(normalized_parts)


def normalize_file_base_name(name: str) -> str:
    """Normalize a file base name to use underscores for part separators."""
    if not name:
        return name

    prefix = ''
    if name.startswith('.'):
        prefix = '.'
        name = name[1:]

    normalized = re.sub(r'[-\s]+', '_', name)
    normalized = re.sub(r'_+', '_', normalized)
    return prefix + normalized


def normalize_file_name(file_name: str) -> str:
    """Normalize a file name while preserving its extension."""
    base, ext = os.path.splitext(file_name)
    return normalize_file_base_name(base) + ext


def substitute_template_variables(content: str, variables: Dict[str, Any]) -> Tuple[str, List[str]]:
    """
    Substitute {variable} placeholders in content with values from variables dict.

    Args:
        content: Text content with {variable} placeholders
        variables: Dictionary of variable name -> value mappings
50
    Returns:
        Tuple of (substituted_content, list_of_missing_variables)
    """
    # Find all {variable} patterns in the content, but exclude JSON-like structures
    # This pattern looks for {variable} where variable doesn't contain quotes, colons
    # or newlines to avoid matching JSON object syntax like {"key": "value"}
    # and to prevent an unbalanced '{' in prose from swallowing text across lines
    variable_pattern = re.compile(r'\{([^}"\':\s][^}\n]*)\}')
    found_variables = variable_pattern.findall(content)

    # Track missing variables
    missing_variables = []
    substituted_content = content

    for var_name in found_variables:
        if var_name in variables:
            # Substitute the variable with its value
            placeholder = f"{{{var_name}}}"
            substituted_content = substituted_content.replace(placeholder, str(variables[var_name]))
        else:
            missing_variables.append(var_name)

    return substituted_content, missing_variables


def load_rules_description_json(json_path: str) -> Dict[str, Any]:
    """
    Load and parse the rules-description.json configuration file.
    
    Args:
        json_path: Path to the rules-description.json file
        
    Returns:
        Dictionary containing variable definitions
        
    Raises:
        FileNotFoundError: If the JSON file doesn't exist
        json.JSONDecodeError: If the JSON file is malformed
    """
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"Configuration file not found: {json_path}")
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(f"Malformed JSON in {json_path}: {e.msg}", e.doc, e.pos)


def process_stage1_template_substitution(raw_rules_dir: str, rules_json_path: str, cooked_rules_dir: str) -> None:
    """
    Stage 1: Template Variable Substitution
    Process all template files in raw-rules-template directory and substitute variables.
    
    Args:
        raw_rules_dir: Path to raw-rules-template directory
        rules_json_path: Path to rules-description.json file
        cooked_rules_dir: Path to output cooked-rules-template directory
        
    Raises:
        ValueError: If any variables are missing from configuration
        FileNotFoundError: If directories or files don't exist
    """
    if not os.path.isdir(raw_rules_dir):
        raise FileNotFoundError(f"Raw rules template directory not found: {raw_rules_dir}")
    
    # Load variable definitions
    variables = load_rules_description_json(rules_json_path)
    
    # Track all missing variables across all files
    all_missing_variables = set()
    
    # Create output directory
    shutil.rmtree(cooked_rules_dir, ignore_errors=True)
    os.makedirs(cooked_rules_dir, exist_ok=True)
    
    # Process all files recursively
    for root, dirs, files in os.walk(raw_rules_dir):
        for file in files:
            input_file_path = os.path.join(root, file)
            
            # Calculate relative path from raw_rules_dir to maintain structure
            rel_path = os.path.relpath(input_file_path, raw_rules_dir)
            output_file_path = os.path.join(cooked_rules_dir, rel_path)
            
            # Create output directory structure
            os.makedirs(os.path.dirname(output_file_path), exist_ok=True)
            
            # Read file content
            try:
                with open(input_file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Substitute variables
                substituted_content, missing_vars = substitute_template_variables(content, variables)
                
                # Track missing variables
                all_missing_variables.update(missing_vars)
                
                # Write substituted content to output file
                with open(output_file_path, 'w', encoding='utf-8') as f:
                    f.write(substituted_content)
                    
            except UnicodeDecodeError:
                # For binary files, just copy them as-is
                with open(input_file_path, 'rb') as f_in:
                    with open(output_file_path, 'wb') as f_out:
                        f_out.write(f_in.read())
    
    # If any variables are missing, show error and raise exception
    if all_missing_variables:
        missing_list = sorted(list(all_missing_variables))
        error_msg = f"Missing variables in rules-description.json: {', '.join(missing_list)}"
        print(f"Error: {error_msg}")
        
        # Clean up cooked_rules_dir on error
        if os.path.exists(cooked_rules_dir):
            shutil.rmtree(cooked_rules_dir)
        
        raise ValueError(error_msg)


def extract_file_paths_from_content(content: str) -> List[str]:
    """
    Extract potential file paths and directory references from content.
    
    Args:
        content: Text content to scan for file paths
        
    Returns:
        List of potential file paths found in the content
    """
    paths = []
    
    # Common path patterns to look for
    path_patterns = [
        # Absolute paths starting with / or ~
        r'["\']([/~][^\s"\']+)["\']',
        r'["\']([A-Za-z]:[\\\/][^\s"\']+)["\']',  # Windows paths
        # Relative paths
        r'["\']([.]{1,2}[/\\][^\s"\']+)["\']',
        # Common file extensions
        r'["\']([^\s"\']+\.[a-zA-Z0-9]{1,5})["\']',
        # Path-like patterns without quotes.
        # Use a lookbehind for whitespace/string-start instead of \b: \b before a
        # leading '/' (~ or .) never matches (both are non-word chars), so the old
        # \b patterns only ever captured partial paths (e.g. '/dev/...' from
        # '/home/dev/...'). The lookbehind anchors the match at a real boundary.
        r'(?<![^\s])([/~][^\s]+)',
        r'(?<![^\s])([.]{1,2}[/\\][^\s]+)',
        # Backtick-quoted path-like tokens (markdown inline code), e.g.
        # `docs/architecture.md` or `../onboarding/git_guidelines.md`. Require a
        # slash so plain inline code (commands, flags, branch names) is not
        # treated as a path.
        r'`([^`\s]+[/\\][^`\s]*)`',
    ]
    
    for pattern in path_patterns:
        matches = re.findall(pattern, content)
        paths.extend(matches)
    
    # Remove duplicates while preserving order
    unique_paths = []
    seen = set()
    for path in paths:
        if path not in seen and len(path) > 1:  # Filter out very short matches
            seen.add(path)
            unique_paths.append(path)
    
    return unique_paths


def validate_file_path(path: str, base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """
    Validate if a file path exists and is accessible.
    
    Args:
        path: File path to validate
        base_dir: Base directory for relative paths
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        # Handle relative paths
        if not os.path.isabs(path) and base_dir:
            full_path = os.path.join(base_dir, path)
        else:
            full_path = path
        
        # Expand user home directory
        full_path = os.path.expanduser(full_path)
        
        if os.path.exists(full_path):
            return True, ""
        else:
            return False, f"Path does not exist: {path}"
            
    except (OSError, ValueError) as e:
        return False, f"Invalid path '{path}': {str(e)}"


def process_stage2_path_validation(cooked_rules_dir: str) -> List[str]:
    """
    Stage 2: Path and File Validation
    Parse all files in cooked-rules-template and validate file paths and references.
    
    Args:
        cooked_rules_dir: Path to cooked-rules-template directory
        
    Returns:
        List of validation error messages (empty if all paths are valid)
    """
    if not os.path.isdir(cooked_rules_dir):
        return [f"Cooked rules directory not found: {cooked_rules_dir}"]
    
    validation_issues = []
    
    # Process all files recursively
    for root, _, files in os.walk(cooked_rules_dir):
        for file in files:
            file_path = os.path.join(root, file)
            
            try:
                # Try to read as text file
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Extract potential file paths
                found_paths = extract_file_paths_from_content(content)
                
                # Validate each path
                for path in found_paths:
                    # Skip very common patterns that are not file paths
                    if any(skip in path.lower() for skip in ['http://', 'https://', 'mailto:', 'ftp://']):
                        continue
                    
                    is_valid, error_msg = validate_file_path(path, os.path.dirname(file_path))
                    
                    if not is_valid:
                        rel_file_path = os.path.relpath(file_path, cooked_rules_dir)
                        validation_issues.append(f"In {rel_file_path}: {error_msg}")
                        
            except UnicodeDecodeError:
                # Skip binary files
                continue
            except Exception as e:
                rel_file_path = os.path.relpath(file_path, cooked_rules_dir)
                validation_issues.append(f"Error reading {rel_file_path}: {str(e)}")
    
    return validation_issues


def parse_mdc_file(file_path: str) -> str:
    """
    Read a Cursor IDE MDC file and return its content as plain text.
    
    Args:
        file_path: Path to the MDC file
        
    Returns:
        Content of the MDC file as plain text
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Return the content as is, to be processed by convert_to_vscode_instructions
    return content


def _quote_yaml_single(value: str) -> str:
    """Quote a scalar as a YAML single-quoted string, doubling embedded quotes.

    In YAML single-quoted scalars a literal ' is escaped by doubling it (''),
    which keeps values containing ':', '#', or quotes valid in every target
    tool's frontmatter parser.
    """
    return "'" + value.replace("'", "''") + "'"


def parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """
    Parse a Cursor MDC source document into (metadata, body).

    Accepts the three source shapes the converter sees:
    - a JSON object with 'description'/'content' keys (Cursor export shape),
    - a markdown document with '---' fenced YAML frontmatter,
    - plain markdown (no metadata; returned as the body with an empty dict).

    Frontmatter values are returned unquoted as strings; only a top-level
    'description' string is picked up from the JSON shape.

    Args:
        text: Content of the MDC source document

    Returns:
        Tuple of (metadata dict, instruction body)
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict):
        metadata: Dict[str, str] = {}
        description = data.get("description")
        if isinstance(description, str) and description:
            metadata["description"] = description
        return metadata, str(data.get("content") or "")

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        # No leading '---', so the entire content is the main body
        return {}, text

    frontmatter_lines: List[str] = []
    body_lines: List[str] = []
    in_frontmatter = True

    # Start scanning from the line *after* the first '---'
    for line in lines[1:]:
        if in_frontmatter and line.strip() == "---":
            in_frontmatter = False  # Closing '---' found
            continue  # Don't add this '---' to body or frontmatter
        (frontmatter_lines if in_frontmatter else body_lines).append(line)

    if in_frontmatter:
        # Closing '---' was not found: malformed frontmatter. Treat everything
        # after the first '---' as body for robustness.
        return {}, "\n".join(frontmatter_lines)

    metadata = {}
    for fm_line in frontmatter_lines:
        if ":" not in fm_line:
            continue
        key, val = fm_line.split(":", 1)
        key, val = key.strip(), val.strip()
        if not key:
            continue
        # Basic unquoting of scalar values
        if (val.startswith("'") and val.endswith("'")) or \
           (val.startswith('"') and val.endswith('"')):
            val = val[1:-1]
        metadata[key] = val
    return metadata, "\n".join(body_lines)


def render_frontmatter(data: Dict[str, Any]) -> str:
    """
    Render a metadata dict as a fenced YAML frontmatter block ('---' lines included).

    Every scalar value is single-quoted (with '' escaping), so descriptions
    containing ':', '#', or quotes always produce valid YAML. This is the single
    render path for all frontmatter-emitting targets, which keeps their escaping
    behavior from diverging.

    Args:
        data: Metadata dict in the order the keys should appear

    Returns:
        The frontmatter block text, without a trailing newline
    """
    lines = ["---"]
    for key, value in data.items():
        lines.append(f"{key}: {_quote_yaml_single(str(value))}")
    lines.append("---")
    return "\n".join(lines)


def _instruction_document(frontmatter: Dict[str, Any], body: str) -> str:
    """Assemble a frontmatter block + instruction body document."""
    return render_frontmatter(frontmatter) + "\n\n" + body.strip()


def _plain_markdown_instructions(mdc_content: str) -> str:
    """Body-only instructions: an optional '# description' header then the body."""
    metadata, body = parse_frontmatter(mdc_content)
    parts: List[str] = []
    description = metadata.get("description")
    if description:
        parts.append(f"# {description}")
        parts.append("")  # Blank line after header
    parts.append(body.strip())
    return "\n".join(parts)


def convert_to_vscode_instructions(mdc_content: str) -> str:
    """
    Convert MDC content (JSON or YAML-like) to VS Code Copilot instruction file format.
    The output will have YAML frontmatter with 'description' (if available) and 'applyTo: **',
    followed by the main instruction body.

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for VS Code instruction files
    """
    metadata, body = parse_frontmatter(mdc_content)
    frontmatter: Dict[str, Any] = {"applyTo": "**"}
    if metadata.get("description"):
        frontmatter = {"description": metadata["description"], "applyTo": "**"}
    return _instruction_document(frontmatter, body)




def convert_to_devin_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Devin Desktop rules format (formerly Windsurf).
    Rules are markdown files in .devin/rules/ with YAML frontmatter
    (trigger: always_on, description, globs) followed by the main instruction
    body. The Windsurf editor was folded into Cognition's Devin Desktop
    (https://devin.ai/desktop); .devin/rules/ is the preferred location and
    takes precedence over the legacy .windsurf/rules/ fallback.

    See: https://docs.devin.ai/desktop/devin-desktop-faq

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Devin Desktop rules files
    """
    metadata, body = parse_frontmatter(mdc_content)
    frontmatter = {
        "trigger": "always_on",
        "description": metadata.get("description", ""),
        "globs": "**/*",
    }
    return _instruction_document(frontmatter, body)




def convert_to_cline_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Cline rules format.
    Cline rules are plain markdown files without frontmatter, identical to the
    Roo Code format, so they share one implementation (see _plain_markdown_instructions).

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Cline rules files
    """
    return convert_to_roo_instructions(mdc_content)




def convert_to_roo_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Roo Code instructions format.
    Roo Code instructions are plain text/markdown files without frontmatter.
    This is the canonical plain-markdown implementation shared by Cline,
    Kilo Code, Gemini CLI, Antigravity, Qwen Code, Claude Code, Codex,
    ZCode, and every other body-only target.

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Roo Code instruction files
    """
    return _plain_markdown_instructions(mdc_content)




def convert_to_gemini_cli_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Gemini CLI instructions format.
    Gemini CLI instructions are plain text/markdown files without frontmatter.

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Gemini CLI instruction files
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_antigravity_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Google Antigravity instructions format.
    Antigravity instructions are plain text/markdown files without frontmatter,
    stored in .agent/rules/ directory.

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Google Antigravity instruction files
    """
    return convert_to_roo_instructions(mdc_content)



def convert_to_kilo_code_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Kilo Code instructions format.
    Kilo Code instructions are plain markdown files without frontmatter, identical
    to the Roo Code format, so they share one implementation.

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Kilo Code instruction files
    """
    return convert_to_roo_instructions(mdc_content)






def write_kilo_json(base_output_dir: str, rule_files: List[str]) -> str:
    """
    Write a kilo.jsonc config file with instructions referencing all rule files.

    Per Kilo documentation (https://kilo.ai/docs/customize/custom-rules#vscode):
    - Project rules are configured via the 'instructions' key in kilo.jsonc
    - Rules are placed in .kilo/rules/ directory
    - A glob pattern can reference all rules

    Args:
        base_output_dir: Base output directory (e.g. copy-content-to-prj-directory)
        rule_files: List of relative rule file paths

    Returns:
        Path to the written kilo.jsonc file
    """
    kilo_json_path = os.path.join(base_output_dir, "kilo.jsonc")

    instructions = [".kilo/rules/*.md"]

    kilo_config = {
        "$schema": "https://app.kilo.ai/config.json",
        "instructions": instructions
    }

    os.makedirs(base_output_dir, exist_ok=True)
    with open(kilo_json_path, 'w', encoding='utf-8') as f:
        json.dump(kilo_config, f, indent=2)
        f.write('\n')

    return kilo_json_path


def convert_to_qwen_code_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Qwen Code instructions format.
    Qwen Code (fork of Gemini CLI) uses QWEN.md context files with plain markdown.
    Individual rule files are plain markdown without frontmatter.

    See: https://qwenlm.github.io/qwen-code-docs/en/users/configuration/settings/
    (Context Files section)

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Qwen Code instruction files
    """
    return convert_to_roo_instructions(mdc_content)




def convert_to_claude_code_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Claude Code instructions format.
    Claude Code uses .claude/rules/ directory with plain markdown files.
    Rules without a 'paths' frontmatter field are loaded unconditionally.

    See: https://code.claude.com/docs/en/memory
    (Organize rules with .claude/rules/ section)

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Claude Code rule files
    """
    return convert_to_roo_instructions(mdc_content)




def convert_to_codex_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to OpenAI Codex instructions format.
    Codex uses AGENTS.md files with plain markdown content.
    Codex discovers AGENTS.md by walking from project root to current directory.

    See: https://developers.openai.com/codex/guides/agents-md

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for OpenAI Codex AGENTS.md
    """
    return convert_to_roo_instructions(mdc_content)




def convert_to_zcode_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to ZCode instructions format.
    ZCode uses a single AGENTS.md file (plain markdown, no frontmatter) at the
    workspace root as its always-on instruction/rules mechanism. Per-rule content
    is identical to the Codex target; the directory walk concatenates all rules
    into one AGENTS.md.

    See: https://zcode.z.ai/en/docs/agents

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for ZCode AGENTS.md
    """
    return convert_to_roo_instructions(mdc_content)




def build_codex_rules_scaffold() -> str:
    """
    Build the Codex .rules scaffold.

    Codex `.rules` files are Starlark `prefix_rule()` definitions that control
    which shell commands Codex may run outside the sandbox. They are distinct
    from the natural-language `AGENTS.md` (already emitted as the Codex target).
    The `.mdc` source is prose and cannot be auto-translated into Starlark
    command-prefix patterns, so this emits a documented, inert scaffold at the
    correct path for the user to curate.

    See: https://learn.chatgpt.com/docs/agent-configuration/rules

    Returns:
        The scaffold content for `.codex/rules/default.rules`.
    """
    return (
        "# Codex command-policy rules (Starlark).\n"
        "#\n"
        "# Auto-scaffolded by harness-converter. Curate the prefix_rule() entries\n"
        "# by hand — the prose .mdc rule source cannot be auto-translated into\n"
        "# Starlark command-prefix patterns. This file ships inert (every rule is\n"
        "# commented out).\n"
        "#\n"
        "# Reference: https://learn.chatgpt.com/docs/agent-configuration/rules\n"
        "\n"
        "# Example: allow read-only git commands outside the sandbox.\n"
        "# prefix_rule(\n"
        "#     pattern = [\"git status\", \"git log\"],\n"
        "#     decision = \"allow\",\n"
        "#     justification = \"Read-only git inspection commands\",\n"
        "# )\n"
    )


def write_codex_rules(base_output_dir: str) -> str:
    """
    Write the Codex .rules scaffold to .codex/rules/default.rules.

    The file is bundle-level (written once per output directory, like AGENTS.md)
    rather than per-rule, because .rules is a curated command-policy file.

    See: https://learn.chatgpt.com/docs/agent-configuration/rules

    Args:
        base_output_dir: Base output directory (e.g. copy-content-to-prj-directory)

    Returns:
        Path to the written .codex/rules/default.rules file.
    """
    codex_rules_path = os.path.join(base_output_dir, ".codex", "rules", "default.rules")
    os.makedirs(os.path.dirname(codex_rules_path), exist_ok=True)
    with open(codex_rules_path, 'w', encoding='utf-8') as f:
        f.write(build_codex_rules_scaffold())
    return codex_rules_path


def _save_text_file(content: str, output_path: str) -> None:
    """Create parent directories and write text content (UTF-8)."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)


def convert_to_cursor_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Cursor rules format.
    The source .mdc document already IS the Cursor rules format
    (.cursor/rules/*.mdc with description/globs/alwaysApply frontmatter), so
    the Cursor target passes the source through unchanged, making the
    conversion a round trip to the canonical form.

    See: https://cursor.com/docs/context/rules

    Args:
        mdc_content: Content from the MDC file

    Returns:
        The unchanged MDC source content
    """
    return mdc_content


def convert_to_kiro_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Kiro steering format.
    Kiro steering files live in .kiro/steering/*.md as plain markdown; files
    without an 'inclusion' frontmatter field are always included in context.

    See: https://kiro.dev/docs/steering

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Kiro steering files
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_qoder_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Qoder rules format.
    Qoder rules live in .qoder/rules/*.md as plain markdown files.

    See: https://docs.qoder.com/rules

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Qoder rules files
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_augment_code_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Augment Code rules format.
    Augment Code (VS Code extension) project rules live in .augment/rules/*.md
    as plain markdown files.

    See: https://docs.augmentcode.com/setup/projects/memories

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for Augment Code rules files
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_zed_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to Zed rules format.
    Zed reads a single .rules file at the project root (plain markdown,
    no frontmatter); all rules are concatenated into it.

    See: https://zed.dev/docs/ai/rules

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for the Zed .rules file
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_junie_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to JetBrains Junie guidelines format.
    Junie reads .junie/AGENTS.md at the project root (plain standard markdown,
    no frontmatter) with the highest discovery precedence; all rules are
    concatenated into it.

    See: https://junie.jetbrains.com/docs/guidelines-and-memory.html

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for the Junie guidelines file
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_trae_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to TRAE rules format.
    TRAE reads hierarchical rule files from the .trae/rules/ directory as
    plain markdown without frontmatter; each rule is its own file.

    See: https://docs.trae.ai/ide/rules

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for TRAE rule files
    """
    return convert_to_roo_instructions(mdc_content)


def convert_to_codebuddy_instructions(mdc_content: str) -> str:
    """
    Convert MDC content to CodeBuddy rules format.
    CodeBuddy (Tencent) reads CODEBUDDY.md at the project root — plain
    markdown with no frontmatter, loaded in full by both CodeBuddy IDE and
    the CodeBuddy Code CLI; all rules are concatenated into it.

    See: https://www.codebuddy.ai/docs/ide/User-guide/Rules

    Args:
        mdc_content: Content from the MDC file

    Returns:
        Content formatted for the CODEBUDDY.md file
    """
    return convert_to_roo_instructions(mdc_content)


# Per-rule file targets: (result key, directory components under the output
# root, filename suffix, content converter, flat). convert_directory inserts
# the source's relative subdirectory after the directory components unless
# 'flat' is set (some tools only discover files directly inside their rules
# directory); convert_file always uses an empty subdirectory.
_PER_RULE_TARGETS: Tuple[Tuple[str, Tuple[str, ...], str, Callable[[str], str], bool], ...] = (
    ("vscode", (".github", "instructions"), ".instructions.md", convert_to_vscode_instructions, False),
    ("cursor", (".cursor", "rules"), ".mdc", convert_to_cursor_instructions, False),
    ("roo", (".roo", "rules"), ".md", convert_to_roo_instructions, False),
    ("devin", (".devin", "rules"), ".md", convert_to_devin_instructions, False),
    ("cline", (".clinerules",), ".md", convert_to_cline_instructions, False),
    ("gemini_cli", (".gemini",), ".md", convert_to_gemini_cli_instructions, False),
    ("kilo_code_legacy", (".kilocode", "rules"), ".md", convert_to_kilo_code_instructions, True),
    ("kilo_code", (".kilo", "rules"), ".md", convert_to_kilo_code_instructions, True),
    ("antigravity", (".agent", "rules"), ".md", convert_to_antigravity_instructions, False),
    ("qwen_code", (".qwen",), ".md", convert_to_qwen_code_instructions, False),
    ("claude_code", (".claude", "rules"), ".md", convert_to_claude_code_instructions, False),
    ("kiro", (".kiro", "steering"), ".md", convert_to_kiro_instructions, False),
    ("qoder", (".qoder", "rules"), ".md", convert_to_qoder_instructions, False),
    ("trae", (".trae", "rules"), ".md", convert_to_trae_instructions, False),
    ("augment_code", (".augment", "rules"), ".md", convert_to_augment_code_instructions, True),
)

# Master-file targets: one master markdown file imports the individual rule
# files via the '@<relative-path>' syntax.
# (per-rule dir parts, master file parts, import base dir parts, master title)
_MASTER_IMPORT_TARGETS: Dict[str, Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...], str]] = {
    "gemini_cli": ((".gemini",), (".gemini", "GEMINI.md"), (".gemini",), "# Gemini CLI Rules"),
    "qwen_code": ((".qwen",), (".qwen", "QWEN.md"), (".qwen",), "# Qwen Code Rules"),
    "claude_code": ((".claude", "rules"), (".claude", "CLAUDE.md"), (".claude",), "# Claude Code Rules"),
}

# Bundle targets: every rule's body is concatenated into one file.
# (file path parts, content converter)
_BUNDLE_TARGETS: Dict[str, Tuple[Tuple[str, ...], Callable[[str], str]]] = {
    "codex": (("AGENTS.md",), convert_to_codex_instructions),
    "zed": ((".rules",), convert_to_zed_instructions),
    "junie": ((".junie", "AGENTS.md"), convert_to_junie_instructions),
    "codebuddy": (("CODEBUDDY.md",), convert_to_codebuddy_instructions),
}

# Targets that alias another target's output rather than writing a duplicate:
# - zcode shares the identical AGENTS.md written for codex (plain markdown,
#   no frontmatter; both tools discover AGENTS.md by the same directory walk).
# - visualstudio reads the same .github/instructions/*.instructions.md files
#   with 'applyTo' frontmatter that the vscode target emits.
_ALIASES: Dict[str, str] = {
    "zcode": "codex",
    "visualstudio": "vscode",
}


def _merge_master_imports(master_path: str, title: str, import_rel: str) -> None:
    """
    Merge one '@import' into a master file, preserving imports already recorded
    there (idempotent).

    Per-file conversion runs N convert_file() calls against the same output
    directory; rewriting the master file with only the current rule's import
    would leave every earlier rule unimported (Trello C7KpqFpg), so the
    existing '@'-lines are read back and the new one is appended only if
    absent. The master file is generated output — it is rewritten to the
    canonical '<title>\\n\\n@...' shape each time.

    Args:
        master_path: Path of the master file (GEMINI.md, QWEN.md, CLAUDE.md)
        title: Canonical first-line title of the master file
        import_rel: Import path relative to the master file's directory
    """
    existing_imports: List[str] = []
    if os.path.exists(master_path):
        with open(master_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("@"):
                    existing_imports.append(line)
    new_import = f"@{import_rel}"
    if new_import not in existing_imports:
        existing_imports.append(new_import)
    lines = [f"{title}\n\n"]
    lines.extend(f"{rel}\n" for rel in existing_imports)
    _save_text_file("".join(lines), master_path)


def _merge_bundle_content(bundle_path: str, content: str) -> None:
    """
    Merge one rule's content into a single-file (concatenated) target,
    preserving rules already recorded there (idempotent).

    Per-file conversion runs N convert_file() calls against the same output
    directory; rewriting the file with only the current rule's body would
    silently drop every earlier rule (Trello C7KpqFpg), so the existing
    content is read back and the new body is appended only if not already
    present (exact-match).

    Args:
        bundle_path: Path of the concatenated file (AGENTS.md, .rules, ...)
        content: The single rule's rendered content to merge in
    """
    existing = ""
    if os.path.exists(bundle_path):
        with open(bundle_path, 'r', encoding='utf-8') as f:
            existing = f.read()
    if content.strip() and content in existing:
        return  # already present — idempotent re-conversion
    if content.strip():
        merged = (existing.rstrip("\n") + "\n\n" + content) if existing.strip() else content
    else:
        merged = existing  # nothing to add; keep (or create) the file as is
    _save_text_file(merged, bundle_path)


def convert_file(input_path_str: str, output_dir_str: Optional[str] = None) -> Dict[str, str]:
    """
    Convert a single template file to all target formats.

    Args:
        input_path_str: Path to the input template file
        output_dir_str: Directory to save the output files (optional)

    Returns:
        Dict mapping each target name to its primary output path. Alias
        targets (zcode, visualstudio) point at the files of the target they
        share. Also includes 'codex_rules' (the .codex/rules/default.rules
        scaffold) and 'kilo_jsonc'.
    """
    input_path_abs = os.path.abspath(input_path_str)
    input_file_name = os.path.basename(input_path_abs)
    input_file_dir = os.path.dirname(input_path_abs)

    try:
        mdc_content = parse_mdc_file(input_path_abs)

        # Determine base output directory
        if output_dir_str:
            base_for_output = os.path.abspath(output_dir_str)
        else:
            base_for_output = input_file_dir

        input_file_base = normalize_file_base_name(os.path.splitext(input_file_name)[0])

        outputs: Dict[str, str] = {}
        master_imports: Dict[str, List[str]] = {key: [] for key in _MASTER_IMPORT_TARGETS}

        for key, dir_parts, suffix, converter, _flat in _PER_RULE_TARGETS:
            output_path = os.path.join(base_for_output, *dir_parts, input_file_base + suffix)
            _save_text_file(converter(mdc_content), output_path)
            outputs[key] = output_path

            if key in _MASTER_IMPORT_TARGETS:
                _, _, import_base_parts, _ = _MASTER_IMPORT_TARGETS[key]
                import_base = os.path.join(base_for_output, *import_base_parts)
                master_imports[key].append(os.path.relpath(output_path, import_base))

        # Gemini CLI / Qwen Code / Claude Code master files (@imports).
        # Merge into any existing master so N sequential convert_file() calls
        # accumulate imports instead of clobbering them (Trello C7KpqFpg).
        for key, imports in master_imports.items():
            _, master_parts, _, title = _MASTER_IMPORT_TARGETS[key]
            master_path = os.path.join(base_for_output, *master_parts)
            _merge_master_imports(master_path, title, imports[0])
            outputs[key] = master_path

        # Bundle files (single concatenated file per target: Codex AGENTS.md,
        # Zed .rules, Junie .junie/AGENTS.md, CodeBuddy CODEBUDDY.md).
        # Merge into any existing bundle so N sequential convert_file() calls
        # accumulate rules instead of clobbering them (Trello C7KpqFpg).
        for key, (file_parts, converter) in _BUNDLE_TARGETS.items():
            bundle_path = os.path.join(base_for_output, *file_parts)
            _merge_bundle_content(bundle_path, converter(mdc_content))
            outputs[key] = bundle_path

        # ZCode shares the identical AGENTS.md written for Codex above
        outputs["zcode"] = outputs["codex"]
        outputs["visualstudio"] = outputs["vscode"]

        # Codex .rules scaffold (bundle-level): .codex/rules/default.rules.
        # Distinct from AGENTS.md: .rules is Starlark command-policy, scaffolded for hand curation.
        # See: https://learn.chatgpt.com/docs/agent-configuration/rules
        outputs["codex_rules"] = write_codex_rules(base_for_output)

        # Write kilo.jsonc with instructions referencing the .kilo/rules/ directory
        outputs["kilo_jsonc"] = write_kilo_json(base_for_output, [outputs["kilo_code"]])

        return outputs
    except Exception as e:
        print(f"Error converting {input_path_abs}: {str(e)}")
        raise


def copy_file(input_path: str, output_dir: str, output_name: Optional[str] = None) -> str:
    """
    Copy a file from the input path to the output directory.
    
    Args:
        input_path: Path to the input file
        output_dir: Directory to save the output file
        output_name: Optional output filename to use in the destination directory

    Returns:
        Path to the copied file
    """
    # Create output directories if they don't exist
    os.makedirs(output_dir, exist_ok=True)
    
    if output_name is None:
        output_name = os.path.basename(input_path)
    output_path = os.path.join(output_dir, output_name)
    
    # Copy the file
    with open(input_path, 'rb') as source_file:
        with open(output_path, 'wb') as dest_file:
            dest_file.write(source_file.read())
            
    return output_path


def convert_directory(input_dir_str: str, output_dir_str: Optional[str] = None) -> Dict[str, List[str]]:
    """
    Convert all template files in a directory and its subdirectories.
    Input directory should contain processed template files (from Stage 1).
    Converts files to all target formats (VS Code, Cursor, Devin, Roo Code,
    Cline, Gemini, Kilo Code, Antigravity, Qwen Code, Claude Code, Codex,
    ZCode, Kiro, Zed, Junie, TRAE, Qoder, Augment Code).
    Also copies non-template files to the output directory.

    Args:
        input_dir_str: Directory containing processed template files (cooked-rules-template).
        output_dir_str: Directory to save output files.

    Returns:
        Dict mapping each target name to its list of output files. Alias
        targets (zcode, visualstudio) list the files of the target they share.
        'kilo_code_legacy' holds the legacy .kilocode/rules/ outputs, 'kilo_code'
        the current .kilo/rules/ outputs (plus kilo.jsonc). Also includes
        'codex_rules' (the .codex/rules/default.rules scaffold) and 'copied'
        (non-template pass-through files).
    """
    input_dir_abs = os.path.abspath(input_dir_str)

    results: Dict[str, List[str]] = {key: [] for key, _, _, _, _ in _PER_RULE_TARGETS}
    results.update({key: [] for key in _BUNDLE_TARGETS})
    results["codex_rules"] = []
    results["copied"] = []
    master_imports: Dict[str, List[str]] = {key: [] for key in _MASTER_IMPORT_TARGETS}
    bundle_parts: Dict[str, List[str]] = {key: [] for key in _BUNDLE_TARGETS}
    # Every rule output path written during this run, used to warn when a
    # generated filename would overwrite an earlier one (last writer wins)
    # instead of failing silently (Trello P4YQveOV).
    rule_outputs_seen: set = set()

    if not os.path.isdir(input_dir_abs):
        print(f"Info: Input directory not found at {input_dir_abs}. No files will be converted from this path.")
        return results

    # Use provided output directory or the parent of input directory
    if output_dir_str:
        base_for_output = os.path.abspath(output_dir_str)
    else:
        base_for_output = os.path.dirname(input_dir_abs)

    for root, _, files in os.walk(input_dir_abs):
        for file in files:
            input_file_path = os.path.join(root, file)

            # rel_path is relative to input_dir_abs to preserve structure in output directories
            rel_path_from_input = os.path.relpath(root, input_dir_abs)
            if rel_path_from_input == '.':
                rel_path_from_input = ''

            normalized_rel_path_from_input = normalize_relative_path(rel_path_from_input)

            # Process template files (.mdc files)
            if file.endswith(".mdc"):
                mdc_content = parse_mdc_file(input_file_path)
                input_file_base = normalize_file_base_name(os.path.splitext(os.path.basename(input_file_path))[0])

                for key, dir_parts, suffix, converter, flat in _PER_RULE_TARGETS:
                    output_subdir = os.path.join(base_for_output, *dir_parts)
                    if not flat:
                        output_subdir = os.path.join(output_subdir, normalized_rel_path_from_input)
                    # Flat targets (tools whose docs only discover files directly
                    # inside their rules directory) fold the source's relative
                    # subdirectory into the filename, so two rules named the same
                    # in different subdirectories cannot silently overwrite each
                    # other (Trello P4YQveOV).
                    rule_base = input_file_base
                    if flat and normalized_rel_path_from_input:
                        prefix = normalize_file_base_name(
                            normalized_rel_path_from_input.replace(os.sep, "__"))
                        rule_base = prefix + "__" + input_file_base
                    output_path = os.path.join(output_subdir, rule_base + suffix)
                    if output_path in rule_outputs_seen:
                        print(f"Warning: generated rule output overwrites an earlier "
                              f"output from this run (last writer wins): {output_path}")
                    rule_outputs_seen.add(output_path)
                    _save_text_file(converter(mdc_content), output_path)
                    results[key].append(output_path)

                    if key in _MASTER_IMPORT_TARGETS:
                        _, _, import_base_parts, _ = _MASTER_IMPORT_TARGETS[key]
                        import_base = os.path.join(base_for_output, *import_base_parts)
                        master_imports[key].append(os.path.relpath(output_path, import_base))

                # Collect bundle content (single concatenated file per target)
                for key, (_, converter) in _BUNDLE_TARGETS.items():
                    bundle_parts[key].append(converter(mdc_content))

            else:
                # Copy non-template files maintaining directory structure
                # base_for_output / rel_path_from_input / file
                file_output_dir_specific = os.path.join(base_for_output, normalized_rel_path_from_input)
                output_path = copy_file(
                    input_file_path,
                    file_output_dir_specific,
                    output_name=normalize_file_name(os.path.basename(input_file_path))
                )
                results["copied"].append(output_path)

    # Write Gemini CLI / Qwen Code / Claude Code master files (@imports)
    for key, imports in master_imports.items():
        _, master_parts, _, title = _MASTER_IMPORT_TARGETS[key]
        master_path = os.path.join(base_for_output, *master_parts)
        if master_path in rule_outputs_seen:
            print(f"Warning: master file overwrites a rule output from this run: {master_path}")
        rule_outputs_seen.add(master_path)
        lines = [f"{title}\n\n"]
        lines.extend(f"@{rel}\n" for rel in imports)
        _save_text_file("".join(lines), master_path)
        results[key].append(master_path)

    # Write bundle files (single concatenated file per target: Codex AGENTS.md,
    # Zed .rules, Junie .junie/AGENTS.md, CodeBuddy CODEBUDDY.md)
    for key, (file_parts, _) in _BUNDLE_TARGETS.items():
        bundle_path = os.path.join(base_for_output, *file_parts)
        if bundle_path in rule_outputs_seen:
            print(f"Warning: bundle file overwrites a rule output from this run: {bundle_path}")
        rule_outputs_seen.add(bundle_path)
        _save_text_file("\n\n".join(bundle_parts[key]), bundle_path)
        results[key].append(bundle_path)

    # ZCode shares the identical AGENTS.md written for Codex above (plain markdown,
    # no frontmatter), so reference the same path rather than writing a duplicate.
    # See: https://zcode.z.ai/en/docs/agents
    results["zcode"] = list(results["codex"])
    # Visual Studio reads the same .github/instructions/*.instructions.md files
    # (with applyTo frontmatter) that the VS Code target emits.
    results["visualstudio"] = list(results["vscode"])

    # Codex .rules scaffold (bundle-level, once per output dir): .codex/rules/default.rules.
    # Distinct from AGENTS.md: .rules is Starlark command-policy, scaffolded for hand curation.
    # See: https://learn.chatgpt.com/docs/agent-configuration/rules
    results["codex_rules"].append(write_codex_rules(base_for_output))

    # Write Kilo Code kilo.jsonc with instructions referencing rules directory
    if results["kilo_code"]:
        results["kilo_code"].append(write_kilo_json(base_for_output, results["kilo_code"]))

    return results