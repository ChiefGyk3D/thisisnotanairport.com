#!/usr/bin/env bash
# Automated test suite for Phase 1 deploy scripts and .github/workflows/deploy.yml.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
server_pid=""
cleanup() {
    if [[ -n "$server_pid" ]]; then
        kill "$server_pid" 2>/dev/null || true
        wait "$server_pid" 2>/dev/null || true
    fi
    rm -rf "$tmp"
}
trap cleanup EXIT

passed=0
failed=0

pass() {
    echo "PASS: $1"
    passed=$((passed + 1))
}

fail() {
    echo "FAIL: $1"
    failed=$((failed + 1))
}

expect_ok() {
    local label="$1"
    shift
    local out=""
    if out="$("$@" 2>&1)"; then
        pass "$label"
    else
        fail "$label (unexpected failure: $out)"
    fi
}

expect_fail() {
    local label="$1"
    local expect_substr="$2"
    shift 2
    local out=""
    if out="$("$@" 2>&1)"; then
        fail "$label (expected failure, but succeeded: $out)"
    elif [[ -n "$expect_substr" && "$out" != *"$expect_substr"* ]]; then
        fail "$label (failed, but output missing '${expect_substr}': $out)"
    else
        pass "$label"
    fi
}

make_site_copy() {
    local dest="$1"
    rm -rf "$dest"
    cp -a "$repo_root/public" "$dest"
}

stop_server() {
    if [[ -n "$server_pid" ]]; then
        kill "$server_pid" 2>/dev/null || true
        wait "$server_pid" 2>/dev/null || true
        server_pid=""
    fi
}

# ---------------------------------------------------------------------------
# 1. check-site-artifact.sh tests (including R3, R6, R8)
# ---------------------------------------------------------------------------
expect_ok "check-site-artifact accepts valid public/" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$repo_root/public" "$repo_root/public/_headers"

if grep -q 'href="/style.css"' "$repo_root/public/404.html" &&
    grep -q 'href="/tux.png"' "$repo_root/public/404.html" &&
    grep -q 'src="/tux.png"' "$repo_root/public/404.html" &&
    grep -q 'href="/"' "$repo_root/public/404.html" &&
    ! grep -iEq '<script|<style|[[:space:]]on[a-z]+[[:space:]]*=|[[:space:]]style[[:space:]]*=|javascript:' "$repo_root/public/404.html"; then
    pass "public/404.html uses root-absolute asset paths and stays strict-CSP clean"
else
    fail "public/404.html missing root-absolute asset paths or violated strict CSP"
fi

site="$tmp/site-audio-allowlist"
make_site_copy "$site"
printf 'fake-m4a' >"$site/pa.m4a"
printf 'fake-opus' >"$site/pa.opus"
expect_ok "check-site-artifact accepts m4a and opus audio assets" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-worker-file"
make_site_copy "$site"
printf 'export default {};\n' >"$site/_worker.js"
expect_fail "check-site-artifact rejects _worker.js" "reserved-name" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-worker-dir"
make_site_copy "$site"
mkdir -p "$site/_worker.js"
printf 'export default {};\n' >"$site/_worker.js/index.js"
expect_fail "check-site-artifact rejects _worker.js directory" "reserved-name" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-functions"
make_site_copy "$site"
mkdir -p "$site/functions"
printf 'export function onRequest() {}\n' >"$site/functions/index.js"
expect_fail "check-site-artifact rejects functions/ directory" "reserved-name" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-symlink"
make_site_copy "$site"
ln -s /etc/hosts "$site/link.txt"
expect_fail "check-site-artifact rejects symlinks" "symlink" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-modified-headers"
make_site_copy "$site"
printf '\n  X-Extra: bad\n' >>"$site/_headers"
expect_fail "check-site-artifact rejects modified _headers" "headers-differ" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-leaked-doc"
make_site_copy "$site"
cp "$repo_root/ANTIGRAVITY.md" "$site/ANTIGRAVITY.md"
expect_fail "check-site-artifact rejects leaked ANTIGRAVITY.md" "project-doc" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-missing-asset"
make_site_copy "$site"
rm -f "$site/tux.png"
expect_fail "check-site-artifact rejects missing required asset" "missing-asset" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

# R3: missing or empty root 404.html must fail closed before deploy.
site="$tmp/site-missing-404"
make_site_copy "$site"
rm -f "$site/404.html"
expect_fail "R3: check-site-artifact rejects missing root 404.html" "missing-asset] 404.html" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-empty-404"
make_site_copy "$site"
: >"$site/404.html"
expect_fail "R3: check-site-artifact rejects empty root 404.html" "missing-asset] 404.html" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

site="$tmp/site-bad-svg"
make_site_copy "$site"
printf '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>\n' >"$site/sky.svg"
expect_fail "check-site-artifact rejects script inside SVG" "svg-script" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers"

# R6: extra CSP source directive must be rejected even when site and expected _headers match.
site="$tmp/site-extra-csp"
make_site_copy "$site"
cat >"$site/_headers" <<'HDR'
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; script-src https:
HDR
expect_fail "R6: check-site-artifact rejects extra script-src CSP directive" "headers-csp" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$site/_headers"

site="$tmp/site-dup-csp"
make_site_copy "$site"
cat >"$site/_headers" <<'HDR'
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: no-referrer
  Content-Security-Policy: default-src 'self'; default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'
HDR
expect_fail "R6: check-site-artifact rejects duplicate CSP directive" "headers-csp" \
    bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$site/_headers"

# R8: newlines, %, and control characters in filenames must be escaped in workflow commands.
site="$tmp/site-ctrl-filename"
make_site_copy "$site"
printf 'x' >"${site}/"$'bad\n::warning::forged.bin'
printf 'x' >"${site}/evil%0Aname.bin"
r8_out=""
if r8_out="$(bash "$repo_root/scripts/check-site-artifact.sh" "$site" "$repo_root/public/_headers" 2>&1)"; then
    fail "R8: check-site-artifact must reject control-char filename"
elif printf '%s\n' "$r8_out" | grep -q '^::warning::'; then
    fail "R8: forged workflow command appeared on its own line: $r8_out"
elif [[ "$r8_out" != *"%0A::warning::forged.bin"* || "$r8_out" != *"evil%250Aname.bin"* ]]; then
    fail "R8: expected percent-encoded control chars in output: $r8_out"
else
    pass "R8: check-site-artifact escapes newline and percent in workflow annotations"
fi

# ---------------------------------------------------------------------------
# 2. ensure-pages-project.sh tests (including R1 and R2)
# ---------------------------------------------------------------------------
valid_token="abcdefghijklmnopqrstuvwx0123456789"
valid_account="0123456789abcdef0123456789abcdef"

expect_fail "ensure-pages-project rejects short token" "CLOUDFLARE_API_TOKEN" \
    env CLOUDFLARE_API_TOKEN="short" CLOUDFLARE_ACCOUNT_ID="$valid_account" CLOUDFLARE_PAGES_PROJECT="thisisnotanairport" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "ensure-pages-project rejects token with whitespace" "CLOUDFLARE_API_TOKEN" \
    env CLOUDFLARE_API_TOKEN="abcdefghijklmnopqrst badtoken" CLOUDFLARE_ACCOUNT_ID="$valid_account" CLOUDFLARE_PAGES_PROJECT="thisisnotanairport" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "ensure-pages-project rejects bad account id" "CLOUDFLARE_ACCOUNT_ID" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="not-32-hex-chars" CLOUDFLARE_PAGES_PROJECT="thisisnotanairport" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "ensure-pages-project rejects invalid project name" "CLOUDFLARE_PAGES_PROJECT" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" CLOUDFLARE_PAGES_PROJECT="Bad_Project_Name" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "ensure-pages-project rejects http CF_API_BASE without CF_ALLOW_HTTP" "https URL" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" CLOUDFLARE_PAGES_PROJECT="thisisnotanairport" CF_API_BASE="http://127.0.0.1:9" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

# Live loopback mock for ensure-pages-project.sh (existing, create, R1 mismatch, R2 success:false)
cf_port_file="$tmp/cf.port"
cf_log_file="$tmp/cf.log"
python3 - "$cf_port_file" "$cf_log_file" <<'PY' &
import http.server, json, sys

port_file, log_file = sys.argv[1], sys.argv[2]
projects = {
    "existing-proj": {"name": "existing-proj", "production_branch": "main"},
    "wrong-branch-proj": {"name": "wrong-branch-proj", "production_branch": "staging"},
    "missing-branch-proj": {"name": "missing-branch-proj"},
}

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass
    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"GET {self.path} AUTH={auth == 'Bearer abcdefghijklmnopqrstuvwx0123456789'}\n")
        name = self.path.rsplit("/", 1)[-1]
        if name == "get-false-proj":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": False,
                "result": {"name": name, "production_branch": "main"},
            }).encode("utf-8"))
        elif name == "bad-json-proj":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"not-valid-json")
        elif name == "oversized-proj":
            self.send_response(200)
            self.end_headers()
            # Exceed 1 MiB cap during transfer without Content-Length.
            chunk = b"x" * 65536
            try:
                for _ in range(20):
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif name in projects:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": True,
                "result": projects[name],
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"success":false}')
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"POST {self.path} NAME={body.get('name')} BRANCH={body.get('production_branch')}\n")
        name = body["name"]
        if name == "post-false-proj":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({
                "success": False,
                "result": {"name": name, "production_branch": body.get("production_branch")},
            }).encode("utf-8"))
            return
        projects[name] = {"name": name, "production_branch": body.get("production_branch")}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({
            "success": True,
            "result": projects[name],
        }).encode("utf-8"))

srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
with open(port_file, "w", encoding="utf-8") as f:
    f.write(str(srv.server_address[1]))
srv.serve_forever()
PY
server_pid=$!

for _ in $(seq 1 50); do
    [[ -s "$cf_port_file" ]] && break
    sleep 0.1
done
cf_port="$(cat "$cf_port_file")"

expect_ok "ensure-pages-project succeeds for existing project with matching production_branch (GET 200)" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="existing-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R1: ensure-pages-project rejects existing project with mismatched production_branch" "production_branch" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="wrong-branch-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R1: ensure-pages-project rejects existing project missing result.production_branch" "production_branch" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="missing-branch-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R2: ensure-pages-project rejects GET 200 with success=false" "success=true" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="get-false-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R2: ensure-pages-project rejects POST 200 with success=false" "success=true" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="post-false-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R2: ensure-pages-project rejects GET 200 with malformed JSON" "success=true" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="bad-json-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_fail "R2-CAP: ensure-pages-project caps and rejects oversized response body" "exceeded 1048576 byte limit" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="oversized-proj" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

expect_ok "ensure-pages-project creates missing project (GET 404 -> POST 200)" \
    env CLOUDFLARE_API_TOKEN="$valid_token" CLOUDFLARE_ACCOUNT_ID="$valid_account" \
    CLOUDFLARE_PAGES_PROJECT="thisisnotanairport" PRODUCTION_BRANCH="main" CF_ALLOW_HTTP=1 CF_API_BASE="http://127.0.0.1:${cf_port}" \
    bash "$repo_root/scripts/ensure-pages-project.sh"

if grep -q "POST /accounts/${valid_account}/pages/projects NAME=thisisnotanairport BRANCH=main" "$cf_log_file" &&
    grep -q "AUTH=True" "$cf_log_file"; then
    pass "ensure-pages-project sent Bearer header via stdin and expected POST payload"
else
    fail "ensure-pages-project mock log mismatch: $(cat "$cf_log_file")"
fi

stop_server

# ---------------------------------------------------------------------------
# 3. smoke-site.sh end-to-end tests (including R4 and R7 SPA 200 fallback)
# ---------------------------------------------------------------------------
start_smoke_server() {
    local pub_dir="$1" mode="${2:-normal}" port_file="$3"
    python3 - "$port_file" "$pub_dir" "$mode" <<'PY' &
import http.server, os, sys

port_file, pub_dir, mode = sys.argv[1], sys.argv[2], sys.argv[3]
headers_map = []
with open(os.path.join(pub_dir, "_headers"), encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if ":" in line:
            k, v = line.split(":", 1)
            headers_map.append((k.strip(), v.strip()))

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass
    def send_sec_headers(self):
        for k, v in headers_map:
            self.send_header(k, v)
    def do_GET(self):
        if self.path == "/index.html":
            if mode == "tampered_index_200":
                self.send_response(200)
                self.send_sec_headers()
                self.end_headers()
                self.wfile.write(b"<html><body>CHIEFGYK3D INTERNATIONAL altered</body></html>")
                return
            self.send_response(308)
            self.send_header("Location", "/")
            self.send_sec_headers()
            self.end_headers()
            return
        if self.path == "/" and mode == "tampered_root":
            self.send_response(200)
            self.send_sec_headers()
            self.end_headers()
            self.wfile.write(b"<html><body>CHIEFGYK3D INTERNATIONAL stale</body></html>")
            return
        rel = "index.html" if self.path == "/" else self.path.lstrip("/")
        target = os.path.normpath(os.path.join(pub_dir, rel))
        if not target.startswith(pub_dir + os.sep) or not os.path.isfile(target) or rel == "_headers":
            # Model Cloudflare Pages behavior: root 404.html enables true 404;
            # absence of root 404.html triggers SPA 200 fallback serving index.html.
            not_found_page = os.path.join(pub_dir, "404.html")
            if os.path.isfile(not_found_page):
                self.send_response(404)
                self.send_sec_headers()
                self.end_headers()
                with open(not_found_page, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(200)
                self.send_sec_headers()
                self.end_headers()
                with open(os.path.join(pub_dir, "index.html"), "rb") as f:
                    self.wfile.write(f.read())
            return
        self.send_response(200)
        self.send_sec_headers()
        self.end_headers()
        with open(target, "rb") as f:
            self.wfile.write(f.read())

srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
with open(port_file, "w", encoding="utf-8") as f:
    f.write(str(srv.server_address[1]))
srv.serve_forever()
PY
    server_pid=$!
    for _ in $(seq 1 50); do
        [[ -s "$port_file" ]] && break
        sleep 0.1
    done
}

smoke_port_file="$tmp/smoke-ok.port"
start_smoke_server "$repo_root/public" "normal" "$smoke_port_file"
smoke_port="$(cat "$smoke_port_file")"
expect_ok "smoke-site passes against local server mimicking Cloudflare Pages (with 404.html)" \
    env SMOKE_ALLOW_HTTP=1 SMOKE_RETRIES=0 SMOKE_RETRY_SLEEP=0 \
    bash "$repo_root/scripts/smoke-site.sh" "http://127.0.0.1:${smoke_port}" "$repo_root/public"
stop_server

# R4: stale or altered / HTML carrying the banner text must fail SHA-256 verification.
smoke_port_file="$tmp/smoke-r4-root.port"
start_smoke_server "$repo_root/public" "tampered_root" "$smoke_port_file"
smoke_port="$(cat "$smoke_port_file")"
expect_fail "R4: smoke-site rejects altered / HTML even with banner text" "hash: /" \
    env SMOKE_ALLOW_HTTP=1 SMOKE_RETRIES=0 SMOKE_RETRY_SLEEP=0 \
    bash "$repo_root/scripts/smoke-site.sh" "http://127.0.0.1:${smoke_port}" "$repo_root/public"
stop_server

smoke_port_file="$tmp/smoke-r4-index.port"
start_smoke_server "$repo_root/public" "tampered_index_200" "$smoke_port_file"
smoke_port="$(cat "$smoke_port_file")"
expect_fail "R4: smoke-site rejects altered /index.html HTTP 200 body" "hash: /index.html" \
    env SMOKE_ALLOW_HTTP=1 SMOKE_RETRIES=0 SMOKE_RETRY_SLEEP=0 \
    bash "$repo_root/scripts/smoke-site.sh" "http://127.0.0.1:${smoke_port}" "$repo_root/public"
stop_server

# R7: when 404.html is absent, mock models Pages SPA 200 fallback and smoke-site fails closed.
site_no_404="$tmp/site-smoke-no-404"
make_site_copy "$site_no_404"
rm -f "$site_no_404/404.html"
smoke_port_file="$tmp/smoke-r7-no404.port"
start_smoke_server "$site_no_404" "normal" "$smoke_port_file"
smoke_port="$(cat "$smoke_port_file")"
expect_fail "R7: smoke-site fails when missing 404.html triggers Pages SPA 200 fallback" "answered 200, wanted 404" \
    env SMOKE_ALLOW_HTTP=1 SMOKE_RETRIES=0 SMOKE_RETRY_SLEEP=0 \
    bash "$repo_root/scripts/smoke-site.sh" "http://127.0.0.1:${smoke_port}" "$site_no_404"
stop_server

# ---------------------------------------------------------------------------
# 4. wait-for-ci-green.sh stub tests (including R5 workflow identity binding)
# ---------------------------------------------------------------------------
gh_stub="$tmp/gh-stub"
cat >"$gh_stub" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
mode="${STUB_MODE:-success}"
url=""
jq_expr=""
prev=""
for arg in "$@"; do
    if [[ "$prev" == "--jq" ]]; then
        jq_expr="$arg"
        prev=""
        continue
    fi
    case "$arg" in
        --jq) prev="--jq" ;;
        repos/*) url="$arg" ;;
    esac
done
sha="abcdef0123456789abcdef0123456789abcdef01"
json_payload='{}'
case "$url" in
    *"/actions/workflows/ci.yml/runs"*)
        if [[ "$mode" == "success" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":101,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha")"
        elif [[ "$mode" == "dispatch_success" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:05:00Z","id":104,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"workflow_dispatch","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha")"
        elif [[ "$mode" == "failure" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":102,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"failure"}]}' "$sha")"
        elif [[ "$mode" == "pr_only" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":103,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[{"number":7}],"status":"completed","conclusion":"success"},{"run_started_at":"2026-12-27T01:01:00Z","id":105,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"pull_request","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha" "$sha")"
        elif [[ "$mode" == "null_or_missing_prs" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":109,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":null,"status":"completed","conclusion":"success"},{"run_started_at":"2026-12-27T01:01:00Z","id":110,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","status":"completed","conclusion":"success"}]}' "$sha" "$sha")"
        elif [[ "$mode" == "spoofed_workflow" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":102,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"failure"},{"run_started_at":"2026-12-27T01:05:00Z","id":106,"path":".github/workflows/spoof.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha" "$sha")"
        elif [[ "$mode" == "missing_gate_job" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":107,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha")"
        elif [[ "$mode" == "skipped_gate_job" ]]; then
            json_payload="$(printf '{"workflow_runs":[{"run_started_at":"2026-12-27T01:00:00Z","id":108,"path":".github/workflows/ci.yml","head_branch":"main","head_sha":"%s","event":"push","pull_requests":[],"status":"completed","conclusion":"success"}]}' "$sha")"
        else
            json_payload='{"workflow_runs":[]}'
        fi
        ;;
    *"/actions/runs/101/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":101,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"success"}]}' "$sha")"
        ;;
    *"/actions/runs/104/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":104,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"success"}]}' "$sha")"
        ;;
    *"/actions/runs/106/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":106,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"success"}]}' "$sha")"
        ;;
    *"/actions/runs/107/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":107,"head_sha":"%s","name":"Other job","status":"completed","conclusion":"success"}]}' "$sha")"
        ;;
    *"/actions/runs/108/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":108,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"skipped"}]}' "$sha")"
        ;;
    *"/actions/runs/109/jobs"* | *"/actions/runs/110/jobs"*)
        json_payload="$(printf '{"jobs":[{"run_id":109,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"success"},{"run_id":110,"head_sha":"%s","name":"CI green","status":"completed","conclusion":"success"}]}' "$sha" "$sha")"
        ;;
esac
if [[ -n "$jq_expr" ]]; then
    printf '%s\n' "$json_payload" | jq -r "$jq_expr"
else
    printf '%s\n' "$json_payload"
fi
SH
chmod +x "$gh_stub"

sha_sample="abcdef0123456789abcdef0123456789abcdef01"
expect_ok "wait-for-ci-green succeeds on trusted ci.yml push run with CI green job" \
    env GH_BIN="$gh_stub" STUB_MODE=success WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_ok "wait-for-ci-green succeeds on trusted ci.yml workflow_dispatch run with CI green job" \
    env GH_BIN="$gh_stub" STUB_MODE=dispatch_success WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "wait-for-ci-green fails immediately on trusted ci.yml failure" "concluded failure" \
    env GH_BIN="$gh_stub" STUB_MODE=failure WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "wait-for-ci-green ignores PR-bound runs and fails closed" "no trusted" \
    env GH_BIN="$gh_stub" STUB_MODE=pr_only WAIT_TIMEOUT_SECONDS=1 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "R5-GAP: wait-for-ci-green fails closed when pull_requests is null or missing" "no trusted" \
    env GH_BIN="$gh_stub" STUB_MODE=null_or_missing_prs WAIT_TIMEOUT_SECONDS=1 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "R5: wait-for-ci-green ignores newer spoofed workflow path and fails on ci.yml failure" "concluded failure" \
    env GH_BIN="$gh_stub" STUB_MODE=spoofed_workflow WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "R5: wait-for-ci-green fails closed when trusted ci.yml run lacks CI green job" "has no 'CI green' job" \
    env GH_BIN="$gh_stub" STUB_MODE=missing_gate_job WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

expect_fail "R5: wait-for-ci-green fails closed when CI green job did not succeed" "did not succeed" \
    env GH_BIN="$gh_stub" STUB_MODE=skipped_gate_job WAIT_TIMEOUT_SECONDS=2 POLL_INTERVAL_SECONDS=1 \
    bash "$repo_root/scripts/wait-for-ci-green.sh" "ChiefGyk3D/thisisnotanairport.com" "$sha_sample"

# ---------------------------------------------------------------------------
# 5. Static security checks on .github/workflows/deploy.yml
# ---------------------------------------------------------------------------
workflow="$repo_root/.github/workflows/deploy.yml"
if python3 - "$workflow" <<'PY'
import re, sys

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
lines = text.splitlines()
errors = []

non_comment_text = "\n".join(l for l in lines if not l.lstrip().startswith("#"))

if "GITHUB_ENV" in non_comment_text:
    errors.append("workflow must not reference GITHUB_ENV")

if re.search(r"^\s*(pull_request|pull_request_target)\s*:", text, re.M):
    errors.append("workflow must not trigger on pull_request or pull_request_target")

if not re.search(r"export:\s*outputs", text):
    errors.append("doppler-secrets must set export: outputs")

if not re.search(r'required:\s*"true"', text):
    errors.append('doppler-secrets must set required: "true"')

if "npm ci --ignore-scripts" not in text:
    errors.append("deploy must install Wrangler with npm ci --ignore-scripts")

if "egress-policy: block" not in text:
    errors.append("deploy job must enforce egress-policy: block")

if text.count("vars.DEPLOY_ENABLED == 'true'") < 2:
    errors.append("gate and deploy jobs must guard on vars.DEPLOY_ENABLED == 'true'")

# Check every uses: line is pinned to a 40-char SHA with a # vX.Y.Z comment.
uses_lines = [line.strip() for line in lines if re.match(r"^\s*-?\s*uses:\s+", line)]
if not uses_lines:
    errors.append("no uses: lines found")
for u in uses_lines:
    if not re.search(r"@[0-9a-f]{40}\s+#\s+v[0-9]+\.[0-9]+\.[0-9]+$", u):
        errors.append(f"unpinned or uncommented action reference: {u}")

# Verify job permissions and step order inside deploy.
jobs = {}
current_job = None
in_jobs = False
for idx, line in enumerate(lines, 1):
    if re.match(r"^jobs:\s*$", line):
        in_jobs = True
        continue
    if in_jobs and re.match(r"^  ([a-z0-9_-]+):\s*$", line):
        current_job = re.match(r"^  ([a-z0-9_-]+):\s*$", line).group(1)
        jobs[current_job] = []
        continue
    if current_job is not None:
        jobs[current_job].append((idx, line))

if set(jobs.keys()) != {"package", "gate", "deploy", "smoke"}:
    errors.append(f"expected jobs package/gate/deploy/smoke, got {sorted(jobs.keys())}")

for job_name, jlines in jobs.items():
    jtext = "\n".join(l for _, l in jlines)
    has_id_token = bool(re.search(r"id-token:\s*write", jtext))
    if job_name == "deploy" and not has_id_token:
        errors.append("deploy job missing id-token: write")
    if job_name != "deploy" and has_id_token:
        errors.append(f"job {job_name} must not grant id-token: write")

gate_text = "\n".join(l for _, l in jobs.get("gate", []))
if not re.search(r"actions:\s*read", gate_text):
    errors.append("gate job missing actions: read")
if re.search(r"checks:\s*read", gate_text):
    errors.append("gate job still grants unused checks: read")

deploy_text = "\n".join(l for _, l in jobs.get("deploy", []))
pos_npm = deploy_text.find("npm ci --ignore-scripts")
pos_check = deploy_text.find("scripts/check-site-artifact.sh site")
pos_doppler = deploy_text.find("doppler-secrets@")
if not (0 <= pos_npm < pos_check < pos_doppler):
    errors.append("deploy must run npm ci --ignore-scripts and check-site-artifact.sh BEFORE doppler-secrets")

# Check no ${{ }} interpolation inside run: blocks.
in_run = False
run_indent = 0
for idx, line in enumerate(lines, 1):
    m = re.match(r"^(\s*)run:\s*(.*)$", line)
    if m:
        indent = len(m.group(1))
        rest = m.group(2).strip()
        if rest in ("|", "|-", ">", ">-"):
            in_run = True
            run_indent = indent
        else:
            if "${{" in rest:
                errors.append(f"line {idx}: expression interpolation inside single-line run:")
            in_run = False
        continue
    if in_run:
        if line.strip() == "":
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent <= run_indent:
            in_run = False
        elif "${{" in line:
            errors.append(f"line {idx}: expression interpolation inside run: block")

if errors:
    for e in errors:
        print("ERROR:", e)
    sys.exit(1)
PY
then
    pass "static security checks on .github/workflows/deploy.yml"
else
    fail "static security checks on .github/workflows/deploy.yml"
fi

echo ""
echo "Summary: ${passed} passed, ${failed} failed"
[[ $failed -eq 0 ]]
