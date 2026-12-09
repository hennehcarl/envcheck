#!/usr/bin/env python3
"""envcheck - Zero-dependency project & environment health check CLI."""

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

VERSION = "0.3.0"

REQUIRED_TOOLS = ["git", "python3", "node", "npm"]

SECRET_PATTERNS = [
    (r"sk-[A-Za-z0-9]{20,}", "OpenAI-style API key"),
    (r"ghp_[A-Za-z0-9]{36}", "GitHub personal access token"),
    (r"AKIA[0-9A-Z]{16}", "AWS access key ID"),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "Private key block"),
    (r"(?i)(api_key|secret_key|password|token)\s*=\s*['\"][^'\"]{8,}['\"]", "Hardcoded credential assignment"),
]

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


class Styler:
    def __init__(self, enabled: bool):
        self.enabled = enabled

    def wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self.wrap("1", text)

    def green(self, text: str) -> str:
        return self.wrap("32", text)

    def yellow(self, text: str) -> str:
        return self.wrap("33", text)

    def red(self, text: str) -> str:
        return self.wrap("31", text)


def parse_env_keys(filepath: Path) -> dict[str, str]:
    entries = {}
    for line in filepath.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, val = stripped.partition("=")
        entries[key.strip()] = val.strip().strip("'\"")
    return entries


def check_tools(results: list[dict]) -> None:
    for tool in REQUIRED_TOOLS:
        path = shutil.which(tool)
        if path:
            results.append({"status": "PASS", "check": "tool", "message": f"Tool available: {tool} ({path})"})
        else:
            results.append({"status": "WARN", "check": "tool", "message": f"Tool missing from PATH: {tool}"})


def check_env_files(root: Path, results: list[dict]) -> None:
    env_file = root / ".env"
    example_file = root / ".env.example"

    if not env_file.exists() and not example_file.exists():
        results.append({"status": "WARN", "check": "env", "message": "No .env or .env.example found in project root"})
        return

    if example_file.exists() and not env_file.exists():
        results.append({"status": "FAIL", "check": "env", "message": ".env.example exists, but .env is missing"})
        return

    if env_file.exists():
        env_data = parse_env_keys(env_file)
        empty_keys = [k for k, v in env_data.items() if not v]
        if empty_keys:
            results.append({"status": "WARN", "check": "env", "message": f"Empty values in .env: {', '.join(empty_keys)}"})
        else:
            results.append({"status": "PASS", "check": "env", "message": f".env loaded ({len(env_data)} variable(s) set)"})

        if example_file.exists():
            example_data = parse_env_keys(example_file)
            missing = [k for k in example_data if k not in env_data]
            if missing:
                results.append({"status": "FAIL", "check": "env", "message": f"Missing keys from .env (from .env.example): {', '.join(missing)}"})
            else:
                results.append({"status": "PASS", "check": "env", "message": "All .env.example keys present in .env"})


def check_gitignore(root: Path, results: list[dict]) -> None:
    gitignore = root / ".gitignore"
    if not gitignore.exists():
        results.append({"status": "WARN", "check": "gitignore", "message": "No .gitignore file found in project root"})
        return

    lines = [line.strip() for line in gitignore.read_text(encoding="utf-8", errors="ignore").splitlines()]
    if any(line in {".env", "*.env", ".env*"} for line in lines):
        results.append({"status": "PASS", "check": "gitignore", "message": ".env is covered by .gitignore"})
    elif (root / ".env").exists():
        results.append({"status": "FAIL", "check": "gitignore", "message": ".env exists but is NOT listed in .gitignore"})
    else:
        results.append({"status": "WARN", "check": "gitignore", "message": ".env is not listed in .gitignore"})


def check_files(root: Path, max_mb: float, results: list[dict]) -> None:
    max_bytes = max_mb * 1024 * 1024
    large_files = []
    secret_hits = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root)
            try:
                size = fpath.stat().st_size
            except OSError:
                continue

            if size >= max_bytes:
                large_files.append(f"{rel} ({size / (1024 * 1024):.1f} MB)")

            if fname.startswith(".env") or size > 1024 * 1024:
                continue

            try:
                content = fpath.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue

            for pattern, label in SECRET_PATTERNS:
                if re.search(pattern, content):
                    secret_hits.append(f"{rel} ({label})")
                    break

    if large_files:
        results.append({"status": "WARN", "check": "size", "message": f"Large files >= {max_mb} MB: {', '.join(large_files)}"})
    else:
        results.append({"status": "PASS", "check": "size", "message": f"No files >= {max_mb} MB found"})

    if secret_hits:
        results.append({"status": "FAIL", "check": "secrets", "message": f"Potential secrets found: {', '.join(secret_hits)}"})
    else:
        results.append({"status": "PASS", "check": "secrets", "message": "No obvious hardcoded secret patterns detected"})


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-dependency project & environment health check CLI.")
    parser.add_argument("path", nargs="?", default=".", help="Target project directory (default: current folder)")
    parser.add_argument("--max-mb", type=float, default=10.0, help="Warn on files at or above this size in MB (default: 10.0)")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color output")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output report as JSON for CI/scripts")
    parser.add_argument("--version", action="version", version=f"envcheck {VERSION}")
    args = parser.parse_args()

    root = Path(args.path).resolve()
    if not root.is_dir():
        if args.as_json:
            print(json.dumps({"error": f"Directory not found: {root}"}, indent=2))
        else:
            print(f"Error: Directory not found: {root}", file=sys.stderr)
        return 2

    results: list[dict] = []
    check_tools(results)
    check_env_files(root, results)
    check_gitignore(root, results)
    check_files(root, args.max_mb, results)

    fails = sum(1 for r in results if r["status"] == "FAIL")
    warns = sum(1 for r in results if r["status"] == "WARN")

    if args.as_json:
        payload = {
            "version": VERSION,
            "project": root.name,
            "path": str(root),
            "summary": {"fails": fails, "warnings": warns, "passed": len(results) - fails - warns},
            "checks": results,
        }
        print(json.dumps(payload, indent=2))
        return 1 if fails > 0 else 0

    use_color = not args.no_color and sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    style = Styler(use_color)

    print(f"\n{style.bold(f'=== envcheck report: {root.name} ===')}")
    for item in results:
        status = item["status"]
        if status == "PASS":
            tag = style.green("[PASS]")
        elif status == "WARN":
            tag = style.yellow("[WARN]")
        else:
            tag = style.red("[FAIL]")
        print(f"  {tag} {item['message']}")

    print(f"\n{style.bold('Summary:')} {fails} fail(s), {warns} warning(s)\n")
    return 1 if fails > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
