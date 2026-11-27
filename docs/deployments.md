# Frontend deployment on the shared Azure VM

The production frontend is `https://datablox.erdd.org`; its API stays at
`https://api.sapalo.dev`. The frontend runs as a Next.js standalone container
on the backend VM, behind the existing Traefik proxy. Frontend and backend
releases remain independent. Do not run `site.yml`, `docker-playbook.yml`, or
`traefik-playbook.yml` for an application release: those manage shared infrastructure.

## Build the release in GitHub Actions

Run **Build and Push Docker Image** on the desired branch or release tag.
The workflow builds `linux/amd64` and `linux/arm64` and publishes
`ghcr.io/adb-data-division/datablox-frontend:sha-<full commit SHA>`.
When run against a Git tag it also publishes that tag. Use a full SHA tag or
semver release tag for deployment and rollback; `latest` and `local` are rejected.
No local Docker build is required.

The Dockerfile and workflow supply these public build-time values:

```dotenv
NEXT_PUBLIC_URL=https://datablox.erdd.org
NEXT_PUBLIC_BACKEND_URL=https://api.sapalo.dev
NEXT_PUBLIC_API_URL=https://api.sapalo.dev
```

Do not append `/api/v1`: API clients already append it. These values are embedded
by Next.js at build time; changing container environment variables cannot change
the browser bundle. Auth0 credentials and session secrets are runtime-only.
`.env*`, `secrets/`, PEM files, and private keys are excluded from the Docker context.

## Prepare private runtime configuration

From the frontend repository root, create `secrets/frontend.env` using
`ansible/deployments/frontend.env.example` as a guide. Set permissions to `0600`.
Never commit the real file or pass secrets in command-line arguments.

Required variables are `AUTH_SECRET`, `AUTH_URL`, `AUTH0_CLIENT_ID`,
`AUTH0_CLIENT_SECRET`, `AUTH0_ISSUER`, and `AUTH0_AUDIENCE`. Use unquoted,
single-line `KEY=value` entries, as expected by Docker's `--env-file`.
Generate a new session secret with `openssl rand -base64 48` and store it privately.
Use `AUTH_URL=https://datablox.erdd.org`,
`AUTH0_ISSUER=https://adb.jp.auth0.com`, and
`AUTH0_AUDIENCE=https://datablox.sapalo.dev` (the registered DataBlox API identifier
in Auth0). This identifier is independent of the API's current hostname and must
also match the backend's `AUTH0_API_AUDIENCE`. Keep the browser's API base URL at
`https://api.sapalo.dev`.

Treat the credentials formerly stored in `inventory.ini` as exposed. Removing
them from the current file does not revoke them or remove them from Git history.
Rotate the Auth0 client secret and update every consumer of that client, including
Vercel if it is still used. Activating a new `AUTH_SECRET` invalidates old sessions.

In the Auth0 application's URL settings, include:

- Callback: `https://datablox.erdd.org/api/auth/callback/auth0`
- Allowed logout URL: `https://datablox.erdd.org`
- Allowed web origin and CORS origin: `https://datablox.erdd.org`
- Application login URI: `https://datablox.erdd.org/auth/signin`

Retain existing URLs while those deployments are still in use. The backend's
CORS allowlist must include the new origin; deploy that backend change before
cutover. Changing frontend settings alone does not change backend CORS.

## Deploy the application only

The inventory reuses the backend's SSH key in the sibling checkout. Override
`ansible_ssh_private_key_file` if the repositories are laid out differently.
SSH host-key verification remains enabled; verify the VM's fingerprint when
connecting from a new machine. Docker/GHCR access must already be configured
for the `azureuser` account that runs the playbook.

```bash
bash ansible/deployments/deploy-app.sh sha-<full commit SHA>
# Or use a versioned release:
bash ansible/deployments/deploy-app.sh v1.2.3
```

The wrapper changes into the inventory directory automatically. The legacy
`deploy-with-ssl.sh` now forwards to this app-only wrapper and takes the same
release-tag argument, not an email address.

Ansible validates the private environment file and pulls the requested image
before replacing the legacy `capacity-building-viz` container. It writes the
frontend configuration to `/home/azureuser/config/datablox-frontend/frontend.env`,
separate from the backend configuration. It applies a 1 GiB memory cap and exposes
port 3000 only on loopback. Traefik accesses container port 3000 over the existing
`traefik` Docker network. The playbook never restarts Traefik or the backend.

This deployment briefly stops the frontend while replacing its container.
Readiness requires HTTP 200 and JSON `status: ok` from `/api/metadata`; a 404
or login redirect does not count. There is no automatic rollback. Retain the
previous image tag and matching runtime configuration, then rerun the wrapper
with that tag if needed.

## HTTPS and cutover checks

DNS currently proxies through Cloudflare. Traefik's existing Let's Encrypt
resolver must issue a valid origin certificate for `datablox.erdd.org`.
Keep Cloudflare Full (strict); a 526 indicates a missing or invalid origin
certificate. Ensure HTTP challenge requests can reach the VM on port 80.

After deployment, verify the readiness endpoint, HTTPS, login/logout, and
browser data requests. Confirm that the API and other VM services remain healthy.
Backend code changes must be released through its own deployment process.

## Checks without Docker

```bash
python3 -m unittest discover -s ansible/deployments/tests -v
npm test -- --runInBand src/tests/deployment/readiness.test.ts
cd ansible/deployments
ansible-playbook -i inventory.ini app-deployment-playbook.yml --syntax-check
```

Preflight tests execute only validation tasks against localhost; they do not
connect to the VM or execute Docker. Image builds and ARM64 runtime smoke tests
belong in CI or on a suitable remote builder.
