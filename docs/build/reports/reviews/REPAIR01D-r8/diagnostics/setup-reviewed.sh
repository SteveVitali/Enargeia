set -eu
c="$(pwd -P)"
repo=/Users/stevenvitali/Enargeia
envdir="$c/diagnostics/detached"
wt="$envdir/worktree"
export PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"
test "$(node -v)" = v26.13.0
test "$(npm -v)" = 11.20.0
git -C "$repo" -c advice.detachedHead=false worktree add --quiet --detach "$wt" be1034e3d4b8abfd248e106b39a8ada2aa72c423
cd "$wt"
test "$(git rev-parse HEAD)" = be1034e3d4b8abfd248e106b39a8ada2aa72c423
test -z "$(git status --porcelain)"
export UV_PROJECT_ENVIRONMENT="$wt/.venv" UV_OFFLINE=1
uv sync --locked --offline
uv run --frozen python -c 'import engine;from pathlib import Path;print(engine.__file__);assert Path(engine.__file__).resolve()==Path("engine/__init__.py").resolve()'
cd frontend
npm ci --offline --no-audit --no-fund
node --input-type=module -e 'import {chromium} from "@playwright/test";console.log(chromium.executablePath())'
