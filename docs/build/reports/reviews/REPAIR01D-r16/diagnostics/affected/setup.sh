set -eu
d="$(cd "$(dirname "$0")" && pwd -P)"
git worktree add --quiet --detach "$d/wt" e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd >"$d/worktree-add.log" 2>&1
source "$d/env.sh"
test "$(pwd -P)" = "$wt"
test -z "$(git status --porcelain)"
uv sync --locked --offline
uv run --frozen python -c 'import engine; print(engine.__file__)'
cd frontend && npm ci --offline --no-audit --no-fund
