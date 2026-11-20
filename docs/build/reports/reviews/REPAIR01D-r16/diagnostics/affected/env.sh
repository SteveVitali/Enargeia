set -eu
d="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
wt="$d/wt"
export UV_PROJECT_ENVIRONMENT="$wt/.venv" TMPDIR="$d/tmp" PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"
[ "$(node -v)" = v26.13.0 ] && [ "$(npm -v)" = 11.20.0 ] || exit 1
cd "$wt"
