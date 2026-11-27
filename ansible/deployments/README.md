# Shared VM deployment

The frontend uses the existing backend VM, SSH key, Docker network, and Traefik.
See [the deployment guide](../../docs/deployments.md) for build, Auth0, private
runtime configuration, release, and rollback instructions.

For an existing VM, use only:

```bash
bash deploy-app.sh sha-<full commit SHA>
```

The Docker, Traefik, and site playbooks are infrastructure provisioning tools.
Do not run them during a frontend release on the shared VM. The legacy
`deploy-with-ssl.sh` delegates to the app-only deployment and requires a release tag.
