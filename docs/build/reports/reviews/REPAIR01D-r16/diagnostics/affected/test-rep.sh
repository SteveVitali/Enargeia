set -eu
source "$(dirname "$0")/env.sh"
uv run --frozen python "$d/representations.py"
