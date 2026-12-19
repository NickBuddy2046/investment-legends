#!/usr/bin/env sh
set -eu
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
command -v python3 >/dev/null 2>&1 || { echo 'Python 3.9+ required; see START-HERE.md'; exit 1; }
exec python3 "$HERE/install.py" --interactive "$@"
