set -eu
export PATH="$HOME/.nvm/versions/node/v26.13.0/bin:$PATH"
test "$(node -v)" = v26.13.0
test "$(npm -v)" = 11.20.0
node browser-peer.mjs
