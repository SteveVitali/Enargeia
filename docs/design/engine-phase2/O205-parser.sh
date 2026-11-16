#!/bin/bash
spec_req_ids() {   # $1 = spec file, $2 = req_id_pattern → literal + expanded ids, one per line
  local ell ndash mid fam_re
  ell="$(printf '\342\200\246')"; ndash="$(printf '\342\200\223')"; mid="$(printf '\302\267')"
  fam_re="$(printf '%s' "$2" | sed -E 's/-\[0-9\]\+$//')"
  [ "$fam_re" = "$2" ] && fam_re=""      # pattern does not end in -[0-9]+: only form (a)/(b) apply
  LC_ALL=C sed "s/$ell/../g; s/$ndash/../g; s/$mid/ | /g" "$1" 2>/dev/null \
    | LC_ALL=C awk -v ID="$2" -v FAM="$fam_re" '
      function emit_range(pre, a, b,   i) { if (a <= b && b - a <= 500) for (i = a; i <= b; i++) print pre i }
      function prefix(id) { sub(/[0-9]+$/, "", id); return id }
      function num(id) { match(id, /[0-9]+$/); return substr(id, RSTART, RLENGTH) + 0 }
      {
        line = $0
        # literal ids, ranges (a) and continuations (b), left to right
        cur = ""; rest = line
        while (match(rest, ID)) {
          tok = substr(rest, RSTART, RLENGTH); print tok; cur = prefix(tok)
          after = substr(rest, RSTART + RLENGTH)
          if (match(after, "^[ ]?\\.\\.[ ]?(" ID ")")) {                      # REQ-X-1..REQ-X-20
            hi = substr(after, RSTART, RLENGTH); sub(/^[ ]?\.\.[ ]?/, "", hi)
            if (prefix(hi) == cur) emit_range(cur, num(tok), num(hi))
          } else if (match(after, /^[ ]?\.\.[ ]?[0-9]+/)) {                  # REQ-X-1..20
            hi = substr(after, RSTART, RLENGTH); gsub(/[^0-9]/, "", hi); emit_range(cur, num(tok), hi + 0)
          }
          rest = after
          # continuations: " | -N" tokens up to the next literal id
          seg = rest; if (match(seg, ID)) seg = substr(seg, 1, RSTART - 1)
          while (match(seg, /[|][ ]*-[0-9]+/)) { c = substr(seg, RSTART, RLENGTH); gsub(/[^0-9]/, "", c); print cur c; seg = substr(seg, RSTART + RLENGTH) }
        }
        # (c) numbered list under a family requirements line
        if (FAM != "") {
          if (line ~ /[Rr]equirements/ && match(line, "[`(]" FAM "[`,)]")) {
            f = substr(line, RSTART + 1, RLENGTH - 2); fam = f "-"; short = f; sub(/^.*-/, "", short); next
          }
          if (fam != "") {
            if (line ~ /^[0-9]+\.[ \t]/) { n = line; sub(/\..*$/, "", n); print fam n; next }
            if (match(line, /^[-*][ \t]+\*\*[A-Z][A-Z0-9-]*-[0-9]+:?\*\*/)) {
              lab = substr(line, RSTART, RLENGTH); gsub(/^[-* \t]+|[*:]+$/, "", lab); gsub(/\*/, "", lab)
              lp = lab; sub(/-[0-9]+$/, "", lp); sub(/^.*-/, "", lp)
              if (lp == short) { print fam num(lab) }
              next
            }
            if (line ~ /^[ \t]*$/ || line ~ /^[ \t]/ || line ~ /^[-*][ \t]/) next
            fam = ""
          }
        }
      }' | sort -u
}
spec_req_ids "$1" "$2"
