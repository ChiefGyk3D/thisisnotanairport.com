# Deploying to Cloudflare Pages

`.github/workflows/deploy.yml` stages and publishes the static site in `public/`
to Cloudflare Pages (`thisisnotanairport`) using direct upload via pinned
Wrangler. It runs on pushes to `main` and manual `workflow_dispatch` runs, never
on pull requests, and is separate from the `CI green` gate.

## Pipeline Overview

1. `package`: checks out the repo, validates `public/` with
   `scripts/check-site-artifact.sh public public/_headers`, and uploads `public/`
   as the `site` artifact. Validation fails closed if any required static asset
   (including root `public/404.html`) is missing or empty, if reserved Pages
   code/routing files or non-regular files appear, if `_headers` differs from
   `public/_headers` or adds directives outside the four-directive strict
   `Content-Security-Policy` allow-list, or if any SVG contains scripts or
   event handlers. Control characters in filenames are percent-encoded before
   emitting workflow annotations.
2. `gate`: runs only on the default branch when `DEPLOY_ENABLED == 'true'`.
   Uses `actions: read` via `scripts/wait-for-ci-green.sh` to poll workflow runs
   and jobs for `.github/workflows/ci.yml` (`push` or `workflow_dispatch` on
   `main`, matching commit SHA, empty `pull_requests`), blocking until the
   newest trusted run and its `CI green` job conclude `success`.
3. `deploy`: needs `package` and `gate`, runs only on the default branch when
   `DEPLOY_ENABLED == 'true'`, and is the only job granted `id-token: write`.
   - Enforces `step-security/harden-runner` in `egress-policy: block` mode with
     an explicit endpoint allow-list.
   - Performs a sparse checkout of `deploy/`, `public/_headers`,
     `scripts/check-site-artifact.sh`, and `scripts/ensure-pages-project.sh`.
   - Installs pinned Wrangler from `deploy/package-lock.json` using
     `npm ci --ignore-scripts --no-audit --no-fund` on Node 22 BEFORE fetching
     any credentials.
   - Downloads and re-validates the `site` artifact BEFORE fetching credentials.
   - Fetches `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` from Doppler
     over OIDC using `ChiefGyk3D/git-your-ship-together/.github/actions/doppler-secrets`
     with `export: outputs` and `required: "true"`. Credentials are never
     written to `GITHUB_ENV`; they are passed only to the steps that need them
     via step-level `env:`.
   - Runs `scripts/ensure-pages-project.sh` (idempotent; validates the JSON
     response has `success: true` and `result.production_branch` equals `main`
     for existing projects, or creates the Direct Upload project with
     production branch `main` and validates the creation JSON response).
   - Publishes `site` with `wrangler pages deploy`.
4. `smoke`: runs `scripts/smoke-site.sh` against `SITE_URL` (defaulting to
   `https://<CLOUDFLARE_PAGES_PROJECT>.pages.dev`) to verify HTTP 200 on `/`,
   expected security headers from `public/_headers` (`X-Content-Type-Options`,
   `Referrer-Policy`, exact `Content-Security-Policy`), exact SHA-256 byte
   equality of served `/` (and `/index.html` when returning HTTP 200) against
   `site/index.html`, SHA-256 verification on `style.css`, `board.js`, and
   `flights.js`, required static assets, and HTTP 404 on `/ANTIGRAVITY.md` and
   `/README.md`.

> Notes on Cloudflare Pages settings:
> - Root `public/404.html` is included in `public/` and required by
>   `scripts/check-site-artifact.sh` before credentials are fetched or assets
>   are uploaded. Its presence disables Cloudflare Pages Single-Page
>   Application 200 fallback so unknown paths such as `/ANTIGRAVITY.md` and
>   `/README.md` return true HTTP 404 responses.
> - Keep Cloudflare edge HTML rewriters (Auto Minify, Rocket Loader, and Email
>   Obfuscation) disabled on the zone/project so served HTML stays byte-identical
>   to `site/index.html` for smoke-test SHA-256 verification and complies with
>   the strict CSP.

## Repository Variables

Configure under GitHub repository Settings > Secrets and variables > Actions >
Variables. Zero GitHub repository secrets are used.

| Variable | Value / Default | Purpose |
| --- | --- | --- |
| `DOPPLER_PROJECT` | `thisisnotanairport` (required) | Doppler project holding the deploy config |
| `DOPPLER_CONFIG` | `dev_ci` (required) | Dedicated CI branch config containing only the two Cloudflare deploy values |
| `DOPPLER_CLOUDFLARE_IDENTITY_ID` | Doppler OIDC identity UUID (required) | Service Account Identity UUID for GitHub OIDC auth (not a secret) |
| `CLOUDFLARE_PAGES_PROJECT` | `thisisnotanairport` | Cloudflare Pages project name |
| `DEPLOY_ENABLED` | unset (skipped until set to `true`) | Gate that prevents deploying until Doppler, Cloudflare, and workflow reviews are ready |
| `SITE_URL` | optional (`https://<project>.pages.dev`) | Override smoke-test origin after attaching the custom domain |

## Doppler OIDC Setup (Owner Only)

An agent never creates service accounts, OIDC identities, or API tokens.

1. Create a dedicated Doppler project (`thisisnotanairport`) with a `dev_ci`
   config holding only two values:
   - `CLOUDFLARE_API_TOKEN` (Cloudflare User API token with `Account > Cloudflare Pages: Edit` scoped to the target account only)
   - `CLOUDFLARE_ACCOUNT_ID` (32-character lowercase hex Cloudflare Account ID)
2. Create a Doppler service account with Viewer access restricted to the
   `thisisnotanairport` project and `dev_ci` config.
3. Attach one OIDC identity on that service account:
   - Issuer: `https://token.actions.githubusercontent.com`
   - Audience: as shown by Doppler
   - Subject: exact default-branch subject only (no wildcards, never `:pull_request`). Check `use_immutable_subject` via:
     `gh api repos/ChiefGyk3D/thisisnotanairport.com/actions/oidc/customization/sub`
     and register the matching `refs/heads/main` subject.
4. Set the resulting identity UUID (example placeholder:
   `00000000-0000-0000-0000-000000000000`) in the `DOPPLER_CLOUDFLARE_IDENTITY_ID`
   repository variable.
5. Once the deploy workflow is merged and ready to stage, set `DEPLOY_ENABLED`
   to `true` and run the `Deploy` workflow from `main`.

## Rollback

- Immediate rollback: in the Cloudflare dashboard, open Workers & Pages >
  `thisisnotanairport` > Deployments, select the last known-good deployment,
  and choose **Rollback to this deployment**.
- Git rollback: revert the commit on `main` and let the `Deploy` workflow
  publish the reverted commit after `CI green` passes.

## Attaching `thisisnotanairport.com` Later (Issue #6)

CI never modifies DNS or custom domains. When ready for production cutover in
issue #6:

1. In the Cloudflare dashboard, open Workers & Pages > `thisisnotanairport` >
   Custom domains > Set up a custom domain, and attach `thisisnotanairport.com`
   (and `www.thisisnotanairport.com` if desired).
2. Confirm the domain status reaches `Active` and the proxied DNS CNAME points
   to `thisisnotanairport.pages.dev`.
3. Update the `SITE_URL` repository variable to `https://thisisnotanairport.com`
   and run `scripts/smoke-site.sh https://thisisnotanairport.com public` (or
   trigger the `Deploy` workflow) to verify HTTPS, security headers, exact
   HTML SHA-256, and 404 handling on the custom domain.
