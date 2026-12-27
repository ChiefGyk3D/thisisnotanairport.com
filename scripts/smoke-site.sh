#!/usr/bin/env bash
# Usage: scripts/smoke-site.sh <site-url> <site-dir>
#
# Post-deploy smoke test for the live Cloudflare Pages site:
#   - verifies / returns HTTP 200 with expected security headers from
#     <site-dir>/_headers (X-Content-Type-Options: nosniff,
#     Referrer-Policy: no-referrer, and exact Content-Security-Policy) and
#     exact SHA-256 byte equality against <site-dir>/index.html (Cloudflare
#     Pages Direct Upload serves static HTML unmodified when edge HTML
#     rewriters such as Auto Minify, Rocket Loader, and Email Obfuscation are
#     disabled)
#   - verifies /index.html returns HTTP 200 (with headers and exact SHA-256
#     match against <site-dir>/index.html) or HTTP 308/301 canonical redirect
#     to /
#   - verifies required local static assets return HTTP 200 with expected
#     security headers and non-empty bodies (plus SHA-256 verification on
#     style.css, board.js, and flights.js against <site-dir>)
#   - verifies /ANTIGRAVITY.md and /README.md return HTTP 404 with expected
#     security headers (proving repo docs are excluded and root 404.html
#     disables Pages SPA 200 fallback)
#
# Environment:
#   SMOKE_RETRIES       number of retries after initial attempt (default: 5)
#   SMOKE_RETRY_SLEEP   seconds between retries (default: 3)
#   SMOKE_ALLOW_HTTP    set to 1 in local tests to permit http://localhost URLs
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: smoke-site.sh <site-url> <site-dir>" >&2
    exit 2
fi

base="${1%/}"
dir="${2%/}"
retries="${SMOKE_RETRIES:-5}"
retry_sleep="${SMOKE_RETRY_SLEEP:-3}"

for v in "$retries" "$retry_sleep"; do
    [[ "$v" =~ ^[0-9]+$ ]] || {
        echo "input: retry settings must be whole numbers (got '${v}')" >&2
        exit 2
    }
done

if [[ "${SMOKE_ALLOW_HTTP:-}" == "1" ]]; then
    [[ "$base" =~ ^https?://(127\.0\.0\.1|localhost|[A-Za-z0-9.-]+)(:[0-9]+)?$ ]] || {
        echo "input: invalid site URL: ${base}" >&2
        exit 2
    }
else
    [[ "$base" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?$ ]] || {
        echo "input: site URL must be an https origin with no path (got ${base})" >&2
        exit 2
    }
fi

if [[ ! -d "$dir" || ! -f "$dir/_headers" ]]; then
    echo "input: expected directory with _headers at ${dir}" >&2
    exit 2
fi
if [[ ! -f "$dir/index.html" || ! -s "$dir/index.html" ]]; then
    echo "input: expected non-empty index.html at ${dir}/index.html" >&2
    exit 2
fi

extract_header_from_file() {
    local file="$1" want="$2"
    awk -v want="$want" '
        { sub(/\r$/, "") }
        index($0, ":") {
            k = tolower(substr($0, 1, index($0, ":") - 1))
            gsub(/^[ \t]+|[ \t]+$/, "", k)
            if (k == want) {
                v = substr($0, index($0, ":") + 1)
                gsub(/^[ \t]+|[ \t]+$/, "", v)
                print v
            }
        }
    ' "$file"
}

csp_expected="$(extract_header_from_file "$dir/_headers" "content-security-policy" | head -n 1)"
nosniff_expected="$(extract_header_from_file "$dir/_headers" "x-content-type-options" | head -n 1)"
referrer_expected="$(extract_header_from_file "$dir/_headers" "referrer-policy" | head -n 1)"

if [[ -z "$csp_expected" ]]; then
    echo "input: no Content-Security-Policy in ${dir}/_headers" >&2
    exit 2
fi
if [[ "${nosniff_expected,,}" != "nosniff" ]]; then
    echo "input: X-Content-Type-Options in ${dir}/_headers must be nosniff" >&2
    exit 2
fi
if [[ "${referrer_expected,,}" != "no-referrer" ]]; then
    echo "input: Referrer-Policy in ${dir}/_headers must be no-referrer" >&2
    exit 2
fi

body_dir="$(mktemp -d)"
trap 'rm -rf "$body_dir"' EXIT
body_file="$body_dir/body"

fetch() {
    local path="$1"
    local opts=(--disable -sS -o "$body_file" -D - --connect-timeout 10 --max-time 20)
    if [[ "${SMOKE_ALLOW_HTTP:-}" != "1" ]]; then
        opts+=(--proto '=https' --tlsv1.2)
    fi
    : >"$body_file"
    timeout -k 5 25 curl "${opts[@]}" "${base}${path}"
}

status_of() {
    printf '%s' "$1" | tr -d '\r' | awk 'NR == 1 { print $2 }'
}

header_values() {
    awk -v want="$1" '
        { sub(/\r$/, "") }
        index($0, ":") {
            k = tolower(substr($0, 1, index($0, ":") - 1))
            if (k == want) {
                v = substr($0, index($0, ":") + 1)
                gsub(/^[ \t]+|[ \t]+$/, "", v)
                print v
            }
        }
    '
}

check_security_headers() {
    local path="$1" resp="$2" failed=0
    local csp_count csp_actual nosniff_count nosniff_actual ref_count ref_actual

    csp_count="$(printf '%s' "$resp" | header_values content-security-policy | wc -l)"
    csp_actual="$(printf '%s' "$resp" | header_values content-security-policy | head -n 1)"
    if [[ "$csp_count" -ne 1 ]]; then
        echo "headers: ${path} returned ${csp_count} Content-Security-Policy header(s), wanted 1"
        failed=1
    elif [[ "$csp_actual" != "$csp_expected" ]]; then
        echo "headers: ${path} Content-Security-Policy '${csp_actual}' != '${csp_expected}'"
        failed=1
    fi

    nosniff_count="$(printf '%s' "$resp" | header_values x-content-type-options | wc -l)"
    nosniff_actual="$(printf '%s' "$resp" | header_values x-content-type-options | head -n 1)"
    if [[ "$nosniff_count" -ne 1 || "${nosniff_actual,,}" != "nosniff" ]]; then
        echo "headers: ${path} X-Content-Type-Options '${nosniff_actual}' (count ${nosniff_count}), wanted single 'nosniff'"
        failed=1
    fi

    ref_count="$(printf '%s' "$resp" | header_values referrer-policy | wc -l)"
    ref_actual="$(printf '%s' "$resp" | header_values referrer-policy | head -n 1)"
    if [[ "$ref_count" -ne 1 || "${ref_actual,,}" != "no-referrer" ]]; then
        echo "headers: ${path} Referrer-Policy '${ref_actual}' (count ${ref_count}), wanted single 'no-referrer'"
        failed=1
    fi

    return "$failed"
}

check_body_sha256() {
    local path="$1" local_file="$2" want_sha got_sha
    want_sha="$(sha256sum -- "$local_file" | cut -d' ' -f1)"
    got_sha="$(sha256sum <"$body_file" | cut -d' ' -f1)"
    if [[ "$got_sha" != "$want_sha" ]]; then
        echo "hash: ${path} served bytes (${got_sha}) do not match ${local_file} (${want_sha})"
        return 1
    fi
    return 0
}

check_root() {
    local resp code failed=0
    if ! resp="$(fetch "/")"; then
        echo "status: no response from /"
        return 1
    fi
    code="$(status_of "$resp")"
    if [[ "$code" != "200" ]]; then
        echo "status: / answered '${code}', wanted 200"
        failed=1
    fi
    check_security_headers "/" "$resp" || failed=1
    if [[ ! -s "$body_file" ]]; then
        echo "body: / returned empty body"
        failed=1
    else
        check_body_sha256 "/" "$dir/index.html" || failed=1
    fi
    if [[ $failed -eq 0 ]]; then
        echo "ok: / answered 200 with expected security headers and matching index.html SHA-256"
    fi
    return "$failed"
}

check_index_html() {
    local resp code loc failed=0
    if ! resp="$(fetch "/index.html")"; then
        echo "status: no response from /index.html"
        return 1
    fi
    code="$(status_of "$resp")"
    if [[ "$code" == "200" ]]; then
        check_security_headers "/index.html" "$resp" || failed=1
        if [[ ! -s "$body_file" ]]; then
            echo "body: /index.html returned empty body"
            failed=1
        else
            check_body_sha256 "/index.html" "$dir/index.html" || failed=1
        fi
        if [[ $failed -eq 0 ]]; then
            echo "ok: /index.html answered 200 with expected security headers and matching SHA-256"
        fi
        return "$failed"
    elif [[ "$code" == "308" || "$code" == "301" ]]; then
        loc="$(printf '%s' "$resp" | header_values location | head -n 1)"
        if [[ "$loc" == "/" || "$loc" == "${base}/" ]]; then
            echo "ok: /index.html canonical redirect (${code}) to ${loc}"
            return 0
        fi
        echo "redirect: /index.html answered ${code} with unexpected Location '${loc}'"
        return 1
    fi
    echo "status: /index.html answered '${code}', wanted 200 or 308/301 to /"
    return 1
}

check_asset() {
    local asset="$1" check_hash="${2:-0}" path="/${1}" resp code failed=0
    if ! resp="$(fetch "$path")"; then
        echo "status: no response from ${path}"
        return 1
    fi
    code="$(status_of "$resp")"
    if [[ "$code" != "200" ]]; then
        echo "status: ${path} answered '${code}', wanted 200"
        failed=1
    fi
    check_security_headers "$path" "$resp" || failed=1
    if [[ ! -s "$body_file" ]]; then
        echo "body: ${path} returned empty body"
        failed=1
    elif [[ "$check_hash" == "1" && -f "$dir/$asset" ]]; then
        check_body_sha256 "$path" "$dir/$asset" || failed=1
    fi
    if [[ $failed -eq 0 ]]; then
        echo "ok: ${path} answered 200 with expected security headers"
    fi
    return "$failed"
}

check_excluded_doc() {
    local path="$1" resp code failed=0
    if ! resp="$(fetch "$path")"; then
        echo "status: no response from ${path}"
        return 1
    fi
    code="$(status_of "$resp")"
    if [[ "$code" != "404" ]]; then
        if [[ "$code" == "200" ]]; then
            echo "status: ${path} answered 200, wanted 404 (docs leaked or Cloudflare Pages SPA fallback active due to missing public/404.html)"
        else
            echo "status: ${path} answered '${code}', wanted 404"
        fi
        failed=1
    fi
    check_security_headers "$path" "$resp" || failed=1
    if [[ $failed -eq 0 ]]; then
        echo "ok: ${path} answered 404 with expected security headers"
    fi
    return "$failed"
}

attempt() {
    local failed=0
    check_root || failed=1
    check_index_html || failed=1
    check_asset "style.css" 1 || failed=1
    check_asset "board.js" 1 || failed=1
    check_asset "flights.js" 1 || failed=1
    check_asset "tux.png" 0 || failed=1
    check_asset "sky.svg" 0 || failed=1
    check_asset "BarlowCondensed_700Bold.ttf" 0 || failed=1
    check_asset "OFL.txt" 0 || failed=1
    check_excluded_doc "/ANTIGRAVITY.md" || failed=1
    check_excluded_doc "/README.md" || failed=1
    return "$failed"
}

n=0
while :; do
    if out="$(attempt)"; then
        printf '%s\n' "$out"
        exit 0
    fi
    if [[ $n -ge $retries ]]; then
        printf '%s\n' "$out"
        echo "smoke: still failing after $((n + 1)) attempt(s)"
        exit 1
    fi
    n=$((n + 1))
    echo "retry ${n}/${retries}: site not ready, waiting ${retry_sleep} s"
    sleep "$retry_sleep"
done
