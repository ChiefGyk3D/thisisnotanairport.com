#!/usr/bin/env bash
# Usage: scripts/check-site-artifact.sh <site-dir> [expected-headers-file]
#
# Validates the static site directory before it is packaged or published to
# Cloudflare Pages:
#   - regular files and directories only (no symlinks, FIFOs, sockets, devices)
#   - no Cloudflare Pages code or routing files (_worker.js, _worker*,
#     root functions/, _routes.json, _redirects)
#   - no project docs or repo files inside the web root (ANTIGRAVITY.md,
#     README.md, *.md, LICENSE, *.py, *.sh, dotfiles, unlisted extensions)
#   - no scripts, event handlers, or javascript: URLs inside SVG files
#   - exact byte-for-byte match between <site-dir>/_headers and the expected
#     headers file, which must be a single /* block with no removal directives
#     and carry nosniff, no-referrer, and an exact strict Content-Security-Policy
#   - all required static assets (including root 404.html) present and non-empty
#
# Prints one workflow-safe error line per finding; exits 1 on any finding,
# 2 on bad usage.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 ]]; then
    echo "usage: check-site-artifact.sh <site-dir> [expected-headers-file]" >&2
    exit 2
fi

dir="${1%/}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
expected_headers="${2:-$root/public/_headers}"

if [[ -L "$dir" || ! -d "$dir" ]]; then
    echo "check-site-artifact: not a regular directory: $dir" >&2
    exit 2
fi
if [[ -L "$expected_headers" || ! -f "$expected_headers" ]]; then
    echo "check-site-artifact: expected headers file not found or is a symlink: $expected_headers" >&2
    exit 2
fi

escape_workflow_cmd() {
    RAW_VAL="$1" LC_ALL=C awk 'BEGIN {
        for (i = 1; i < 256; i++) ord[sprintf("%c", i)] = i
        s = ENVIRON["RAW_VAL"]
        out = ""
        n = length(s)
        for (i = 1; i <= n; i++) {
            c = substr(s, i, 1)
            code = ord[c]
            if (c == "%") {
                out = out "%25"
            } else if (code == 13) {
                out = out "%0D"
            } else if (code == 10) {
                out = out "%0A"
            } else if (code < 32 || code == 127) {
                out = out sprintf("%%%02X", code)
            } else {
                out = out c
            }
        }
        printf "%s", out
    }'
}

findings=0
report() {
    local code_esc msg_esc
    code_esc="$(escape_workflow_cmd "$1")"
    msg_esc="$(escape_workflow_cmd "$2")"
    printf '::error title=Site artifact::[%s] %s\n' "$code_esc" "$msg_esc"
    findings=$((findings + 1))
}

# 1. Reserved Cloudflare Pages code and routing names (any depth, any type).
while IFS= read -r -d '' p; do
    report reserved-name "${p#"$dir"/}"
done < <(find "$dir" -iname '_worker*' -print0 | sort -z)

while IFS= read -r -d '' p; do
    report reserved-name "${p#"$dir"/}"
done < <(find "$dir" -mindepth 1 -maxdepth 1 -iname 'functions' -print0 | sort -z)

while IFS= read -r -d '' p; do
    report reserved-name "${p#"$dir"/}"
done < <(find "$dir" \( -iname '_routes.json' -o -iname '_redirects' \) -print0 | sort -z)

# 2. Symlinks and non-regular special files anywhere in the artifact.
while IFS= read -r -d '' p; do
    report symlink "${p#"$dir"/}"
done < <(find "$dir" -type l -print0 | sort -z)

while IFS= read -r -d '' p; do
    report special-file "${p#"$dir"/}"
done < <(find "$dir" ! -type f ! -type d ! -type l -print0 | sort -z)

# 3. _headers presence, exact match, and policy structure.
headers_policy_ok() {
    awk '
        { sub(/\r$/, "") }
        /^[ \t]*$/ || /^[ \t]*#/ { next }
        /^[^ \t]/ {
            blocks++
            if (blocks != 1 || $0 != "/*") bad = 1
            next
        }
        {
            line = $0; sub(/^[ \t]+/, "", line); sub(/[ \t]+$/, "", line)
            if (blocks != 1 || substr(line, 1, 1) == "!") bad = 1
        }
        END { exit (blocks != 1 || bad) }
    ' "$1"
}

header_exact_once() {
    local file="$1" name="$2" expected="$3"
    awk -v want_name="$name" -v want_val="$expected" '
        { sub(/\r$/, "") }
        index($0, ":") {
            k = tolower(substr($0, 1, index($0, ":") - 1))
            gsub(/^[ \t]+|[ \t]+$/, "", k)
            if (k == want_name) {
                n++
                v = substr($0, index($0, ":") + 1)
                gsub(/^[ \t]+|[ \t]+$/, "", v)
                if (tolower(v) != want_val) bad = 1
            }
        }
        END { exit (n != 1 || bad) }
    ' "$file"
}

# Require an exact allowlist of CSP directives (no extra source directives).
headers_csp_ok() {
    awk '
        { sub(/\r$/, "") }
        index($0, ":") {
            k = tolower(substr($0, 1, index($0, ":") - 1))
            gsub(/^[ \t]+|[ \t]+$/, "", k)
            if (k == "content-security-policy") {
                csp_count++
                val = substr($0, index($0, ":") + 1)
                gsub(/^[ \t]+|[ \t]+$/, "", val)
                if (tolower(val) ~ /unsafe-inline|unsafe-eval/) bad = 1
                n = split(val, d, ";")
                df = 0; fa = 0; os = 0; bu = 0
                for (i = 1; i <= n; i++) {
                    gsub(/^[ \t]+|[ \t]+$/, "", d[i])
                    if (d[i] == "") continue
                    dname = tolower(d[i]); sub(/[ \t].*/, "", dname)
                    dval = d[i]; sub(/^[^ \t]+[ \t]*/, "", dval)
                    if (dname == "default-src") {
                        df++
                        if (dval != "'"'"'self'"'"'") bad = 1
                    } else if (dname == "frame-ancestors") {
                        fa++
                        if (dval != "'"'"'none'"'"'") bad = 1
                    } else if (dname == "object-src") {
                        os++
                        if (dval != "'"'"'none'"'"'") bad = 1
                    } else if (dname == "base-uri") {
                        bu++
                        if (dval != "'"'"'none'"'"'") bad = 1
                    } else {
                        bad = 1
                    }
                }
                if (df != 1 || fa != 1 || os != 1 || bu != 1) bad = 1
            }
        }
        END { exit (csp_count != 1 || bad) }
    ' "$1"
}

if [[ ! -f "$dir/_headers" || -L "$dir/_headers" ]]; then
    report headers-missing "_headers"
elif ! cmp -s "$dir/_headers" "$expected_headers"; then
    report headers-differ "_headers differs from expected headers file"
fi

if ! headers_policy_ok "$expected_headers"; then
    report headers-structure "expected _headers must be a single /* block with no removal directives"
fi
if ! header_exact_once "$expected_headers" "x-content-type-options" "nosniff"; then
    report headers-nosniff "expected _headers must carry X-Content-Type-Options: nosniff exactly once"
fi
if ! header_exact_once "$expected_headers" "referrer-policy" "no-referrer"; then
    report headers-referrer "expected _headers must carry Referrer-Policy: no-referrer exactly once"
fi
if ! headers_csp_ok "$expected_headers"; then
    report headers-csp "expected _headers must carry only the four strict Content-Security-Policy directives"
fi

# 4. File allowlist, project doc leak check, and SVG hygiene.
file_allowed() {
    local rel="$1" base ext
    if [[ "$rel" == "_headers" ]]; then
        return 0
    fi
    # Reject dotfiles or files inside dot-directories.
    if [[ "/$rel" == */.* ]]; then
        return 1
    fi
    base="${rel##*/}"
    [[ "$base" == *.* && "$base" != *. ]] || return 1
    ext="${base##*.}"
    ext="${ext,,}"
    case "$ext" in
        html | css | js | svg | png | jpg | jpeg | gif | webp | avif | ico | ttf | woff | woff2 | txt | webmanifest | xml | mp3 | m4a | ogg | opus | wav)
            return 0
            ;;
    esac
    return 1
}

while IFS= read -r -d '' p; do
    rel="${p#"$dir"/}"
    lower="${rel,,}"
    case "$lower" in
        *.md | license | */license | *.py | *.sh)
            report project-doc "$rel"
            continue
            ;;
    esac
    if ! file_allowed "$rel"; then
        report unexpected-file "$rel"
        continue
    fi
    if [[ "$lower" == *.svg ]]; then
        if grep -qEi "<script|[[:space:]\"'/]on[a-z]+[[:space:]]*=|javascript:" "$p"; then
            report svg-script "$rel"
        fi
    fi
done < <(find "$dir" -type f -print0 | sort -z)

# 5. Required static assets must be present as non-empty regular files.
required_assets=(
    "_headers"
    "index.html"
    "404.html"
    "style.css"
    "board.js"
    "flights.js"
    "tux.png"
    "sky.svg"
    "BarlowCondensed_700Bold.ttf"
    "OFL.txt"
)

for asset in "${required_assets[@]}"; do
    if [[ -L "$dir/$asset" || ! -f "$dir/$asset" || ! -s "$dir/$asset" ]]; then
        report missing-asset "$asset"
    fi
done

if [[ $findings -gt 0 ]]; then
    echo "check-site-artifact: $findings finding(s)"
    exit 1
fi
echo "check-site-artifact: ok ($dir)"
