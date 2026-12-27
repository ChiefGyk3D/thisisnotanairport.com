#!/usr/bin/env bash
# Ensure the Cloudflare Pages project exists with the expected production
# branch, creating it if missing.
#
# Idempotent: an existing project is verified (JSON success=true, matching
# project name when present, and result.production_branch == PRODUCTION_BRANCH)
# and left untouched. Missing projects are created and their JSON response is
# verified before returning success. Validates all inputs before making any
# request and passes the API token via stdin (-H @-) so it never appears in
# process arguments, curl config files, or logs.
#
# Environment:
#   CLOUDFLARE_API_TOKEN      token with Account > Cloudflare Pages > Edit
#   CLOUDFLARE_ACCOUNT_ID     32 lowercase hex characters
#   CLOUDFLARE_PAGES_PROJECT  project name (lowercase letters, digits, hyphens)
#   PRODUCTION_BRANCH         production branch name (default: main)
#   CF_API_BASE               API base override for tests (default: real API)
#   CF_ALLOW_HTTP             set to 1 in local tests to allow http:// CF_API_BASE
set -euo pipefail
umask 077

: "${CLOUDFLARE_API_TOKEN:?CLOUDFLARE_API_TOKEN is not set}"
: "${CLOUDFLARE_ACCOUNT_ID:?CLOUDFLARE_ACCOUNT_ID is not set}"
: "${CLOUDFLARE_PAGES_PROJECT:?CLOUDFLARE_PAGES_PROJECT is not set}"
branch="${PRODUCTION_BRANCH:-main}"
base="${CF_API_BASE:-https://api.cloudflare.com/client/v4}"

command -v jq >/dev/null 2>&1 || {
    echo "::error title=Pages project::jq is required to verify Cloudflare API responses"
    exit 1
}

# Validate all inputs before use. Error messages never echo secret values.
[[ "$CLOUDFLARE_API_TOKEN" =~ ^[A-Za-z0-9_.-]{20,300}$ ]] || {
    echo "::error title=Pages project::CLOUDFLARE_API_TOKEN must be 20 to 300 characters of letters, digits, underscore, dot, or hyphen"
    exit 1
}
[[ "$CLOUDFLARE_ACCOUNT_ID" =~ ^[0-9a-f]{32}$ ]] || {
    echo "::error title=Pages project::CLOUDFLARE_ACCOUNT_ID must be 32 lowercase hex characters"
    exit 1
}
[[ "$CLOUDFLARE_PAGES_PROJECT" =~ ^[a-z0-9]([a-z0-9-]{0,56}[a-z0-9])?$ ]] || {
    echo "::error title=Pages project::CLOUDFLARE_PAGES_PROJECT is not a valid Pages project name"
    exit 1
}
if [[ ! "$branch" =~ ^[A-Za-z0-9._/-]{1,100}$ ]] || [[ "$branch" == *..* || "$branch" == /* || "$branch" == */ ]]; then
    echo "::error title=Pages project::PRODUCTION_BRANCH has unexpected characters"
    exit 1
fi
if [[ "${CF_ALLOW_HTTP:-}" == "1" ]]; then
    [[ "$base" =~ ^https?://[A-Za-z0-9._:-]+(/[A-Za-z0-9._/-]*)?$ ]] || {
        echo "::error title=Pages project::CF_API_BASE is not a valid URL"
        exit 1
    }
else
    [[ "$base" =~ ^https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._/-]*)?$ ]] || {
        echo "::error title=Pages project::CF_API_BASE must be an https URL"
        exit 1
    }
fi

# Prevent environment proxy variables or user curlrc from redirecting credentials.
unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY CURL_HOME

url="${base%/}/accounts/${CLOUDFLARE_ACCOUNT_ID}/pages/projects"
max_body_bytes=1048576
stream_cap_bytes=$((max_body_bytes + 1))
tmp_dir="$(mktemp -d)"
hdr="$tmp_dir/headers"
body="$tmp_dir/body"
trap 'rm -rf "$tmp_dir"' EXIT

api() {
    local method="$1" target="$2" data="${3:-}"
    local args=(--disable -sS -H @- -D "$hdr" -X "$method" --connect-timeout 10 --max-time 30)
    local ps=() size_bytes=0 code=""
    if [[ "${CF_ALLOW_HTTP:-}" != "1" ]]; then
        args+=(--proto '=https' --tlsv1.2)
    fi
    if [[ -n "$data" ]]; then
        args+=(-H 'Content-Type: application/json' --data "$data")
    fi
    : >"$hdr"
    : >"$body"
    # Cap response transfer during download so an oversized body cannot
    # exhaust disk even on chunked responses without Content-Length.
    set +o pipefail
    printf 'Authorization: Bearer %s\n' "$CLOUDFLARE_API_TOKEN" |
        timeout -k 5 35 curl "${args[@]}" "$target" |
        head -c "$stream_cap_bytes" >"$body"
    ps=("${PIPESTATUS[@]}")
    set -o pipefail

    size_bytes="$(wc -c <"$body")"
    if [[ "$size_bytes" -gt "$max_body_bytes" ]]; then
        echo "::error title=Pages project::Cloudflare API response exceeded ${max_body_bytes} byte limit" >&2
        return 1
    fi
    if [[ "${ps[0]}" -ne 0 || "${ps[1]}" -ne 0 || "${ps[2]}" -ne 0 ]]; then
        return 1
    fi
    code="$(tr -d '\r' <"$hdr" | awk '/^HTTP\/[0-9.]+[ \t]+[0-9]{3}/ { c = $2 } END { print c }')"
    if [[ ! "$code" =~ ^[0-9]{3}$ ]]; then
        echo "::error title=Pages project::Cloudflare API returned no valid HTTP status line" >&2
        return 1
    fi
    printf '%s\n' "$code"
}

verify_project_response() {
    local op="$1"
    local size_bytes got_branch got_name

    size_bytes="$(wc -c <"$body")"
    if [[ "$size_bytes" -le 0 || "$size_bytes" -gt "$max_body_bytes" ]]; then
        echo "::error title=Pages project::${op} returned an empty or oversized response body"
        return 1
    fi

    if ! jq -e 'type == "object" and .success == true and (.result | type == "object")' "$body" >/dev/null 2>&1; then
        echo "::error title=Pages project::${op} returned HTTP 200 without a valid JSON success=true result object"
        return 1
    fi

    got_name="$(jq -r 'if (.result.name | type) == "string" then .result.name else "" end' "$body" 2>/dev/null || true)"
    if [[ -n "$got_name" && "$got_name" != "$CLOUDFLARE_PAGES_PROJECT" ]]; then
        echo "::error title=Pages project::${op} returned unexpected project name (expected '${CLOUDFLARE_PAGES_PROJECT}')"
        return 1
    fi

    got_branch="$(jq -r 'if (.result.production_branch | type) == "string" then .result.production_branch else "" end' "$body" 2>/dev/null || true)"
    if [[ -z "$got_branch" ]]; then
        echo "::error title=Pages project::${op} response is missing result.production_branch"
        return 1
    fi
    if [[ "$got_branch" != "$branch" ]]; then
        if [[ "$got_branch" =~ ^[A-Za-z0-9._/-]{1,100}$ ]]; then
            echo "::error title=Pages project::Pages project ${CLOUDFLARE_PAGES_PROJECT} has production_branch '${got_branch}', expected '${branch}'"
        else
            echo "::error title=Pages project::Pages project ${CLOUDFLARE_PAGES_PROJECT} has unexpected production_branch (expected '${branch}')"
        fi
        return 1
    fi

    return 0
}

status="$(api GET "${url}/${CLOUDFLARE_PAGES_PROJECT}")"
case "$status" in
    200)
        verify_project_response "looking up the project" || exit 1
        echo "Pages project ${CLOUDFLARE_PAGES_PROJECT} already exists (production branch ${branch})."
        exit 0
        ;;
    404) ;;
    *)
        echo "::error title=Pages project::looking up the project returned HTTP ${status} (verify the token has Account > Cloudflare Pages > Edit)"
        exit 1
        ;;
esac

echo "Pages project ${CLOUDFLARE_PAGES_PROJECT} is missing; creating it."
payload="$(printf '{"name":"%s","production_branch":"%s"}' "$CLOUDFLARE_PAGES_PROJECT" "$branch")"
status="$(api POST "$url" "$payload")"
if [[ "$status" != "200" ]]; then
    echo "::error title=Pages project::creating the project returned HTTP ${status}"
    exit 1
fi
verify_project_response "creating the project" || exit 1
echo "Created Pages project ${CLOUDFLARE_PAGES_PROJECT} (production branch ${branch})."
