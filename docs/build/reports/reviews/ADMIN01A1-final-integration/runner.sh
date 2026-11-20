#!/bin/bash
set -eu
case_root=/private/tmp/enargeia-admin01a1-final-integration-20261120T112408Z
run_root=$case_root/diagnostics/integration
mkdir -p "$run_root/tmp"
export TMPDIR="$run_root/tmp"
export PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
while ! python3 -c 'import shutil,sys; sys.exit(shutil.disk_usage(sys.argv[1]).free < 4000000001)' "$run_root"; do sleep 20; done
exec python3 "$HOME/.codex/scripts/resource-guard.py" --root "$run_root" --max-bytes 2147483648 --min-free 4000000001 -- "$@"
