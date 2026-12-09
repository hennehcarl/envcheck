#!/usr/bin/env python3
"""
envcheck v0.2 — Project & Environment Doctor for Developers
Zero external dependencies. Cross-platform (Windows, Linux/Chromebook, macOS).
"""

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
TOOLS_TO_CHECK = ["git", "python3", "node", "npm"]
SECRET_PATTERNS = [
    re.compile(r"(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{16,}['\"]", re.I),
    re.compile(r"\b(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"),
]

ANSI = {
    "PASS": "\033[32m",   # Green
    "WARN": "\033[33m",   # Yellow
    "FAIL": "\033[31m",   # Red
    "BOLD": "\033[1m",
    "DIM": "\033[2m",
    "RESET": "\033[0m",
}


def colorize(text: str, code: str, enabled: bool) -> str:
    if not enabled:
        return text
    return f"{ANSI.get(code, '')}{text}{ANSI['RESET']}"


def parse_env_keys(path: Path) -> dict[str, str]:
    keys = {}
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        keys[k.strip()] = v.strip().strip("'\"")
    return keys


def check_tools(results: list[tuple[str, str]]):
    for tool in TOOLS_TO_CHECK:
        found = shutil.which(tool)
        if found:
            results.append(("PASS", f"Tool available: {tool} ({found})"))
        else:
            results.append(("WARN", f"Tool not found: {tool}"))


def check_env_files(target: Path, results: list[tuple[str, str]]):
    env_path = target / ".env"
    example_path = target / ".env.example"

    if not example_path.exists() and not env_path.exists():
        results.append(("WARN", "No .env or .env.example found in project root"))
        return

    if example_path.exists() and not env_path.exists():
        results.append(("FAIL", ".env.example exists, but .env is missing"))
        return

    if env_path.exists():
        env_map = parse_env_keys(env_path)
        empty_keys = [k for k, v in env_map.items() if v == ""]
        if empty_keys:
            results.append(("WARN", f".env has empty values for: {', '.join(empty_keys)}"))
        else:
            results.append(("PASS", f".env present ({len(env_map)} keys set)"))

        if example_path.exists():
            ex_map = parse_env_keys(example_path)
            missing = [k for k in ex_map if k not in env_map]
            if missing:
                results.append(("FAIL", f"Missing keys from .env (from .env.example): {', '.join(missing)}"))
            else:
                results.append(("PASS", "All .env.example keys are present in .env"))


def check_gitignore(target: Path, results: list[tuple[str, str]]):
    gitignore_path = target / ".gitignore"
    has_env = (target / ".env").exists()
    present_ignore_dirs = [d for d in ("node_modules", "__pycache__", ".venv", "venv", "dist", "build") if (target / d).exists()]

    if not (has_env or present_ignore_dirs or (target / ".git").exists()):
        return

    if not gitignore_path.exists():
        if has_env or present_ignore_dirs:
            results.append(("FAIL", "Missing .gitignore while sensitive/build artifacts exist"))
        else:
            results.append(("WARN", "Git repo detected without a .gitignore file"))
        return

    content = gitignore_path.read_text(encoding="utf-8", errors="ignore")
    if has_env and ".env" not in content:
        results.append(("FAIL", ".env exists, but '.env' is not listed in .gitignore"))
    elif has_env:
        results.append(("PASS", ".env is covered by .gitignore"))

    uncovered = [d for d in present_ignore_dirs if d not in content]
    if uncovered:
        results.append(("WARN", f"Directories present but not in .gitignore: {', '.join(uncovered)}"))


def check_large_files_and_secrets(target: Path, max_mb: float, results: list[tuple[str, str]]):
    large_files = []
    secret_hits = []
    limit_bytes = int(max_mb * 1024 * 1024)

    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fname in files:
            if fname == ".env":
                continue
            fpath = Path(root) / fname
            rel = str(fpath.relative_to(target))
            try:
                size = fpath.stat().st_size
            except OSError:
                continue

            if size >= limit_bytes:
                large_files.append(f"{rel} ({size / (1024 * 1024):.1f} MB)")

            if size <= 1_000_000:
                content = fpath.read_text(encoding="utf-8", errors="ignore")
                for pat in SECRET_PATTERNS:
                    if pat.search(content):
                        secret_hits.append(rel)
                        break

    if large_files:
        results.append(("WARN", f"Large files (>= {max_mb} MB): {', '.join(large_files[:5])}"))
    else:
        results.append(("PASS", f"No files >= {max_mb} MB found"))

    if secret_hits:
        results.append(("FAIL", f"Potential hardcoded secret pattern in: {', '.join(secret_hits[:5])}"))
    else:
        results.append(("PASS", "No obvious hardcoded secret patterns detected"))


def main():
    parser = argparse.ArgumentParser(prog="envcheck", description="Quick project & environment health check")
    parser.add_argument("path", nargs="?", default=".", help="Target project directory (default: current folder)")
    parser.add_argument("--max-mb", type=float, default=10.0, help="Flag files at or above this size in MB (default: 10)")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color output")
    args = parser.parse_args()

    use_color = (not args.no_color) and sys.stdout.isatty()
    target = Path(args.path).resolve()
    if not target.exists() or not target.is_dir():
        print(f"{colorize('[FAIL]', 'FAIL', use_color)} Target directory does not exist: {target}")
        sys.exit(2)

    results: list[tuple[str, str]] = []
    check_tools(results)
    check_env_files(target, results)
    check_gitignore(target, results)
    check_large_files_and_secrets(target, args.max_mb, results)

    header = colorize(f"=== envcheck report: {target.name} ===", "BOLD", use_color)
    print(f"\n{header}")
    for status, msg in results:
        tag = colorize(f"[{status}]", status, use_color)
        print(f"  {tag} {msg}")

    fails = sum(1 for s, _ in results if s == "FAIL")
    warns = sum(1 for s, _ in results if s == "WARN")
    print(f"\nSummary: {fails} fail(s), {warns} warning(s)\n")
    sys.exit(1 if fails > 0 else 0)


if __name__ == "__main__":
    main()
