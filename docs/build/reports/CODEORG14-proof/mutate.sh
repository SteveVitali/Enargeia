#!/bin/bash
# usage: mutate.sh <name> <file-rel-to-frontend> <python-replace-old> <python-replace-new> <grep>
S=/Users/stevenvitali/Enargeia-wt/codeorg14-scratch; W=/Users/stevenvitali/Enargeia-wt/codeorg14
name=$1; file=$2; old=$3; new=$4; grep=$5
cd $S/mut/frontend
cp $W/frontend/$file $file
python3 - "$file" "$old" "$new" <<'PY'
import sys; p,a,b=sys.argv[1:]; s=open(p).read(); assert s.count(a)==1, ("not unique", a); open(p,"w").write(s.replace(a,b))
PY
[ $? -ne 0 ] && { echo "$name: MUTATION NOT APPLIED"; exit 2; }
out=$(PATH=/Users/stevenvitali/.nvm/versions/node/v26.13.0/bin:$PATH npx --no-install playwright test -g "$grep" 2>&1)
if echo "$out" | grep -q " failed"; then echo "$name: control FAILS on seeded defect ($(echo "$out" | grep -E ' failed| passed' | tr '\n' ' '))"; else echo "$name: control PASSES (not removal-sensitive!) $(echo "$out" | tail -2 | tr '\n' ' ')"; fi
cp $W/frontend/$file $file
