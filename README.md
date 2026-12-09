# envcheck

A fast, zero-dependency project and environment health check CLI for developers. Works across Linux, Chromebook (Crostini), macOS, and Windows.

## Why envcheck?

Before pushing code or onboarding onto a repository, `envcheck` catches common setup and security issues in one second:

- **CLI Tools:** Verifies `git`, `python3`, `node`, and `npm` in `PATH`
- **`.env` vs `.env.example`:** Flags missing `.env` files, missing keys, or empty values
- **`.gitignore` Hygiene:** Checks whether `.env` and common build/dependency folders are ignored
- **Large Files & Secrets:** Warns on oversized files and scans for obvious hardcoded secret patterns

## Sample Output

    $ python3 envcheck.py ./my-app

    === envcheck report: my-app ===
      [PASS] Tool available: git (/usr/bin/git)
      [PASS] Tool available: python3 (/usr/bin/python3)
      [PASS] Tool available: node (/usr/bin/node)
      [PASS] Tool available: npm (/usr/bin/npm)
      [FAIL] Missing keys from .env (from .env.example): STRIPE_SECRET_KEY
      [PASS] .env is covered by .gitignore
      [PASS] No files >= 10.0 MB found
      [PASS] No obvious hardcoded secret patterns detected

    Summary: 1 fail(s), 0 warning(s)

## Quick Start

No `pip` packages or virtual environments needed—just Python 3:

    git clone https://github.com/hennehcarl/envcheck.git
    cd envcheck
    python3 envcheck.py /path/to/your/project

### Options

| Flag | Description | Default |
| :--- | :--- | :--- |
| `path` | Target project directory | `.` (current folder) |
| `--max-mb` | Flag files at or above this size in MB | `10.0` |
| `--no-color` | Disable ANSI color output | Auto-detected |
| `--json` | Output structured JSON for CI and scripts | `false` |
| `--version` | Show CLI version | - |

## Exit Codes

- `0` — All checks passed (warnings allowed)
- `1` — One or more `[FAIL]` checks detected (useful for pre-commit hooks or CI)
- `2` — Target directory does not exist

## License

MIT
