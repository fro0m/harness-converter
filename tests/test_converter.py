#!/usr/bin/env python3
"""
Test script to demonstrate how to use the converter programmatically.
"""
import os
import sys

# Make the converter importable when run from a plain checkout (no install)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))

from harness_converter.converter import convert_file, convert_directory


def main():
    """Run a simple test of the converter."""
    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Path to the sample MDC file (test fixtures live alongside this script)
    sample_file = os.path.join(script_dir, 'test-mdc-files', 'test_1.mdc')
    
    if not os.path.exists(sample_file):
        print(f"Error: Sample file {sample_file} not found.")
        sys.exit(1)
    
    print("Converting single file...")
    outputs = convert_file(sample_file)
    print(f"Converted {sample_file}:")
    for target in sorted(outputs):
        print(f"  - {target}: {outputs[target]}")
    
    # Create a test directory with multiple MDC files
    test_project_dir = os.path.join(script_dir, 'test_project_programmatic')
    test_dir = os.path.join(test_project_dir, '.cursor', 'rules')
    os.makedirs(test_dir, exist_ok=True)
    
    # Create a few test MDC files
    for i in range(1, 4):
        test_file = os.path.join(test_dir, f'test_{i}.mdc')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(f'''{{
  "name": "Test Rule {i}",
  "description": "This is test rule {i}",
  "rules": [
    {{
      "pattern": "test pattern {i}",
      "message": "Test message {i}"
    }}
  ],
  "content": "This is test content {i}."
}}''')
    
    # Create a subdirectory with more MDC files
    sub_dir = os.path.join(test_dir, 'subdir')
    os.makedirs(sub_dir, exist_ok=True)
    
    for i in range(1, 3):
        test_file = os.path.join(sub_dir, f'subtest_{i}.mdc')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(f'''{{
  "name": "Subdir Test Rule {i}",
  "description": "This is subdir test rule {i}",
  "rules": [
    {{
      "pattern": "subdir test pattern {i}",
      "message": "Subdir test message {i}"
    }}
  ],
  "content": "This is subdir test content {i}."
}}''')
    
    print("\nConverting directory...")
    output_dir = os.path.join(script_dir, 'output_test_programmatic') # Generated; gitignored under tests/
    os.makedirs(output_dir, exist_ok=True) # Ensure output_dir exists

    converted = convert_directory(test_project_dir, output_dir)

    total_processed = sum(len(paths) for paths in converted.values())
    print(f"Processed {total_processed} files to {output_dir}:")
    for target in sorted(converted):
        paths = converted[target]
        if paths:
            print(f"  {target} ({len(paths)} file(s)):")
            for file_path in paths:
                print(f"    - {file_path}")


if __name__ == "__main__":
    main()
