set -eu
c="$(pwd -P)"
wt="$c/diagnostics/detached/worktree"
cd "$wt"
export UV_PROJECT_ENVIRONMENT="$wt/.venv" UV_OFFLINE=1
export PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"
test "$(node -v)" = v26.13.0
test "$(npm -v)" = 11.20.0
test "$(git rev-parse HEAD)" = be1034e3d4b8abfd248e106b39a8ada2aa72c423
case "$1" in
  lint) make lint;;
  node) npm --prefix frontend run test:unit;;
  chromium) make test-browser;;
esac
