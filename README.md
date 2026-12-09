# envcheck

A fast, zero-dependency project and environment health check CLI for developers. Works across Chromebook Linux (Crostini), Linux, macOS, and Windows.

## What It Checks
- CLI Tools: Verifies git, python3, node, and npm in PATH
- .env vs .env.example: Flags missing .env files, missing keys, or empty values
- .gitignore Hygiene: Checks whether .env and common build or dependency folders are ignored
- Large Files and Secrets: Warns on oversized files and scans for obvious hardcoded secret patterns

## Quick Start
python3 envcheck.py
python3 envcheck.py /path/to/your/project --max-mb 5

## License
MIT
