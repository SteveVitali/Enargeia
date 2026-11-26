set -eu
source "$(dirname "$0")/env.sh"
npm --prefix frontend ci --offline --ignore-scripts --no-audit --no-fund
python3 - <<'PY'
import json
from pathlib import Path
r=json.loads(Path('frontend/node_modules/playwright-core/browsers.json').read_bytes())
row=next(b for b in r['browsers'] if b['name']=='chromium-headless-shell')
print(row)
assert row['revision']=='1248' and row['browserVersion']=='156.0.8078.4'
PY
make lint
uv run --frozen python docs/build/planning/v09/admin01a-split/check_accounts.py
npm --prefix frontend run test:unit
make test-browser
