#!/usr/bin/env bash
# Runs a repo hook script with the project's Python on any OS.
# Prefers the venv interpreter (Windows or POSIX layout) so tools installed
# beside it, like ast-grep, are found; falls back to the system Python, which
# is enough because the hook scripts use only the standard library.
# Usage: bash scripts/hook_python.sh scripts/<hook>.py [args...]
script="$1"; shift
root="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
for py in "$root/.venv/Scripts/python.exe" "$root/.venv/bin/python"; do
  [ -x "$py" ] && exec "$py" "$root/$script" "$@"
done
for py in python3 python; do
  command -v "$py" >/dev/null 2>&1 && exec "$py" "$root/$script" "$@"
done
echo "hook_python.sh: no Python interpreter found" >&2
exit 1
