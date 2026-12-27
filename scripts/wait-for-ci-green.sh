#!/usr/bin/env bash
# Usage: scripts/wait-for-ci-green.sh <owner/repo> <commit-sha>
#
# Waits for the exact trusted CI workflow (.github/workflows/ci.yml) and its
# `CI green` job on the target default-branch commit to succeed before allowing
# a deploy.
#
# Only workflow runs whose path equals CI_WORKFLOW_PATH (default
# `.github/workflows/ci.yml`), whose event is `push` or `workflow_dispatch`,
# whose head_branch equals DEFAULT_BRANCH, whose head_sha matches <commit-sha>,
# and whose pull_requests array is empty are trusted. Runs from any other
# workflow or from a pull request are ignored.
#
# Among trusted runs, the newest (by run_started_at/created_at, then id)
# decides:
#   workflow completed + success -> verify `CI green` job in that exact run
#                                   completed with conclusion=success -> exit 0
#   workflow completed + other   -> exit 1 immediately
#   workflow queued/in_progress  -> continue waiting until WAIT_TIMEOUT_SECONDS
#   none before timeout          -> exit 1 (fail closed)
#
# Environment:
#   WAIT_TIMEOUT_SECONDS   total wait in seconds (default: 1500)
#   POLL_INTERVAL_SECONDS  sleep between polls in seconds (default: 20)
#   DEFAULT_BRANCH         branch the workflow run must belong to (default: main)
#   CI_WORKFLOW_FILE       workflow filename (default: ci.yml)
#   CI_WORKFLOW_PATH       exact workflow path (default: .github/workflows/<CI_WORKFLOW_FILE>)
#   CI_CHECK_NAME          gate job name inside the workflow (default: "CI green")
#   GH_BIN                 gh binary path (default: gh; overridden in tests)
#   GH_TOKEN               token used by gh (needs actions: read)
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "usage: wait-for-ci-green.sh <owner/repo> <commit-sha>" >&2
    exit 2
fi

repo="$1"
sha="$2"
wait_timeout="${WAIT_TIMEOUT_SECONDS:-1500}"
interval="${POLL_INTERVAL_SECONDS:-20}"
workflow_file="${CI_WORKFLOW_FILE:-ci.yml}"
workflow_path="${CI_WORKFLOW_PATH:-.github/workflows/${workflow_file}}"
name="${CI_CHECK_NAME:-CI green}"
gh_bin="${GH_BIN:-gh}"
default_branch="${DEFAULT_BRANCH:-main}"

[[ "$repo" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || {
    echo "input: invalid repository slug: ${repo}" >&2
    exit 2
}
[[ "$sha" =~ ^[0-9a-f]{7,64}$ ]] || {
    echo "input: not a commit sha: ${sha}" >&2
    exit 2
}
for v in "$wait_timeout" "$interval"; do
    [[ "$v" =~ ^[0-9]+$ ]] || {
        echo "input: wait settings must be whole numbers of seconds (got '${v}')" >&2
        exit 2
    }
done
if [[ ! "$default_branch" =~ ^[A-Za-z0-9._/-]{1,100}$ ]] || [[ "$default_branch" == *..* || "$default_branch" == /* || "$default_branch" == */ ]]; then
    echo "input: DEFAULT_BRANCH has unexpected characters" >&2
    exit 2
fi
[[ "$workflow_file" =~ ^[A-Za-z0-9._-]+\.ya?ml$ ]] || {
    echo "input: CI_WORKFLOW_FILE must be a workflow filename" >&2
    exit 2
}
[[ "$workflow_path" =~ ^\.github/workflows/[A-Za-z0-9._-]+\.ya?ml$ ]] || {
    echo "input: CI_WORKFLOW_PATH must be under .github/workflows/" >&2
    exit 2
}
[[ "$name" =~ ^[A-Za-z0-9\ _.-]{1,100}$ ]] || {
    echo "input: CI_CHECK_NAME has unexpected characters" >&2
    exit 2
}

query_runs() {
    timeout -k 5 30 "$gh_bin" api --paginate "repos/${repo}/actions/workflows/${workflow_file}/runs?head_sha=${sha}&per_page=100" \
        --jq '.workflow_runs[] | [(.run_started_at // .created_at // "9999-12-31T23:59:59Z"), (.id | tostring), ((.path // "") | if . == "" then "-" else . end), ((.head_branch // "") | if . == "" then "-" else . end), ((.head_sha // "") | if . == "" then "-" else . end), ((.event // "") | if . == "" then "-" else . end), (if (.pull_requests | type) == "array" then (.pull_requests | length | tostring) else "invalid" end), ((.status // "") | if . == "" then "-" else . end), ((.conclusion // "") | if . == "" then "-" else . end)] | @tsv'
}

query_jobs() {
    local run_id="$1"
    timeout -k 5 30 "$gh_bin" api --paginate "repos/${repo}/actions/runs/${run_id}/jobs?per_page=100" \
        --jq '.jobs[] | [(.run_id | tostring), ((.head_sha // "") | if . == "" then "-" else . end), ((.name // "") | if . == "" then "-" else . end), ((.status // "") | if . == "" then "-" else . end), ((.conclusion // "") | if . == "" then "-" else . end)] | @tsv'
}

sha_matches() {
    local got="$1"
    [[ -n "$got" && "$got" == "$sha"* ]]
}

verify_gate_job() {
    local run_id="$1" jobs_out="" j_run_id j_sha j_name j_status j_conclusion
    local matched=0 failed_job=0
    if ! jobs_out="$(query_jobs "$run_id" 2>&1)"; then
        return 2
    fi
    while IFS=$'\t' read -r j_run_id j_sha j_name j_status j_conclusion; do
        [[ -n "$j_run_id" ]] || continue
        [[ "$j_run_id" == "$run_id" ]] || continue
        sha_matches "$j_sha" || continue
        [[ "$j_name" == "$name" ]] || continue
        matched=$((matched + 1))
        if [[ "$j_status" != "completed" || "$j_conclusion" != "success" ]]; then
            failed_job=1
        fi
    done <<<"$jobs_out"

    if [[ $matched -eq 0 ]]; then
        echo "gate: trusted workflow run ${run_id} (${workflow_path}) has no '${name}' job; not deploying"
        return 1
    fi
    if [[ $failed_job -ne 0 ]]; then
        echo "gate: '${name}' job in trusted workflow run ${run_id} (${workflow_path}) did not succeed; not deploying"
        return 1
    fi
    return 0
}

start=$SECONDS
while :; do
    runs=""
    if ! runs="$(query_runs 2>&1)"; then
        echo "poll: workflow-runs API call failed, will retry"
        runs=""
    fi

    trusted=""
    while IFS=$'\t' read -r started run_id r_path r_branch r_sha r_event r_prs r_status r_conclusion; do
        [[ "$run_id" =~ ^[0-9]+$ ]] || continue
        [[ "$r_path" == "$workflow_path" ]] || continue
        [[ "$r_branch" == "$default_branch" ]] || continue
        sha_matches "$r_sha" || continue
        [[ "$r_prs" == "0" ]] || continue
        if [[ "$r_event" != "push" && "$r_event" != "workflow_dispatch" ]]; then
            continue
        fi
        trusted+="${started}"$'\t'"${run_id}"$'\t'"${r_status}"$'\t'"${r_conclusion}"$'\n'
    done <<<"$runs"

    newest_id=""
    status=""
    conclusion=""
    if [[ -n "$trusted" ]]; then
        newest="$(printf '%s' "$trusted" | sort -t$'\t' -k1,1 -k2,2n | tail -n 1)"
        IFS=$'\t' read -r _ newest_id status conclusion <<<"$newest"
    fi

    if [[ "$status" == "completed" ]]; then
        if [[ "$conclusion" == "success" ]]; then
            rc=0
            verify_gate_job "$newest_id" || rc=$?
            if [[ $rc -eq 0 ]]; then
                echo "ok: '${name}' in ${workflow_path} (run ${newest_id}) is green on ${sha}"
                exit 0
            elif [[ $rc -eq 2 ]]; then
                echo "poll: workflow-jobs API call failed for run ${newest_id}, will retry"
            else
                exit 1
            fi
        else
            echo "gate: ${workflow_path} (run ${newest_id}) concluded ${conclusion:-unknown} on ${sha}; not deploying"
            exit 1
        fi
    fi

    if ((SECONDS - start >= wait_timeout)); then
        if [[ -n "$status" ]]; then
            echo "gate: timed out after ${wait_timeout} s waiting for ${workflow_path} '${name}' on ${sha}"
        else
            echo "gate: timed out after ${wait_timeout} s with no trusted ${workflow_path} run on ${sha}"
        fi
        exit 1
    fi

    if [[ -n "$status" ]]; then
        echo "wait: newest trusted ${workflow_path} run (${newest_id}) is still ${status} on ${sha}"
    else
        echo "wait: no trusted ${workflow_path} run on ${sha} yet"
    fi
    sleep "$interval"
done
